"""Claude Code hook of one project session: shows the founder, with their first words, the address of their 3D office.

It answers only with `systemMessage`, which Claude Code shows to the person and does not give to the model: the address carries
the key of the office. Claude Code also writes it in its own record of the session, which `operator_settings` closes to the file
tools of every project session. Whatever fails here is silent and never stops the prompt.
"""
import os
import signal
import sys


def main():
    try:
        signal.signal(signal.SIGALRM, lambda *_: os._exit(0))
        signal.alarm(4)
        import json
        payload = json.loads(sys.stdin.buffer.read(16 * 1024 * 1024))
        os.environ.pop('FACTORY_SESSION', None)  # this process speaks to the founder, for the launcher that wrote its command
        from . import floor, projects
        text = floor.note(projects.open_project(sys.argv[1]), payload.get('session_id'), payload.get('prompt'))
        if text:
            sys.stdout.write(json.dumps({'systemMessage': text}))
            sys.stdout.flush()
    except BaseException:
        pass
    os._exit(0)
