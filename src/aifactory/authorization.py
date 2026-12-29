"""Local admission and proposal-path rules; not an agent sandbox."""

from dataclasses import dataclass
from pathlib import Path
import re
import stat


class AuthorizationError(ValueError):
    pass


_PORTABLE = re.compile(r"[A-Za-z0-9._/-]{1,240}\Z")
_SENSITIVE = re.compile(
    r"(?:\.env(?:\.|$)|\.git(?:\.|$)|\.ssh$|\.claude$|\.mcp(?:\.|$)|"
    r"\.codex$|\.opencode$|\.agents$|\.gentle-ai$|\.engram$|"
    r"auth\.json$|(?:credential|secret|token)s?(?:\.|$)|.*\.(?:pem|p12|pfx|key)$)", re.I,
)
_SECRET_TEXT = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:sk-[a-zA-Z0-9_-]{12,}|"
    r"gh[pousr]_[a-zA-Z0-9]{12,}|AKIA[A-Z0-9]{16})\b|"
    r"\bBearer\s+[A-Za-z0-9._~-]{12,}|"
    r"\b(?:[\w-]*(?:api[_-]?key|password|access[_-]?token|client[_-]?secret))"
    r"\s*['\"]?\s*[:=]\s*['\"][^'\"\n]{4,}", re.I,
)


def contains_secret(text: str) -> bool:
    """Detect common credential forms; a negative result is not declassification."""
    return bool(_SECRET_TEXT.search(text))


def path_parts(relative: str) -> tuple[str, ...]:
    if not isinstance(relative, str) or not _PORTABLE.fullmatch(relative):
        raise AuthorizationError("invalid-relative-path")
    parts = tuple(relative.split("/"))
    if any(p in ("", ".", "..") or _SENSITIVE.match(p) for p in parts):
        raise AuthorizationError("denied-path")
    return parts


@dataclass(frozen=True)
class Workspace:
    root: Path
    scope: str
    synthetic: bool

    def path(self, relative: str) -> Path:
        """Refuse aliases, symlinks, and special files. No writes use this check alone."""
        path = self.root
        parts = path_parts(relative)
        for index, part in enumerate(parts):
            path /= part
            try:
                status = path.lstat()
            except FileNotFoundError:
                continue
            except OSError as error:
                raise AuthorizationError("unverifiable-path") from error
            mode = status.st_mode
            if index < len(parts) - 1:
                if not stat.S_ISDIR(mode):
                    raise AuthorizationError("denied-path-type")
            elif not stat.S_ISREG(mode) or status.st_nlink != 1:
                raise AuthorizationError("denied-path-type")
        return path


def authorize(workspace: Path, lab_root: Path, *, scope: str, origin: str, synthetic: bool) -> Workspace:
    """Called by the trusted local launcher, never with authority from model or contract data."""
    if origin != "direct" or scope not in {"infrastructure", "prototype"} or type(synthetic) is not bool:
        raise AuthorizationError("unauthorized-scope")
    if scope == "prototype" and not synthetic:
        raise AuthorizationError("prototype-requires-synthetic-input")
    try:
        expected = Path(lab_root).resolve(strict=True)
        requested = Path(workspace)
        actual = requested.resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise AuthorizationError("unverifiable-workspace") from error
    if actual != expected or requested.absolute() != actual or not actual.is_dir():
        raise AuthorizationError("workspace-not-authorized")
    return Workspace(actual, scope, synthetic)
