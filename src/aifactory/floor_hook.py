"""Claude Code hook of one project session: tells its office which hook fired and which tool it names.

The project is resolved from its exact id, fixed by the launcher, never from the session. Prompts, arguments and results in
the payload are never recorded. It prints nothing (hook output would enter the session) and always exits 0: the office
cannot block the work.
"""
import os
import signal
import sys


def main():
    try:
        signal.signal(signal.SIGALRM, lambda *_: os._exit(0))
        signal.alarm(3)
        import json
        payload = json.loads(sys.stdin.buffer.read(16 * 1024 * 1024))
        from . import floor, projects
        project = projects.open_project(sys.argv[1])
        floor.session_event(project.workspace(), payload.get('hook_event_name'), payload.get('tool_name'))
    except BaseException:
        pass
    os._exit(0)
