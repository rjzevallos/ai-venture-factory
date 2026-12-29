"""Bound-size validation for the harness's static HTML and embedded PNG format."""

import base64
import binascii
from collections import Counter
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import stat
import struct
import zlib


MAX_REPORT = 5_000_000
MAX_IMAGE = 750_000
MAX_DIAGRAMS = 4
IMAGE_SRC = "data:image/png;base64,"
CSP = "default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
CSS = """
:root { color-scheme: light dark; --page: #f5f7fb; --card: #fff; --text: #172031; --link: #164a8c; --edge: #c4cfde; }
@media (prefers-color-scheme: dark) {
  :root { --page: #141a24; --card: #1e2735; --text: #eef4ff; --link: #a8cfff; --edge: #48566b; }
}
body { margin: 0 auto; max-width: 76rem; padding: 1rem; font: 1rem/1.6 system-ui, sans-serif; background: var(--page); color: var(--text); overflow-wrap: anywhere; }
header, nav, section { margin-block: 0 1rem; padding: clamp(0.65rem, 3vw, 1.5rem); background: var(--card); border: 1px solid var(--edge); border-radius: 0.6rem; }
nav ul { display: flex; flex-wrap: wrap; gap: .5rem 1.5rem; margin: 0; padding: 0; list-style: none; }
a { color: var(--link); text-underline-offset: .15em; }
a:focus-visible { outline: 2px solid currentColor; outline-offset: .2em; }
section { scroll-margin-block: .75rem; }
h1, h2 { line-height: 1.2; }
figure { margin: 1rem 0; }
img { display: block; max-width: 100%; height: auto; }
.table-wrap { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; }
th, td { padding: .5rem; text-align: left; vertical-align: top; border: 1px solid var(--edge); }
th, td:first-child { overflow-wrap: normal; }
"""
SECTIONS = (
    ("summary", "Executive technical summary"),
    ("requirements", "Product requirements"),
    ("technology", "Technology decisions"),
    ("architecture", "Architecture diagrams"),
    ("implementation", "Implementation status"),
    ("traceability", "Requirements traceability"),
    ("tests", "Test results and coverage"),
    ("security", "Security findings"),
    ("review", "Code review findings"),
    ("performance", "Performance"),
    ("debt", "Technical debt"),
    ("limitations", "Known limitations"),
    ("deployment", "Deployment readiness"),
    ("usage", "Model usage"),
)
_IDS = {name for name, _ in SECTIONS}
_PNG = b"\x89PNG\r\n\x1a\n"
_ANCILLARY = {b"sRGB": 1, b"gAMA": 4, b"cHRM": 32, b"pHYs": 9}


_PROGRAM = Path(__file__).resolve().parents[1]


def read_regular(path: Path, limit: int) -> bytes:
    """Read an ordinary file from a trusted directory without following its final link. A file with several names is refused, except the ones
    that came with the program: some installers, such as uv, link them to their own cache."""
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as handle:
        info = os.fstat(handle.fileno())
        linked = info.st_nlink != 1 and not Path(path).parent.resolve().is_relative_to(_PROGRAM)
        if not stat.S_ISREG(info.st_mode) or linked or info.st_size > limit:
            raise ValueError("unsupported file type or size")
        result = handle.read(limit + 1)
    if len(result) > limit:
        raise ValueError("file exceeds byte limit")
    return result


def validate_png(data: bytes) -> None:
    """Accept only small, non-interlaced RGB/RGBA PNGs with bounded decoded pixels."""
    if len(data) > MAX_IMAGE or not data.startswith(_PNG):
        raise ValueError("expected a bounded PNG export")
    cursor = len(_PNG)
    seen: set[bytes] = set()
    compressed = bytearray()
    stride = height = 0
    while cursor + 12 <= len(data):
        length, kind = struct.unpack_from(">I4s", data, cursor)
        start, end = cursor + 8, cursor + 8 + length
        if end + 4 > len(data):
            break
        value = data[start:end]
        if zlib.crc32(kind + value) != struct.unpack_from(">I", data, end)[0]:
            raise ValueError("PNG chunk integrity check failed")
        cursor = end + 4
        if not seen and kind == b"IHDR" and length == 13:
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", value)
            if not (0 < width <= 4096 and 0 < height <= 4096 and width * height <= 4_000_000
                    and depth == 8 and color in (2, 6) and compression == filtering == interlace == 0):
                raise ValueError("unsupported PNG dimensions or encoding")
            stride = 1 + width * (3 if color == 2 else 4)
        elif b"IHDR" not in seen:
            break
        elif kind == b"IDAT":
            compressed.extend(value)
        elif kind in _ANCILLARY and not seen.intersection({kind, b"IDAT"}) and length == _ANCILLARY[kind]:
            pass
        elif kind == b"IEND" and length == 0 and cursor == len(data) and compressed:
            expected = stride * height
            stream = zlib.decompressobj()
            try:
                pixels = stream.decompress(compressed, expected + 1)
            except zlib.error as error:
                raise ValueError("invalid PNG pixel data") from error
            if (len(pixels) != expected or not stream.eof or stream.unused_data or stream.unconsumed_tail
                    or any(pixels[offset] > 4 for offset in range(0, expected, stride))):
                raise ValueError("invalid PNG pixel data")
            return
        else:
            break
        seen.add(kind)
    raise ValueError("unsupported or incomplete PNG structure")


_VOID = {"meta", "img"}
_TAGS = frozenset({"html", "head", "meta", "title", "style", "body", "header", "h1", "h2", "h3", "p", "strong",
                  "nav", "ul", "li", "a", "main", "section", "figure", "img", "figcaption", "div", "table",
                  "caption", "thead", "tbody", "tr", "th", "td"})
_META = (
    {"charset": "utf-8"},
    {"name": "viewport", "content": "width=device-width, initial-scale=1"},
    {"http-equiv": "Content-Security-Policy", "content": CSP},
)


class _ReportParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.count: Counter[str] = Counter()
        self.errors: set[str] = set()
        self.sections: set[str] = set()
        self.targets: set[str] = set()
        self.nav: set[str] = set()
        self.css: list[str] = []

    def handle_decl(self, decl: str) -> None:
        self.count["doctype"] += 1
        if self.stack or self.count["html"] or decl.lower() != "doctype html":
            self.errors.add("invalid HTML5 declaration")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in _TAGS or len(dict(attrs)) != len(attrs):
            raise ValueError("unsupported markup")
        args = dict(attrs)
        self.count[tag] += 1
        parent = self.stack[-1] if self.stack else None
        if (tag == "html" and parent is not None or tag != "html" and parent is None
                or tag in {"head", "body"} and parent != "html"
                or tag in {"meta", "style", "title"} and parent != "head"
                or parent == "head" and tag not in {"meta", "style", "title"}):
            raise ValueError("unsupported report structure")
        if tag == "html" and args == {"lang": "en"}:
            pass
        elif tag == "meta" and args in _META:
            self.count[f"meta:{_META.index(args)}"] += 1
        elif tag == "main" and args == {"id": "main"} and parent == "body":
            pass
        elif tag == "nav" and args == {"aria-label": "Report sections"} and parent == "body":
            pass
        elif tag == "section" and set(args) == {"id"} and args["id"] in _IDS and parent == "main":
            section = args["id"]
            if section in self.sections:
                raise ValueError("duplicate report section")
            self.sections.add(section)
        elif tag == "a" and set(args) == {"href"} and re.fullmatch(r"#[a-z]+", args["href"] or ""):
            target = args["href"][1:]
            self.targets.add(target)
            if "nav" in self.stack:
                self.nav.add(target)
        elif tag == "img" and set(args) == {"src", "alt"} and args["alt"] and parent == "figure":
            url = args["src"] or ""
            if not url.startswith(IMAGE_SRC) or len(url) > len(IMAGE_SRC) + ((MAX_IMAGE + 2) // 3) * 4 or self.count[tag] > MAX_DIAGRAMS:
                raise ValueError("unsupported image source")
            try:
                validate_png(base64.b64decode(url[len(IMAGE_SRC):], validate=True))
            except (binascii.Error, ValueError):
                raise ValueError("invalid embedded PNG") from None
        elif tag == "div" and args == {"class": "table-wrap"}:
            pass
        elif tag == "th" and args == {"scope": "col"}:
            pass
        elif args or tag in {"html", "meta", "main", "nav", "section", "a", "img"}:
            raise ValueError("unsupported report attributes")
        if tag not in _VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if not self.stack or self.stack.pop() != tag:
            raise ValueError("unbalanced report markup")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        raise ValueError("unexpected self-closing markup")

    def handle_data(self, data: str) -> None:
        if data and self.stack and self.stack[-1] == "style":
            self.css.append(data)
        elif data.strip() and (not self.stack or self.stack[-1] in {"html", "head"}):
            self.errors.add("unexpected report text")

    def handle_comment(self, data: str) -> None:
        self.errors.add("unexpected report comment")

    handle_pi = handle_comment
    unknown_decl = handle_comment

    def finish(self) -> tuple[str, ...]:
        if self.stack or any(self.count[tag] != 1 for tag in ("doctype", "html", "head", "body", "title", "style", "main", "nav", "h1", "meta:0", "meta:1", "meta:2")):
            self.errors.add("incomplete report structure")
        if self.sections != _IDS or self.nav != _IDS or self.targets - (_IDS | {"main"}):
            self.errors.add("missing or broken report navigation")
        if "".join(self.css) != CSS:
            self.errors.add("unexpected report stylesheet")
        return tuple(sorted(self.errors))


def validate_report(path: Path) -> tuple[str, ...]:
    """Return structural or offline-safety failures, or an empty tuple."""
    try:
        text = read_regular(path, MAX_REPORT).decode("utf-8")
    except (OSError, ValueError):
        return ("unreadable, oversized, or non-UTF-8 report",)
    parser = _ReportParser()
    try:
        parser.feed(text)
        parser.close()
    except ValueError as error:
        return (str(error),)
    return parser.finish()
