"""Model providers of the factory. Employees have no tools with any of them: a prompt goes out, a text comes back.

A provider is one entry of TYPES. The user's configuration names providers and gives profiles their models as
`provider:model`; keys are only ever read from the environment variable that the configuration names. One call is one
request: nothing is retried here, because whether an answer may exist decides if the work can be asked for again.
"""

import base64
from contextlib import contextmanager
from dataclasses import replace
import fcntl
import http.client
import ipaddress
import json
import os
import re
import ssl
from threading import Event, Timer
import time
from urllib.parse import urlsplit

from . import settings
from .adapters.claude_cli import IMAGES, ClaudeWorker, SingleFlight, _identity, _SYSTEM
from .checkpoints import _encode, _locked_directory, _replace_private_record
from .core import IN_FLIGHT, MARGIN, REFUSALS, Generation, LargeWorker, LocalFailure
from .reporting.validator import read_regular

_MAX_ANSWER = 4_000_000
_MODEL = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,120}\Z')
_KEY = re.compile(r'[!-~]{8,4096}\Z')


class ProviderError(ValueError):
    pass


def _private_host(host):
    if host == 'localhost' or host.endswith('.local') or host == 'host.docker.internal':
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_loopback or address.is_private


def _loopback(host):
    try:
        return host == 'localhost' or ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class HttpWorker(SingleFlight):
    """One JSON request to a fixed address. Subclasses write the request and read the answer."""
    path, key_env, base_url, vision = '', None, None, False
    context, output = 128_000, 16_000  # tokens

    def __init__(self, name, row, model):
        if not isinstance(model, str) or not _MODEL.fullmatch(model):
            raise ProviderError(f'{name}: write the model identifier of the provider')
        allowed = {'type', 'base_url', 'api_key_env', 'context', 'output', 'vision', 'timeout', 'shared'}
        if set(row) - allowed:
            raise ProviderError(f'providers.{name}: unknown settings {", ".join(sorted(set(row) - allowed))}; known: {", ".join(sorted(allowed))}')
        self.provider, self.model = name, model
        self.key_env = row.get('api_key_env', self.key_env)
        address = urlsplit(row.get('base_url') or self.base_url or '')
        if address.scheme not in ('http', 'https') or not address.hostname or address.username or address.query or address.fragment:
            raise ProviderError(f'providers.{name}: base_url must be the address of the API, for example https://api.example.com/v1')
        if address.scheme == 'http' and not _private_host(address.hostname):
            raise ProviderError(f'providers.{name}: plain http is only accepted for this machine or a private network')
        if address.scheme == 'http' and self.key_env and not _loopback(address.hostname):
            raise ProviderError(f'providers.{name}: a key is only sent over https, or to this same machine')
        self._address = address
        for field, low, high in (('context', 4_096, 4_000_000), ('output', 512, 128_000), ('timeout', 5, 3_600)):
            value = row.get(field, getattr(self, field, 600))
            if type(value) is not int or not low <= value <= high:
                raise ProviderError(f'providers.{name}: {field} must be a whole number from {low} to {high}')
            setattr(self, field, value)
        self.vision = row.get('vision', self.vision) is True
        self._shared = row.get('shared', _private_host(address.hostname)) is True  # one server on this machine serves one request
        small = self.context <= 16_384
        # Three bytes per token is on the safe side for code and accented text. Without a limit the task's own budgets rule.
        self.prompt_limit = None if small else min(LargeWorker.prompt_limit, 3 * (self.context - self.output) - 2_000)
        self.file_limit = 6_000 if small else min(LargeWorker.file_limit, 5 * self.output // 2)

    def _root(self, workspace):
        return settings.HOME / 'run' / 'providers' / self.provider if self._shared else super()._root(workspace)

    def _headers(self, key):
        return {'Authorization': f'Bearer {key}'} if key else {}

    def _post(self, path, headers, body):
        """(status, JSON object or None). Everything is bounded: total time, size, and no redirect is followed."""
        kind = http.client.HTTPSConnection if self._address.scheme == 'https' else http.client.HTTPConnection
        extra = {'context': ssl.create_default_context()} if self._address.scheme == 'https' else {}
        connection = kind(self._address.hostname, self._address.port, timeout=min(30, self.timeout), **extra)
        try:
            connection.connect()
        except (OSError, ssl.SSLError):
            raise LocalFailure('provider-unavailable') from None  # no request ever left
        expired = Event()
        raw_socket = connection.sock

        def expire():
            expired.set()
            try:
                raw_socket.shutdown(2)
            except OSError:
                pass
        raw_socket.settimeout(self.timeout)
        watchdog = Timer(self.timeout, expire)
        watchdog.daemon = True
        watchdog.start()
        try:
            connection.request('POST', self._address.path.rstrip('/') + path, body=json.dumps(body).encode(), headers={
                'Content-Type': 'application/json', 'Accept': 'application/json', 'Connection': 'close', 'User-Agent': 'ai-venture-factory', **headers})
            reply = connection.getresponse()
            raw = reply.read(_MAX_ANSWER + 1)
        except (OSError, http.client.HTTPException) as error:  # the socket's own limit and the watchdog end at the same moment
            raise LocalFailure('timeout' if expired.is_set() or isinstance(error, TimeoutError) else 'provider-outcome-uncertain') from None
        finally:
            watchdog.cancel()
            connection.close()
        if expired.is_set():
            raise LocalFailure('timeout')
        if len(raw) > _MAX_ANSWER:
            raise LocalFailure('provider-outcome-uncertain')
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            data = None
        return reply.status, data if isinstance(data, dict) else None

    @staticmethod
    def _refusal(status):
        """What an error status proves. The service answered with an error, so there is no generation to lose."""
        return {400: 'request-refused', 401: 'login-required', 402: 'quota-exhausted', 403: 'login-required', 404: 'model-unavailable',
                409: 'provider-unavailable', 413: 'request-refused', 422: 'request-refused', 429: 'quota-exhausted', 503: 'provider-unavailable',
                529: 'provider-unavailable'}.get(status, 'provider-outcome-uncertain')

    def chat(self, workspace, prompt, budget, *, system=None, images=()):
        role = system or 'a specialised employee'
        self._check(workspace, prompt, budget, role)
        if self.prompt_limit is None and len(prompt.encode()) + MARGIN + budget > self.context:
            raise LocalFailure('local-task-needs-decomposition')
        if images and not self.vision:
            raise LocalFailure('vision-unavailable')
        if len(images) > IMAGES or any(not isinstance(i, bytes) or i[:8] != b'\x89PNG\r\n\x1a\n' for i in images):
            raise LocalFailure('claude-invalid-request')
        key = os.environ.get(self.key_env, '') if self.key_env else ''
        if self.key_env and not _KEY.fullmatch(key):
            return Generation('key-missing')
        with self._single(workspace) as fd:
            _replace_private_record(fd, IN_FLIGHT, _encode(_identity(os.getpid())))
            started = time.monotonic()
            try:
                status, data = self._post(self.path, self._headers(key), self._body(_SYSTEM.format(role=role), prompt, images,
                                                                                   budget if self.prompt_limit is None else self.output))
            finally:
                os.unlink(IN_FLIGHT, dir_fd=fd)
            elapsed = round(time.monotonic() - started, 6)
        if status != 200:
            return Generation(self._refusal(status))
        if data is None:
            return Generation('provider-outcome-uncertain')
        try:
            text, stop, usage = self._read(data)
        except (KeyError, IndexError, TypeError, AttributeError):
            return Generation('invalid-output')
        metrics = {'latency_seconds': elapsed, 'finish_reason': stop, **{k: v for k, v in usage.items() if type(v) is int and 0 <= v < 10**9}}
        if stop != 'stop' or not isinstance(text, str):
            return Generation('local-output-truncated' if stop == 'length' else 'invalid-output', metrics=metrics)
        return Generation('proposed', text, metrics.get('completion_tokens'), metrics=metrics)


class OpenAICompatible(HttpWorker):
    """POST /chat/completions as spoken by OpenAI, Ollama, LM Studio, vLLM, LiteLLM, Strata and others."""
    path, limit_field = '/chat/completions', 'max_tokens'

    def _body(self, system, prompt, images, output):
        content = prompt if not images else [{'type': 'text', 'text': prompt}, *(
            {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + base64.b64encode(i).decode()}} for i in images)]
        return {'model': self.model, 'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': content}],
                self.limit_field: output, 'stream': False}

    def _read(self, data):
        choice, usage = data['choices'][0], data.get('usage') or {}
        detail = usage.get('completion_tokens_details') or {}
        if choice['message'].get('tool_calls') or choice['message'].get('function_call'):
            return None, 'tool_calls', {}
        return choice['message']['content'], choice.get('finish_reason'), {
            'prompt_tokens': usage.get('prompt_tokens'), 'completion_tokens': usage.get('completion_tokens'), 'reasoning_tokens': detail.get('reasoning_tokens')}


class OpenAI(OpenAICompatible):
    base_url, key_env, vision, limit_field = 'https://api.openai.com/v1', 'OPENAI_API_KEY', True, 'max_completion_tokens'
    context, output = 128_000, 24_000  # reasoning counts as output


class Ollama(OpenAICompatible):
    base_url, context, output = 'http://127.0.0.1:11434/v1', 8_192, 2_048


class Anthropic(HttpWorker):
    path, base_url, key_env, vision = '/v1/messages', 'https://api.anthropic.com', 'ANTHROPIC_API_KEY', True
    context, output = 200_000, 16_000

    def _headers(self, key):
        return {'x-api-key': key, 'anthropic-version': '2023-06-01'}

    def _body(self, system, prompt, images, output):
        content = [{'type': 'text', 'text': prompt}, *({'type': 'image', 'source': {
            'type': 'base64', 'media_type': 'image/png', 'data': base64.b64encode(i).decode()}} for i in images)]
        return {'model': self.model, 'max_tokens': output, 'system': system, 'messages': [{'role': 'user', 'content': content}]}

    def _read(self, data):
        usage = data.get('usage') or {}
        text = ''.join(part['text'] for part in data['content'] if part.get('type') == 'text')
        read = [usage.get(k) or 0 for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')]
        return text, {'end_turn': 'stop', 'max_tokens': 'length'}.get(data.get('stop_reason'), data.get('stop_reason')), {
            'prompt_tokens': sum(read), 'completion_tokens': usage.get('output_tokens')}


TYPES = {'claude-cli': None, 'anthropic': Anthropic, 'openai': OpenAI, 'openai-compatible': OpenAICompatible, 'ollama': Ollama}
# Usable without writing a [providers] table. `claude-cli` needs no key: it is the user's own Claude Code.
BUILT_IN = {'claude-cli': {'type': 'claude-cli'}, 'anthropic': {'type': 'anthropic'}, 'openai': {'type': 'openai'}, 'ollama': {'type': 'ollama'}}


def default_key(kind):
    return getattr(TYPES.get(kind), 'key_env', None)


def known():
    return {**BUILT_IN, **settings.PROVIDERS}


def build(provider, model):
    """The worker of one `provider:model`."""
    row = known().get(provider)
    if row is None:
        raise ProviderError(f'unknown provider {provider}; configured: {", ".join(sorted(known()))}')
    kind = TYPES.get(row['type'], False)
    if kind is False:
        raise ProviderError(f'providers.{provider}: type must be one of {", ".join(TYPES)}')
    if kind is None:
        if not _MODEL.fullmatch(model):
            raise ProviderError('write a model identifier of Claude Code, for example claude-opus-5-6')
        return ClaudeWorker(model)
    return kind(provider, row, model)


class Managed:
    """The worker a role really gets when the user set a fallback or limits. It never widens what the first one may do."""

    def __init__(self, first, second=None, limits=None):
        self.first, self.second, self.limits = first, second, limits or {}
        for name in ('provider', 'model', 'vision', 'file_limit', 'prompt_limit'):
            setattr(self, name, getattr(first, name))

    def marker(self, workspace):
        return self.first.marker(workspace)

    def settle(self, workspace):
        for worker in filter(None, (self.first, self.second)):
            worker.settle(workspace)

    def _spent(self, workspace):
        try:
            return json.loads(read_regular(workspace.root / 'metrics' / 'budget.json', 4_000))
        except FileNotFoundError:
            return {'generations': 0, 'tokens': 0}
        except ValueError:
            raise LocalFailure('budget-exhausted') from None  # an unreadable count is never taken as zero

    def _count(self, workspace, result):
        used = result.metrics or {}
        with _locked_directory(workspace.root / 'metrics', exclusive=True, create=True) as fd:
            spent = self._spent(workspace)
            spent['generations'] += 1
            spent['tokens'] += (used.get('prompt_tokens') or 0) + (used.get('completion_tokens') or 0)
            _replace_private_record(fd, 'budget.json', _encode(spent))

    @contextmanager
    def _slot(self):
        """One of the generations that may run at the same time on this machine, over all projects."""
        most = self.limits.get('concurrency') or 0
        if not most:
            yield
            return
        folder = settings.HOME / 'run' / 'slots'
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        until = time.monotonic() + 900
        while True:
            for n in range(most):
                fd = os.open(folder / f'slot-{n}', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    os.close(fd)
                    continue
                try:
                    yield
                    return
                finally:
                    os.close(fd)
            if time.monotonic() > until:
                raise LocalFailure('provider-busy')
            time.sleep(0.5)

    def chat(self, workspace, prompt, budget, *, system=None, images=()):
        limited = self.limits.get('generations_per_project') or self.limits.get('tokens_per_project')
        if limited:
            spent = self._spent(workspace)
            if any(self.limits.get(f'{k}_per_project') and spent[k] >= self.limits[f'{k}_per_project'] for k in ('generations', 'tokens')):
                return Generation('budget-exhausted')
        with self._slot():
            result = None
            for worker in filter(None, (self.first, self.second)):
                if worker is self.second and ((worker.prompt_limit or 6_000) < len(prompt.encode()) or (images and not worker.vision)):
                    break  # the fallback could not read this one: the certain refusal of the first stands
                try:
                    result = worker.chat(workspace, prompt, budget, system=system, **({'images': images} if images else {}))
                except LocalFailure as error:
                    result = Generation(error.status)
                if worker is self.second:
                    result = replace(result, model=worker.model)
                if result.status not in REFUSALS | {'local-unavailable', 'local-model-unavailable'}:
                    break
        if limited and (result.metrics or result.status not in REFUSALS):
            self._count(workspace, result)
        return result


def test_connection(provider, model):
    """One tiny real request, for `providers test`. Returns the status and what was measured, never the text."""
    from .authorization import authorize
    import tempfile
    with tempfile.TemporaryDirectory(prefix='factory-provider-') as folder:
        root = os.path.realpath(folder)
        os.makedirs(os.path.join(root, '.claude-home'), mode=0o700)
        workspace = authorize(root, root, scope='prototype', origin='direct', synthetic=True)
        try:
            result = build(provider, model).chat(workspace, 'Answer with the single word: ready', 256)
        except LocalFailure as error:
            return {'provider': provider, 'model': model, 'status': error.status}
    return {'provider': provider, 'model': model, 'status': 'ready' if result.status == 'proposed' else result.status, 'measured': result.metrics}
