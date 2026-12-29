"""Generate a reviewable, self-contained technical report from curated evidence."""

import base64
from collections.abc import Iterable, Mapping
from html import escape
from itertools import islice
import math
import os
from pathlib import Path
import stat
from tempfile import NamedTemporaryFile

from ..authorization import contains_secret
from ..telemetry import EVIDENCE, ExecutionEvent, summarize_usage
from .validator import CSS, CSP, IMAGE_SRC, MAX_DIAGRAMS, MAX_IMAGE, MAX_REPORT, SECTIONS, read_regular, validate_png


_UNKNOWN = "<p>Unknown — no evidence supplied.</p>"
_STATUS_LABELS = {
    "accepted": "Accepted locally", "blocked": "Blocked", "failed": "Failed", "paused": "Paused",
    "ready_for_founder_review": "Ready for founder review", "testing": "Testing", "implementing": "Implementing",
}
_FIELDS = {
    "summary": ("summary",), "requirements": ("requirements",), "technology": ("technologies", "technology_decisions"),
    "implementation": ("implementation_status", "implementation"), "traceability": ("traceability",),
    "security": ("security_findings",), "review": ("code_review_findings", "review_findings"),
    "debt": ("technical_debt",), "limitations": ("limitations", "known_limitations"),
    "deployment": ("deployment_readiness", "readiness"),
}


def _text(value: object) -> str:
    if isinstance(value, str):
        if contains_secret(value[:1400]):
            return "[Redacted]"
        return escape(value[:1200].replace("\x00", "�")) + ("…" if len(value) > 1200 else "")
    if type(value) is bool:
        return "Yes" if value else "No"
    if (type(value) is int and -10**18 <= value <= 10**18) or (type(value) is float and math.isfinite(value)):
        return str(value)
    return "Unknown"


def _detail(value: object) -> str:
    remaining = 32

    def render(item: object, depth: int) -> str:
        nonlocal remaining
        remaining -= 1
        if item is None or isinstance(item, (str, list, tuple, Mapping)) and not item:
            return _UNKNOWN
        if not isinstance(item, (Mapping, list, tuple)):
            return f"<p>{_text(item)}</p>"
        if depth >= 3:
            return "<p>Additional entries omitted.</p>"
        fields = item.items() if isinstance(item, Mapping) else ((None, child) for child in item)
        rows = []
        for index, (key, child) in enumerate(fields):
            if index >= 24 or not remaining:
                rows.append("<li>Additional entries omitted.</li>")
                break
            label = f"<strong>{_text(key)}:</strong>" if key is not None else ""
            rows.append(f"<li>{label}{render(child, depth + 1)}</li>")
        return "<ul>" + "".join(rows) + "</ul>"

    return render(value, 0)


def _get(snapshot: Mapping[str, object], *fields: str) -> object:
    return next((snapshot[key] for key in fields if key in snapshot), None)


def _measurement(value: object) -> str:
    mode = value.get("evidence") if isinstance(value, Mapping) else None
    if not isinstance(mode, str) or mode not in EVIDENCE or mode == "unknown" or value.get("value") is None:
        return _UNKNOWN
    return f"<p><strong>{mode.capitalize()}</strong></p>" + _detail(value["value"])


def _usage(events: Iterable[ExecutionEvent]) -> str:
    received = list(islice(events, 4097))
    if len(received) > 4096:
        raise ValueError("report exceeds telemetry event limit")
    summary = summarize_usage(received)
    if not summary:
        return _UNKNOWN
    columns = (
        ("provider", "Provider"), ("model", "Model"), ("measured_tasks", "Measured tasks"),
        ("simulated_tasks", "Simulated tasks"), ("unknown_tasks", "Unknown tasks"),
        ("measured_tokens", "Measured tokens"), ("token_samples", "Attempts with token counts"),
        ("reported_cost_eur", "Reported measured cost (EUR)"), ("cost_samples", "Attempts with reported cost"),
        ("measured_failed_attempts", "Measured failed attempts"), ("measured_failure_rate", "Measured failure ratio"),
        ("mean_latency_ms", "Mean measured latency (ms)"),
    )
    titles = "".join(f'<th scope="col">{title}</th>' for _, title in columns)
    rows = ["<tr>" + "".join(f"<td>{_text(group[key])}</td>" for key, _ in columns) + "</tr>" for group in summary]
    return (
        '<div class="table-wrap"><table><caption>Distinct tasks per provider and model; tokens and cost are measured per attempt.</caption>'
        f"<thead><tr>{titles}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
        "<p>Task counts can overlap across models. Missing token or cost measurements are unknown; simulated metrics are excluded from measured totals.</p>"
    )


def _diagrams(diagrams: Mapping[str, Path] | None) -> str:
    if not diagrams:
        return "<p>Unknown — no Archify export supplied.</p>"
    if len(diagrams) > MAX_DIAGRAMS:
        raise ValueError("too many diagram exports")
    figures = []
    for label, path in diagrams.items():
        try:
            data = read_regular(path, MAX_IMAGE)
        except OSError as error:
            raise ValueError("unreadable diagram export") from error
        validate_png(data)
        payload = base64.b64encode(data).decode("ascii")
        caption = _text(label or "Architecture diagram")
        figures.append(f'<figure><img src="{IMAGE_SRC}{payload}" alt="{caption}"><figcaption>{caption}</figcaption></figure>')
    return "".join(figures)


def _html(snapshot: Mapping[str, object], events: Iterable[ExecutionEvent], diagrams: Mapping[str, Path] | None) -> str:
    contents = {name: _detail(_get(snapshot, *fields)) for name, fields in _FIELDS.items()}
    test_results = _get(snapshot, "test_results", "tests")
    tests = (_measurement(test_results) if isinstance(test_results, Mapping) and "evidence" in test_results else
             "<p>Reported without an evidence classification:</p>" + _detail(test_results) if test_results is not None else _UNKNOWN)
    contents.update(
        architecture=_diagrams(diagrams),
        tests="<h3>Results</h3>" + tests + "<h3>Coverage</h3>" + _measurement(snapshot.get("coverage")),
        performance=_measurement(snapshot.get("performance")),
        usage=_usage(events),
    )
    nav = "".join(f'<li><a href="#{name}">{heading}</a></li>' for name, heading in SECTIONS)
    sections = "\n".join(f'<section id="{name}"><h2>{heading}</h2>{contents[name]}</section>' for name, heading in SECTIONS)
    raw_status = snapshot.get("status")
    status_key = raw_status.lower().replace("-", "_") if isinstance(raw_status, str) and len(raw_status) <= 64 else ""
    status = _STATUS_LABELS.get(status_key, _text(raw_status))
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<title>AI Venture Factory technical report</title>
<style>{CSS}</style>
</head>
<body>
<a href="#main">Skip to report</a>
<header><h1>AI Venture Factory technical report</h1><p><strong>Status:</strong> {status}</p></header>
<nav aria-label="Report sections"><ul>{nav}</ul></nav>
<main id="main">
{sections}
</main>
</body>
</html>
'''


def generate_report(snapshot: Mapping[str, object], events: Iterable[ExecutionEvent], output: Path, *,
                    diagrams: Mapping[str, Path] | None = None) -> Path:
    """Render vetted evidence to a caller-authorized local HTML path; never load external assets."""
    path = Path(output)
    payload = _html(snapshot, events, diagrams).encode("utf-8")
    if path.suffix.lower() != ".html" or len(payload) > MAX_REPORT:
        raise ValueError("expected a bounded HTML output")
    try:
        existing = path.lstat()
    except FileNotFoundError:
        pass
    else:
        if not stat.S_ISREG(existing.st_mode) or existing.st_nlink != 1:
            raise ValueError("report output must be an ordinary file")
    temp = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".report-", delete=False) as handle:
            temp = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
        return path
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
