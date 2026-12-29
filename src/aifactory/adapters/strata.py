"""One fixed, proposal-only Strata client shared by the factory entry points."""

import os
import re
import time

from .. import settings
from ..authorization import contains_secret
from ..checkpoints import _replace_private_record
from ..core import COMPLETION as _COMPLETION, CONTEXT as _CONTEXT, IN_FLIGHT as _IN_FLIGHT, MARGIN as _MARGIN, SYSTEM as _SYSTEM
from ..core import Generation as StrataResult, LocalFailure
from .local_http import LocalClient

_Client = LocalClient

MODEL = 'qwen4-35b-a3b-swift-gsq-rco-iq3_s'
_SHARED_ROOT = settings.HOME / 'run' / 'strata-generation'  # one server, one generation at a time over all projects


class StrataAdapter(_Client):
    _host, _port = '127.0.0.1', 8081
    _paths = frozenset({('GET','/health'), ('GET','/v1/models'), ('POST','/v1/chat/completions')})
    _model, _context, _overhead = MODEL, _CONTEXT, _MARGIN

    def __init__(self, *, token=None, timeout=60):
        if token is not None and (not isinstance(token, str) or not re.fullmatch(r'[!-~]{1,2048}', token)):
            raise ValueError('invalid explicit local authentication')
        super().__init__(timeout=timeout)
        self._token = token

    def _headers(self):
        return {'Authorization': f'Bearer {self._token}'} if self._token is not None else {}

    def _lock_path(self, workspace):
        return _SHARED_ROOT  # not per-harness or per-job

    def release(self, workspace):
        return 'release-not-supported'

    def _available(self):
        models = self._request('GET','/v1/models').get('data')
        if not isinstance(models, list):
            raise LocalFailure('invalid-output')
        if sum(isinstance(m, dict) and m.get('id') == MODEL for m in models) != 1:
            raise LocalFailure('local-model-unavailable')

    def probe(self, workspace):
        try:
            with self._single(workspace):
                self._request('GET','/health')
                self._available()
            return 'available'
        except LocalFailure as error:
            return error.status
        except OSError:
            return 'local-unavailable'
        except (ValueError, RecursionError):
            return 'invalid-output'

    def _chat(self, workspace, prompt, predict):
        if (type(predict) is not int or not 256 <= predict <= _COMPLETION
                or len(prompt.encode()) + _MARGIN + predict > _CONTEXT):
            raise LocalFailure('local-task-needs-decomposition')
        if contains_secret(prompt):
            raise LocalFailure('network-not-authorized')
        with self._single(workspace) as root:
            whole, self.timeout = self.timeout, min(10, self.timeout)
            try:  # nothing has been sent yet: a server that is off is known at once, not after a whole generation time
                self._available()
            except LocalFailure as error:
                raise LocalFailure('local-unavailable' if error.status == 'timeout' else error.status) from None
            finally:
                self.timeout = whole
            _replace_private_record(root, _IN_FLIGHT, b'pending\n')
            started = time.monotonic()
            data = self._request('POST','/v1/chat/completions',{
                'model':MODEL,'messages':[{'role':'system','content':_SYSTEM},{'role':'user','content':prompt}],
                'temperature':0.1,'max_tokens':predict,'stream':False,
            })
            elapsed = time.monotonic()-started
            choices = data.get('choices')
            if data.get('model') != MODEL:
                raise LocalFailure('local-model-not-authorized')
            if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
                raise LocalFailure('invalid-output')
            choice = choices[0]
            reason = choice.get('finish_reason')
            if reason not in ('stop','length','content_filter','tool_calls'):
                raise LocalFailure('local-output-truncated')
            os.unlink(_IN_FLIGHT,dir_fd=root)
            os.fsync(root)
        metrics = {'latency_seconds':round(elapsed, 6), 'finish_reason':reason}
        usage = data.get('usage',{})
        if not isinstance(usage, dict):
            raise LocalFailure('invalid-output')
        detail = usage.get('completion_tokens_details') or {}
        if not isinstance(detail, dict):
            raise LocalFailure('invalid-output')
        for field, value in (('prompt_tokens',usage.get('prompt_tokens')),('completion_tokens',usage.get('completion_tokens')),
                             ('reasoning_tokens',detail.get('reasoning_tokens',usage.get('reasoning_tokens')))):
            if value is not None:
                if type(value) is not int or not 0 <= value <= _CONTEXT:
                    raise LocalFailure('invalid-output')
                metrics[field] = value
        if metrics.get('completion_tokens',0) > predict or reason == 'length':
            return StrataResult('local-output-truncated', metrics=metrics, tokens=metrics.get('completion_tokens'))
        if (metrics.get('prompt_tokens',0) + predict > _CONTEXT
                or ('reasoning_tokens' in metrics and metrics['reasoning_tokens'] > metrics.get('completion_tokens',predict))):
            return StrataResult('local-task-needs-decomposition', metrics=metrics)
        timings = data.get('timings')
        if isinstance(timings, dict):
            speed = timings.get('predicted_per_second')
            if type(speed) in (int,float) and 0 <= speed <= 10**9:
                metrics['generation_tokens_per_second'] = speed
        message = choice.get('message')
        if (reason != 'stop' or not isinstance(message, dict) or message.get('role') != 'assistant'
                or message.get('tool_calls') or message.get('function_call') or not isinstance(message.get('content'), str)):
            return StrataResult('invalid-output', metrics=metrics)
        # Never pass reasoning_content to a caller, repair, report or process log.
        text = message['content']
        return StrataResult('proposed', text, metrics.get('completion_tokens'), metrics=metrics)
