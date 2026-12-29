"""Bounded JSON client for one fixed model server, with one generation at a time per lock folder."""

from contextlib import contextmanager
import http.client
import json
import os
from socket import SHUT_RDWR
from threading import Event, Timer
import time

from ..authorization import Workspace
from ..checkpoints import CheckpointCorrupt, _locked_directory
from ..core import IN_FLIGHT, LocalFailure

MAX_REQUEST, MAX_RESPONSE = 32_000, 524_288


def _json(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key')
        result[key] = value
    return result


class LocalClient:
    # A reviewed subclass fixes the address, the accepted requests and the lock; task input never does.
    _host, _port, _paths = '127.0.0.1', 0, frozenset()

    def __init__(self, *, timeout=60):
        self.timeout = timeout

    def _lock_path(self, workspace):
        raise NotImplementedError

    def _headers(self):
        return {}

    @contextmanager
    def _single(self, workspace):
        if not isinstance(workspace, Workspace) or workspace.scope != 'prototype' or workspace.synthetic is not True:
            raise LocalFailure('network-not-authorized')
        path = self._lock_path(workspace)
        try:
            with _locked_directory(path, exclusive=True, create=True, blocking=False) as root:
                try:
                    os.stat(IN_FLIGHT, dir_fd=root, follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    raise LocalFailure('local-state-unverified')
                yield root
        except BlockingIOError:
            raise LocalFailure('local-busy') from None
        except CheckpointCorrupt:
            raise LocalFailure('local-state-unverified') from None

    def _request(self, method, path, body=None):
        if (method, path) not in self._paths:
            raise LocalFailure('network-not-authorized')
        encoded = None if body is None else _json(body).encode('utf-8')
        if encoded is not None and len(encoded) > MAX_REQUEST:
            raise LocalFailure('local-task-needs-decomposition')
        conn = http.client.HTTPConnection(self._host, self._port, timeout=self.timeout)
        deadline = time.monotonic() + self.timeout
        expired = Event()
        watchdog = None

        def check_deadline():
            if expired.is_set() or time.monotonic() >= deadline:
                raise LocalFailure('timeout')

        try:
            conn.connect()
            sock = conn.sock  # Keep the actual socket even if HTTPConnection detaches it on Connection: close.
            check_deadline()

            def expire():
                expired.set()
                try:
                    sock.shutdown(SHUT_RDWR)
                except OSError:
                    pass

            watchdog = Timer(max(0, deadline - time.monotonic()), expire)
            watchdog.daemon = True
            watchdog.start()
            conn.request(method, path, body=encoded, headers={'Accept':'application/json', 'Content-Type':'application/json',
                                                             'Connection':'close', **self._headers()})
            response = conn.getresponse()
            check_deadline()
            if 300 <= response.status < 400:
                raise LocalFailure('network-not-authorized')
            if response.status != 200:
                raise LocalFailure('local-unavailable')
            raw = bytearray()
            while len(raw) <= MAX_RESPONSE:
                check_deadline()
                chunk = response.read1(min(8192, MAX_RESPONSE + 1 - len(raw)))
                check_deadline()
                if not chunk:
                    break
                raw.extend(chunk)
            if len(raw) > MAX_RESPONSE:
                raise LocalFailure('invalid-output')
            data = json.loads(raw, object_pairs_hook=_unique)
            if not isinstance(data, dict):
                raise LocalFailure('invalid-output')
            return data
        except TimeoutError:
            raise LocalFailure('timeout') from None
        except (OSError, http.client.HTTPException):
            check_deadline()
            raise LocalFailure('local-unavailable') from None
        except (UnicodeError, RecursionError, json.JSONDecodeError):
            raise LocalFailure('invalid-output') from None
        finally:
            if watchdog is not None:
                watchdog.cancel()
            conn.close()
