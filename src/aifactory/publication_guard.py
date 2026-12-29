"""Publishing, deploying, buying and messaging third parties stay the founder's decision, also in unattended sessions.

A PreToolUse hook installed by the factory launchers. It reads the text of a call; it is a commercial control against
an unapproved step of the Director, not a security boundary: a command that hides its intention is not detected."""

import re

_WRAPPERS = frozenset({'if', 'then', 'do', 'else', 'elif', 'while', 'until', '!', '{', 'command', 'exec', 'env', 'nohup', 'time',
                       'sudo', 'builtin', 'xargs', 'npx', 'bunx', 'timeout', 'nice', 'ionice', 'setsid', 'stdbuf'})
_ASSIGNMENT = re.compile(r'[A-Za-z_]\w*\+?=')
_NUMBER = re.compile(r'[+-]?\d+(?:\.\d+)?[smhd]?\Z')
_SHELLS = frozenset({'sh', 'bash', 'zsh', 'dash'})
_HEREDOC = re.compile(r'<<-?\s*[\'"\\]?([A-Za-z_]\w*)')
# Hosting tools: everything that is not local work changes something on a service.
_HOSTING = frozenset({'vercel', 'netlify', 'flyctl', 'fly', 'railway', 'surge', 'ngrok', 'cloudflared', 'wrangler', 'firebase', 'heroku'})
_LOCAL_WORK = frozenset({'dev', 'build', 'whoami', 'list', 'ls', 'help', 'version', 'logs', 'status'})
_PACKAGES = frozenset({'npm', 'pnpm', 'yarn', 'bun', 'cargo', 'docker', 'podman', 'twine', 'poetry', 'uv', 'gem'})
_CLOUD = frozenset({'kubectl', 'helm', 'terraform', 'tofu', 'pulumi', 'gcloud', 'aws', 'az', 'doctl', 'ansible-playbook'})
_CHANGES = frozenset({'apply', 'create', 'delete', 'deploy', 'destroy', 'install', 'patch', 'replace', 'scale', 'sync', 'uninstall',
                      'up', 'update', 'upgrade'})
_VALUED = frozenset({'-c', '-C', '-w', '-F', '--git-dir', '--work-tree', '--namespace', '--prefix', '--filter', '--workspace', '--dir',
                     '--cwd', '--manifest-path', '-H', '--host', '--context', '-n'})
_RELEASE = re.compile(r'(?:pre|post)?(?:deploy|publish|release)(?::|\Z)')


def _without_heredocs(text):
    """(text without the bodies fed to ordinary programs, bodies fed to a shell)."""
    kept, scripts, end, body = [], [], None, []
    for line in text.split('\n'):
        if end is not None:
            if line.strip() == end[0]:
                if end[1]:
                    scripts.append('\n'.join(body))
                end, body = None, []
            else:
                body.append(line)
            continue
        kept.append(line)
        found = _HEREDOC.search(line)
        if found:
            before = line[:found.start()].split()
            end = (found[1], bool(before) and before[-1].rsplit('/', 1)[-1] in _SHELLS)
    return '\n'.join(kept), scripts


def _pieces(text):
    """Word lists of the simple commands, in linear time. Quoted text is one word; a substitution inside double quotes
    is a command of its own."""
    out, words, word, quote, stack, at = [], [], None, None, [], 0

    def close():
        nonlocal words, word
        if word is not None:
            words.append(word)
        if words:
            out.append(words)
        words, word = [], None
    while at < len(text):
        c = text[at]
        at += 1
        if quote == "'":
            if c == "'":
                quote = None
            else:
                word += c
        elif c == '\\':
            if text[at:at + 1] != '\n':
                word = (word or '') + text[at:at + 1]
            at += 1
        elif c == '$' and text[at:at + 1] == '(':
            at += 1
            stack.append((words, word or '', quote))
            words, word, quote = [], None, None
        elif c == ')' and stack and quote is None:
            close()
            words, word, quote = stack.pop()
        elif c == '"':
            quote, word = (None if quote else '"'), word or ''
        elif quote == '"':
            word += c
        elif c == "'":
            quote, word = "'", word or ''
        elif c in ';&|()\n`':
            close()
        elif c.isspace():
            if word is not None:
                words.append(word)
                word = None
        else:
            word = (word or '') + c
    close()
    while stack:  # an unfinished substitution
        words, word, quote = stack.pop()
        close()
    return out


def _commands(text, depth=0):
    """(name, arguments) of every simple command, also inside `sh -c`, `eval` and scripts fed to a shell."""
    text, scripts = _without_heredocs(text)
    for words in _pieces(text):
        at, prefixed = 0, False
        while at < len(words) and (words[at] in _WRAPPERS or _ASSIGNMENT.match(words[at])
                                   or (prefixed and (words[at].startswith('-') or _NUMBER.match(words[at])))):
            prefixed = prefixed or words[at] in _WRAPPERS
            at += 1
        if at == len(words):
            continue
        name, args = words[at].rsplit('/', 1)[-1], words[at + 1:]
        if name in _SHELLS:
            flag = next((n for n, a in enumerate(args) if re.fullmatch(r'-[a-z]*c', a)), None)
            scripts += args[flag + 1:flag + 2] if flag is not None else []
        elif name == 'eval':
            scripts.append(' '.join(args))
        yield name, args
    if depth < 3:
        for script in scripts:
            yield from _commands(script, depth + 1)


def _verbs(args):
    """Arguments without options nor the values that belong to them."""
    found, skip = [], False
    for word in args:
        if skip:
            skip = False
        elif word.startswith('-'):
            skip = word in _VALUED
        else:
            found.append(word)
    return found


# Verbs of connector tools that reach other people or spend money: mcp__<server>__<tool>.
_OUTWARD = re.compile(r'(?:\A|[_-])(?:send|forward|reply|publish|deploy|share|purchase|buy|pay|order|checkout|invite|'
                      r'schedule[_-]message|create[_-]event|respond[_-]to[_-]event)(?:[_-]|\Z)', re.I)


def reason(payload):
    """Why this call needs the founder, or None."""
    tool, args = payload.get('tool_name'), payload.get('tool_input')
    if not isinstance(tool, str) or not isinstance(args, dict):
        return None
    if tool.startswith('mcp__'):
        return 'it reaches other people or spends money' if _OUTWARD.search(tool.split('__')[-1]) else None
    command = args.get('command')
    if tool not in ('Bash', 'Monitor', 'PowerShell') or not isinstance(command, str):
        return None
    for name, args in _commands(command[:200_000]):
        verbs = _verbs(args)
        first, second = (verbs + ['', ''])[:2]
        if name == 'git':
            if first in ('push', 'send-pack', 'request-pull') and '--dry-run' not in args:
                return 'it publishes the repository'
        elif name in ('gh', 'glab', 'hub'):
            reads = first in ('', 'status', 'search', 'help', 'version') or second in ('view', 'list', 'status', 'diff', 'checks', 'clone')
            if not (reads or (first == 'api' and not any(a in ('-X', '--method', '-f', '-F', '--field', '--raw-field', '--input') for a in args))):
                return 'it changes or publishes on a remote service'
        elif name in _HOSTING:
            if first not in _LOCAL_WORK and not {'--help', '--version', '-h', '-v'} & set(args):
                return 'it deploys or opens a public address'
        elif name in _PACKAGES:
            if first in ('publish', 'unpublish', 'upload', 'push', 'deploy') or (
                    first in ('run', 'run-script', 'image') and (_RELEASE.match(second) or second == 'push')):
                return 'it publishes a package or runs a release script'
        elif name in _CLOUD and (name == 'ansible-playbook' or _CHANGES & set(verbs)):
            return 'it changes a remote environment'
    return None


def answer(payload):
    """Hook output for Claude Code: the call is refused, so the session goes on instead of waiting for a person."""
    why = reason(payload)
    if why is None:
        return None
    return {'hookSpecificOutput': {
        'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
        'permissionDecisionReason': f'Founder approval needed: {why}. Leave it prepared, tell the founder the exact command to '
                                    'run, and continue with the rest of the work.'}}


def main():
    """PreToolUse hook: silent unless the user has to decide."""
    import json
    import os
    import sys
    try:
        reply = answer(json.loads(sys.stdin.buffer.read(64 * 1024 * 1024)))
        if reply:
            print(json.dumps(reply), flush=True)
    except Exception:
        pass
    os._exit(0)
