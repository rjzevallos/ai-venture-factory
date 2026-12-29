"""Private POSIX checkpoints with atomic replacement and revision compare-and-swap."""

from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import secrets
import stat


class CheckpointCorrupt(ValueError):
    pass


def _encode(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate checkpoint key")
        result[key] = value
    return result


def _private(info, *, directory: bool = False) -> bool:
    expected_type = stat.S_ISDIR if directory else stat.S_ISREG
    return (expected_type(info.st_mode) and info.st_uid == os.geteuid()
            and info.st_mode & 0o077 == 0 and (directory or info.st_nlink == 1))


@contextmanager
def _locked_directory(root: Path, *, exclusive: bool, create: bool = False, blocking: bool = True):
    if root.anchor != "/" or ".." in root.parts:
        raise CheckpointCorrupt("invalid checkpoint root")
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = os.open("/", flags)
    try:
        for part in root.parts[1:]:
            try:
                try:
                    child = os.open(part, flags, dir_fd=fd)
                except FileNotFoundError:
                    if not create:
                        raise
                    try:
                        os.mkdir(part, mode=0o700, dir_fd=fd)
                    except FileExistsError:
                        pass  # Another store may have created this directory.
                    child = os.open(part, flags, dir_fd=fd)
            except OSError:
                raise CheckpointCorrupt("cannot open checkpoint root safely") from None
            os.close(fd)
            fd = child
        if not _private(os.fstat(fd), directory=True):
            raise CheckpointCorrupt("checkpoint root must be private and user-owned")
        lock = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
        fcntl.flock(fd, lock if blocking else lock | fcntl.LOCK_NB)
        try:
            yield fd
        finally:
            # Closing is not enough: a program that another thread is starting right now holds a copy of this descriptor until it
            # runs, and the lock would live with it. Unlocking releases every copy.
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _replace_private_record(root_fd: int, name: str, payload: bytes) -> None:
    temp = ".tmp-" + secrets.token_hex(16)
    fd = os.open(temp, os.O_NOFOLLOW | os.O_EXCL | os.O_CREAT | os.O_WRONLY, 0o600, dir_fd=root_fd)
    replace_complete = False
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, name, src_dir_fd=root_fd, dst_dir_fd=root_fd)
        replace_complete = True
        os.fsync(root_fd)
    finally:
        if not replace_complete:
            os.unlink(temp, dir_fd=root_fd)
