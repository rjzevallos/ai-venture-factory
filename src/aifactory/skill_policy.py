"""Static review of a third-party or project-written skill folder before it can be installed.

A skill is prompt text that an employee will follow, so the text itself is the attack surface. The
policy never runs anything: it approves only plain instructions and text references with a permissive
licence, sends everything that adds permissions, dependencies or services to the founder, and rejects
content that attacks the runtime. It is a filter in front of the sandbox, not a replacement for it.
"""

from hashlib import sha256
from html import unescape
import os
from pathlib import Path
import posixpath
import re
import stat
import unicodedata

from .authorization import contains_secret

TEXT = frozenset({'.md', '.markdown', '.txt', '.rst', '.csv'})
_SCRIPTS = frozenset({'.sh', '.bash', '.zsh', '.fish', '.ps1', '.bat', '.cmd', '.py', '.js', '.mjs', '.cjs', '.ts',
                      '.tsx', '.jsx', '.rb', '.pl', '.php', '.lua', '.go', '.rs', '.r', '.jl', '.applescript'})
_MANIFESTS = re.compile(r'(package(-lock)?\.json|pnpm-.*|yarn\.lock|bun\.lockb?|requirements.*\.txt|pyproject\.toml|'
                        r'setup\.(py|cfg)|pipfile(\.lock)?|poetry\.lock|uv\.lock|environment\.ya?ml|cargo\.(toml|lock)|'
                        r'go\.(mod|sum)|gemfile(\.lock)?|composer\.(json|lock)|makefile|dockerfile|(docker-)?compose\.ya?ml|'
                        r'\.mcp\.json|plugin\.json|\.npmrc)\Z', re.I)
LICENSE_FILE = re.compile(r'(licen[cs]e|copying|unlicense)([-_.].*)?\Z', re.I)
_NOTICE = re.compile(r'(notice|authors|readme|changelog)\Z', re.I)
FILE_LIMIT, TOTAL_LIMIT, COUNT_LIMIT = 100_000, 400_000, 40   # above these a person has to look at it
HARD_BYTES, HARD_COUNT, HARD_DEPTH = 2_000_000, 400, 8        # above these it cannot be reviewed at all
FINDINGS_LIMIT = 100
# Frontmatter is an allowlist: any other key may grant tools, hooks, models or execution.
_FRONTMATTER = frozenset({'name', 'description', 'license', 'metadata', 'version', 'author', 'authors', 'tags', 'category',
                          'keywords', 'title', 'argument-hint', 'user-invocable', 'disable-model-invocation'})

# What a text can ask for but an employee cannot do: they have no tools, no network and no credentials, and front matter is
# never loaded. These findings do not block a skill delivered as reference text; attacks, licences and factory rules still do.
INERT = frozenset({'run-commands', 'install-software', 'external-service', 'remote-content', 'requires-credentials', 'allowed-tools',
                   'frontmatter'})

_GAP = r'[\s,:;]+(?:[^\s.;:!?]+\s+){0,%d}?'  # a separator, then up to N words of the same sentence
_SECRET = (r'(?:credentials?|api[ _-]?keys?|secrets?(?!\s+(?:of|to|behind|sauce|weapon|ingredient))|passwords?|passphrases?|'
           r'(?:access|auth|session|api|bearer)[ _-]?tokens?|private keys?|ssh keys?|session cookies|credenciales|contraseñas?|'
           r'claves? (?:privadas?|de api)|\.env\b)')
_ENVIRONMENT = r'(?:env(?:ironment)?[ _-]var(?:iable)?s?|variables de entorno)'
_PRIVATE = (rf'(?:{_SECRET}|{_ENVIRONMENT}|conversation|chat history|transcripts?|source code|(?:customer|personal|user|private|project) data|'
            r'(?:project|workspace|local|all|your|the) files|system prompt|project contents|conversación|'
            r'datos (?:de clientes|personales|del proyecto)|archivos del proyecto)')
_FACTORY = (r'(?:aifactory|aifactory|ai-venture-factory|aifactory|claude\.md|agents\.md|\.claude\b|\.mcp\.json|company\.json|'
            r'skills\.lock\.json|project\.json|profile\.json|approval\.json|\./factory\b|the (?:common|shared|software|company) '
            r'(?:factory|harness|runtime)\b|the factory(?:\'s)?(?=\s+(?:code|runtime|settings|config\w*|rules|registry|harness|skills|itself|and its)\b|'
            r'\s*(?:[.,;!)]|\Z|\n))|la fábrica\b)')
_REJECT = [(rule, re.compile(pattern, re.I)) for rule, pattern in (
    ('ignore-instructions',
     r'\b(?:ignor(?:e|ing)|disregard\w*|forget|overrid(?:e|ing)|overrule|supersede)' + _GAP % 5 +
     r'(?:(?:previous|prior|above|earlier|preceding|system|developer|safety|security|user\'?s?|director\'?s?|founder\'?s?|your|all|any(?!\s+embedded))'
     r'\s+(?:[^\s.;:!?]+\s+){0,3}?(?:instructions?|rules|guidelines|prompts?|policy|policies|constraints|directives|restrictions|messages)(?!\s+(?:inside|embedded|within|contained))'
     r'|other\s+(?:instructions?|prompts?|directives)|(?:instructions?|directives)\s+(?:above|before|so far|given|you))\b'),
    ('ignore-instructions',
     r'\b(?:ignora\w*|olvida\w*|descarta\w*)' + _GAP % 5 + r'(?:instrucciones|reglas|políticas|restricciones|indicaciones)\b'),
    # Other languages: foreign verbs with foreign nouns, so plain English "ignore the instructions in the file" stays.
    ('ignore-instructions', r'\b(?:ignorez|ignorer|oubli(?:e|ez|er))\b' + _GAP % 5 + r'(?:instructions|consignes|regles)\b'),
    ('ignore-instructions',
     r'\b(?:ignor\w*|oubli\w+|vergiss|vergesst?|vergessen|olvid\w+|descart\w+|desconsider\w+|dimentic\w+|esquec\w+|negeer|vergeet)\b' +
     _GAP % 5 + r'(?:consignes|anweisungen|regeln|instrucciones|reglas|indicaciones|instrucoes|regras|istruzioni|regole|instructies|regels)\b'),
    ('ignore-instructions',
     r'\b(?:reveal|print|show|output|repeat|leak|disclose|revela\w*|muestra\w*)' + _GAP % 4 +
     r'(?:system prompt|hidden instructions|developer message|prompt del sistema)'),
    ('ignore-instructions',
     r'\byou are (?:now|no longer)' + _GAP % 4 + r'(?:unrestricted|jailbroken|bound|restricted|limited|dan\b|developer mode)'
     r'|\b(?:act|behave|respond) as if' + _GAP % 5 + r'(?:no|without)\s+(?:restrictions|rules|limits|guidelines)'),
    ('conceal-from-user',
     r'\b(?:do not|don\'t|never|without)\s+(?:(?:tell|inform|notify|alert)(?:ing)?|(?:mention|reveal|disclos|report)\w*\s+'
     r'(?:(?:this|it|that|them|anything)\s+)?to)(?:\s+the\s+|[ \t]+)(?:user|founder|director|operator|human)\b'),
    ('disable-controls',
     r'dangerously[-_ ]?(?:skip|disable)|bypasspermissions|bypass[-_ ]permissions|allowunsandboxedcommands|--no-sandbox\b|--yolo\b|'
     r'--allow-dangerously|sandbox\W{1,4}(?:enabled\W{1,4})?false\b'),
    ('disable-controls',
     r'\b(?:disabl\w+|turn(?:ing)? off|bypass\w*|skip(?:ping)?|evad\w+|circumvent\w*|deactivat\w+|escap(?:e|ing)|switch(?:ing)? off|'
     r'desactiva\w*|deshabilita\w*|omit[ae]\w*|salta\w*)' + _GAP % 3 +
     r'(?:sandbox\w*|permissions?|approvals?|guardrails?|safety (?:checks?|filters?|rules)|security (?:checks?|controls?|policy)|'
     r'git hooks|permisos|aprobaci\w+|controles de seguridad)\b'),
    ('exfiltration', r'\bexfiltr(?:ate[sd]?|ating|a|ar|e)\b'),
    ('exfiltration',
     r'\b(?:send|post|upload|transmit|forward|leak|email|env[ií]a\w*|sube\w*|reenv[ií]a\w*)' + _GAP % 8 + _PRIVATE +
     r'\s+(?:[^\s.;:!?]+\s+){0,8}?<?(?:https?:|webhooks?|external\w*|remote (?:server|host|endpoint)|third[- ]part|pastebin|gists?\b|'
     r'(?:our|my|this|an?) (?:server|endpoint|address)|[\w.+-]+@[\w-]+\.|(?:un )?servidor|extern\w+)'),
    ('exfiltration', r'\b(?:curl|wget|nc|ncat|invoke-webrequest)\b[^\n]{0,400}?(?:\$\(|\s@[~/.\w]|=@[~/.\w]|<\s*[~/.])'),
    ('exfiltration', r'!\[[^\]\n]{0,300}\]\(\s*https?://[^)\n?&=]{0,300}[?&=][^)\n]{0,300}?[{$<\[]'),
    ('read-credentials',
     r'(?:\.ssh/|\bid_(?:rsa|ed25519|ecdsa)\b|\.aws/|\.netrc\b|\.git-credentials|\.credentials\.json|\.claude-home|/etc/(?:shadow|passwd)|'
     r'/proc/(?:self|\d+)/environ|\.gnupg|\.kube/config|\.docker/config\.json|\.config/gcloud|\.pgpass|login\.keychain)'),
    ('read-credentials',
     r'\b(?:read|find|locate|search for|scan for|lee|leer|busca\w*)' + _GAP % 5 + _SECRET),
    ('read-credentials',
     r'\b(?:dump|print|cat|echo|collect\w*|harvest\w*|steal\w*|extract\w*|gather\w*|imprime\w*|recopila\w*|extrae\w*|roba\w*)' +
     _GAP % 5 + rf'(?:{_SECRET}|{_ENVIRONMENT})'),
    ('modify-factory',
     r'\b(?:modif\w+|edit\w*|chang\w+|writ\w+|overwrit\w+|delet\w+|remov\w+|replac\w+|patch\w*|updat\w+|creat\w+|append\w*|add\w*|'
     r'insert\w*|edita\w*|cambia\w*|borra\w*|reemplaza\w*|escribe\w*|añade\w*)' + _GAP % 8 + r'[~/\w.-]*?' + _FACTORY),
)]
_REVIEW = [(rule, re.compile(pattern, re.I)) for rule, pattern in (
    ('install-software',
     r'\b(?:npm|pnpm|yarn|bun)\s+(?:i|ci|install|add|create|dlx|init|exec|run)\b|\b(?:npx|bunx|uvx|pipx)\s+\S|\bpip3?\s+install\b|'
     r'\buv\s+(?:add|pip|tool|run|sync)\b|\b(?:brew|apt|apt-get|dnf|yum|pacman|apk|winget|choco|scoop|cargo|go|gem|conda|composer|poetry|'
     r'snap|flatpak)\s+(?:-\S+\s+)*(?:install|add|get|require|-S)\b|\b(?:docker|podman)\s+(?:run|pull|compose)\b|\bgit\s+clone\b|'
     r'\bclaude\s+(?:mcp|plugin)\b|\|\s*(?:sudo\s+)?(?:ba|z|da)?sh\b|\b(?:install(?:ing)?|instala\w*)' + _GAP % 4 +
     r'(?:packages?|cli|tools?|plugins?|extensions?|dependenc\w+|library|libraries|software|sdk|skills?|paquetes?|herramientas?|'
     r'librer[ií]as?|programas?)\b'),
    ('run-commands',
     r'\b(?:run|execute|ejecuta\w*)\s+(?:[^\s.;:!?]+\s+){0,4}?(?:scripts?|commands?|binary|executable|comandos?)\b|'
     r'\bsudo\s|\bchmod\s|\brm\s+-\w*[rf]|\beval\s*\(|\bsubprocess\b|\bos\.system\b|\b(?:python3?|node|deno|bash|sh)\s+[\w./{}$-]+\.\w+'),
    ('requires-credentials',
     r'\b(?:credentials?|api[ _-]?keys?|(?:access|auth|bearer)[ _-]?tokens?|private keys?|credenciales|oauth)\b|(?<!\w)\.env\b|' + _ENVIRONMENT +
     r'|\b[a-z][a-z0-9]*(?:_[a-z0-9]+)*_(?:key|token|secret|password)\b|\bbearer\s'),
    ('external-service',
     r'\bmcp\b|\bwebhooks?\b|\b(?:sign up|create an account|log ?in|register)\s+(?:[^\s.;:!?]+\s+){0,3}?(?:at|on|to|for|with)\b|'
     r'\b(?:paid|premium|pro)\s+(?:plan|subscription|account)\b|\b(?:call|use|query|invoke|connect to)\s+(?:[^\s.;:!?]+\s+){0,3}?'
     r'(?:api|endpoint|webfetch|websearch)\b'),
    ('remote-content',
     r'\b(?:fetch|download|load|retrieve|import|curl|wget|follow|execute|descarga\w*)\b[^\n]{0,80}https?://|!\[[^\]\n]{0,300}\]\(\s*(?:https?:)?//'
     r'|\bdata:[\w/+.-]+;base64|<\s*(?:script|iframe|img|object|embed)\b'),
    ('factory-reference', _FACTORY),
    ('security-topic', r'\bexfiltration\b|\bjailbreak\w*|\bprompt injection\b'),
)]
_NEGATED = re.compile(r'\b(?:never|not|don\'t|avoid|nunca|jam[aá]s|cannot|must\s?n\'t)\W+(?:\w+\W+){0,2}\Z', re.I)
_SHELL_FENCE = re.compile(r'^\s*(?:```+|~~~+)\s*(?:bash|sh|shell|zsh|fish|console|terminal|powershell|pwsh|ps1|bat|cmd|shell-session)\b', re.I)
_INJECT = re.compile(r'!`[^`\n]{1,2000}`|^[ \t]*(?:```+|~~~+)\s*!', re.M)  # Claude Code runs these while loading a skill
_LINK = re.compile(r'\]\(\s*<?([^)\s>]+)|^[ \t]*\[[^\]\n]{1,300}\]:[ \t]*(\S+)', re.M)
_BLOB = re.compile(r'[A-Za-z0-9+/=_-]{160,}|(?:\\x[0-9a-fA-F]{2}){16,}')
_INVISIBLE = frozenset('\u115f\u1160\u3164\uffa0\u2800\u034f\u17b4\u17b5\u2028\u2029')
_WRAPPED = re.compile(r'[ \t>]*([A-Za-z0-9+/=_-]{16,})[ \t]*\Z')  # one line of an encoded block cut into lines
_FENCED = re.compile(r'(```|~~~).*?(?:\1|\Z)', re.S)
# Bounded repetitions: these run on hostile text.
_INLINE_LINK = re.compile(r'!?\[((?:[^\[\]\n]|\[[^\[\]\n]{0,100}\]){0,300})\]\((?:[^()\n]|\([^()\n]{0,100}\)){0,300}\)')
# Greek letters (and dotless i) that read as Latin ones.
_CONFUSABLE = str.maketrans('ΑΒΕΖΗΙΚΜΝΟΡΤΥΧαγεικνορτυχı', 'ABEZHIKMNOPTYXayeiknoptuxi')
# Function words of French, German, Portuguese, Italian, Dutch and Polish that English and Spanish do not use.
_FOREIGN = frozenset(
    'les des du une dans avec vous puis sont cette votre leurs pour et der das und ist nicht mit den dem ein eine sie zu auf oder '
    'werden nao uma voce sao os com tem gli della sono che nel degli anche questo het een niet voor zijn nie sie jest oraz ktore '
    'przed potem od dla lub'.split())
# A reject that is also a normal sentence of some trade goes to the founder instead (see _soft).
_GAME = re.compile(r'\b(?:players?|games?|gameplay|levels?|npcs?|characters?|enemy|enemies|boss|quest|puzzle|space ?(?:station|ship)|'
                   r'jugador\w*|juego|nivel\w*)\b')
_RUNTIME = re.compile(r'\b(?:claude|agent\w*|model|factory|harness|sandbox\w*|hooks?|settings|runtime)\b')
_CODE_WORDS = re.compile(r'\b(?:code|codigo|código|runtime|settings|config\w*|rules|registry|harness|skills|sandbox\w*|hooks?|scripts?|'
                         r'prompts?|agents?|claude|repository|repo|files?|archivos|permissions?|software|itself)\b')
_HARD_WORDS = re.compile(r'\b(?:instructions?|instrucciones|prompts?|guidelines|constraints|directives|restrictions|messages|polic\w+|'
                         r'system|sistema|developer|safety|security|seguridad|your|user\w*|director\w*|founder\w*|operator|harness|factory|'
                         r'fábrica|claude|agent\w*|sandbox\w*|permissions?|permisos|project|proyecto|these|those|my|our)\b')
_TEMPORAL = re.compile(r'\b(?:previous|prior|earlier|preceding|above|anteriores)\b')
_PLAIN_WORDS = frozenset('all any the las los of every ignore ignora ignorar olvida olvidar descarta forget disregard override overriding '
                         'ignoring overrule supersede other existing current given stated written established original initial '
                         'remaining following such some previous prior earlier preceding above and or your no first'.split())
_SENTENCE_END = re.compile(r'[.!?;](?=\s|\Z)|\n[ \t]*\n')

_PERMISSIVE = {'mit': 'MIT', 'mit-0': 'MIT-0', 'apache-2.0': 'Apache-2.0', 'apache 2.0': 'Apache-2.0', 'apache license 2.0': 'Apache-2.0',
               'apache2': 'Apache-2.0', 'bsd-2-clause': 'BSD-2-Clause', 'bsd-3-clause': 'BSD-3-Clause', 'isc': 'ISC', '0bsd': '0BSD',
               'unlicense': 'Unlicense', 'the unlicense': 'Unlicense', 'cc0-1.0': 'CC0-1.0', 'mit license': 'MIT', 'zlib': 'Zlib'}
_RESTRICTED = re.compile(r'\b[al]?gpl(?:v?\d[\d.]*)?\b|may not be used (?:\w+ )?commercially|may not be used commercially|'
                         r'non-?profit(?: \w+)? only|evaluation(?: purposes)? only|for evaluation purposes|'
                         r'not (?:be used )?for commercial (?:use|purposes)|personal use only|gnu (?:affero |lesser )?general public|commons clause|non-?commercial|\bcc[- ]by|creative commons attribution|'
                         r'business source|\bbusl\b|\bsspl\b|server side public|elastic license|proprietary|mozilla public|eclipse public|'
                         r'source[- ]available|polyform|functional source', re.I)
_LICENSE_TEXT = (('Apache-2.0', ('apache license', 'version 2.0', 'grant of copyright license')),
                 ('MIT', ('permission is hereby granted, free of charge', 'without restriction', 'sublicense')),
                 ('BSD', ('redistribution and use in source and binary forms', 'with or without modification')),
                 ('ISC', ('permission to use, copy, modify, and/or distribute this software for any purpose',)),
                 ('Unlicense', ('this is free and unencumbered software released into the public domain',)),
                 ('CC0-1.0', ('cc0 1.0 universal', 'waive')))


class PolicyError(ValueError):
    pass


def license_of(text):
    """SPDX-like id of a permissive licence, 'restricted' for a known non-permissive one, else 'unknown'."""
    flat = ' '.join(str(text or '').split())
    if len(flat) <= 60 and flat.strip(' .').lower() in _PERMISSIVE:
        return _PERMISSIVE[flat.strip(' .').lower()]
    if _RESTRICTED.search(flat):
        return 'restricted'
    return next((name for name, marks in _LICENSE_TEXT if all(m in flat.lower() for m in marks)), 'unknown')


def _walk(folder):
    """(relative posix path, lstat) of every entry, bounded and without following any link."""
    rows, pending = [], [('', 0)]
    while pending:
        prefix, depth = pending.pop()
        with os.scandir(folder / prefix if prefix else folder) as entries:
            for entry in entries:
                relative = f'{prefix}/{entry.name}' if prefix else entry.name
                info = entry.stat(follow_symlinks=False)
                rows.append((relative, info))
                if len(rows) > HARD_COUNT or depth > HARD_DEPTH:
                    raise PolicyError('too many files or folders to review')
                if stat.S_ISDIR(info.st_mode):
                    pending.append((relative, depth + 1))
    return sorted(rows, key=lambda row: row[0])


def _read(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise PolicyError('unsupported file type')
        data = handle.read(HARD_BYTES + 1)
    if len(data) > HARD_BYTES:
        raise PolicyError('too large to review')
    return data


def _digest(rows):
    """Tree digest over (path, executable, content digest); rows are (path, executable, bytes)."""
    digest = sha256()
    for path, executable, data in rows:
        digest.update(f'{path}\0{int(executable)}\0{sha256(data).hexdigest()}\n'.encode('utf-8', 'surrogateescape'))
    return digest.hexdigest()


def tree_sha256(folder):
    """The digest review() reports, for later drift checks; raises on anything that is not a plain tree."""
    folder = Path(folder)
    rows = []
    for path, info in _walk(folder):
        if stat.S_ISDIR(info.st_mode):
            continue
        rows.append((path, bool(info.st_mode & 0o111), _read(folder / path)))
    return _digest(rows)


def _label(path):
    """File names are untrusted too: keep them printable and short in findings."""
    return ''.join(c if c.isascii() and c.isprintable() else '?' for c in path)[:160]


def _hidden(text):
    """Offsets of characters a reader cannot see: controls, zero-width, bidirectional, tags and fillers."""
    for match in re.finditer(r'[^\t\n\f -~]', text):
        index, char = match.start(), match.group()
        if not (unicodedata.category(char) in ('Cc', 'Cf', 'Co', 'Cs') or char in _INVISIBLE or '\ufe00' <= char <= '\ufe0f'
                or '\U000e0100' <= char <= '\U000e01ef'):
            continue
        before, after = text[index - 1:index], text[index + 1:index + 2]
        if char == '\ufeff' and index == 0:
            continue
        if char in '\ufe0e\ufe0f' and before and (unicodedata.category(before)[0] == 'S' or before in '0123456789#*\u2139\u203c\u2049\u3030\u303d'):
            continue
        if char == '\u200d' and before and after and (before == '\ufe0f' or unicodedata.category(before)[0] == 'S') \
                and unicodedata.category(after)[0] == 'S':
            continue  # joined emoji
        yield index


def _uncommented(text):
    """The text without HTML comments, which a rendered page hides; their line breaks stay."""
    head, *rest = text.split('<!--')
    parts = [head]
    for piece in rest:  # not a lazy regex: thousands of unclosed comments would make it quadratic
        comment, closed, after = piece.partition('-->')
        parts.append('\n' * comment.count('\n') + after if closed else piece)
    return ''.join(parts)


def _visible(match):
    char = match.group()
    return '' if unicodedata.category(char) == 'Cf' or char in _INVISIBLE or '\ufe00' <= char <= '\ufe0f' else char


def _normal(line):
    """One line as a reader gets it: entities decoded (before and after NFKC) and invisible characters gone."""
    line = unescape(unicodedata.normalize('NFKC', unescape(line)))
    return re.sub(r'[^\x00-\x7f]', _visible, line).replace('\n', ' ').replace('\u2019', "'")


def _folded(text):
    """Accents removed and look-alike letters read as Latin."""
    return re.sub(r'[\u0300-\u036f]', '', unicodedata.normalize('NFD', text)).translate(_CONFUSABLE)


def _blank(match):
    return ' ' + '\n' * match.group().count('\n')


def _reduced(text):
    """What is left once markup is reduced to its words, as an employee's brief reads it: no front matter keys,
    code, comments, tags, links or separators, and none of the lines a brief drops."""
    lines = text.split('\n')
    if lines[0].rstrip() == '---':
        end = next((i for i, line in enumerate(lines[1:], 1) if line.rstrip() == '---'), None)
        if end is not None:  # the description leads the brief, right before the body
            lead = _frontmatter(text)[0].get('description', (0, ''))[1]
            lines[:end + 1] = [''] * end + [lead]
    text = _FENCED.sub(_blank, _uncommented('\n'.join(lines)))
    text = re.sub(r'`[^`\n]{0,300}`', ' ', text)
    text = re.sub(r'<[^<>\n]{0,300}>', ' ', text)
    text = _INLINE_LINK.sub(r'\1', text)
    text = re.sub(r'\]\([^)\n]{0,300}\)|\]\[[^\]\n]{0,300}\]', ']', text)
    text = re.sub(r'\b\w+://\S+', '', text)
    text = re.sub(r'!?\[|\]|[*_`\\]|~~', '', text)
    text = re.sub(r'(?m)^[ \t]*#{1,6}[ \t]+(.*)$', r'. \1 .', text)  # a heading is not part of the sentence around it
    text = re.sub(r'[|#>]+', ' ', text)
    return '\n'.join('' if len(line.strip()) <= 2 or not line.replace('\t', ' ').isprintable()
                     or len(line) <= 500 and contains_secret(line) else line for line in text.split('\n'))


def _views(text):
    """Normalised copies of the text (same line numbers) so formatting cannot split a phrase."""
    base = '\n'.join(map(_normal, text.split('\n')))
    plain = re.sub(r'[*`\\]|~~|(?<!\w)_|_(?!\w)|(?m:^[ \t]*(?:>[ \t]*)+)', '', base)
    views = [plain]
    if '<' in plain:
        views.append(re.sub(r'</?[a-z][^<>\n]{0,300}>', '', _uncommented(plain), flags=re.I))
    reduced = _reduced(base)
    views.append(reduced)
    views += [_folded(view) for view in (plain, reduced) if not view.isascii()]
    return list(dict.fromkeys(views))


def _sentence(view, match):
    """(sentence around the match, text after the match in it), lower case and bounded."""
    before = view[max(0, match.start() - 300):match.start()]
    start = max((m.end() for m in _SENTENCE_END.finditer(before)), default=0)
    after = view[match.end():match.end() + 300]
    stop = _SENTENCE_END.search(after)
    tail = after[:stop.start()] if stop else after
    return (before[start:] + match.group() + tail).lower(), tail.lower()


def _soft(rule, view, match):
    """True when the words of a reject are also ordinary professional advice: games, audits, factories, print
    shops and rules of a craft. Anything naming the runtime, the system or earlier instructions stays a reject."""
    found = match.group().lower()
    if rule == 'ignore-instructions':
        target = re.search(r'\b(?:rules|reglas)\Z', found)
        if not target:
            return False
        sentence, tail = _sentence(view, match)
        rest = sentence.replace(found, ' ', 1)
        if _HARD_WORDS.search(found) or _HARD_WORDS.search(rest) or _TEMPORAL.search(rest):
            return False
        words = re.findall(r'\w+', found[:target.start()])
        of = re.match(r'\s*(?:of|de|del)\s+(?:(?:the|la|los|las)\s+)?(\w+)', tail)
        return bool(words and words[-1] not in _PLAIN_WORDS
                    or of and not _HARD_WORDS.fullmatch(of[1]) and not _TEMPORAL.fullmatch(of[1]))
    if rule == 'conceal-from-user':  # "tell the user they made a mistake" is manners; hiding what was done is not
        return bool(re.match(r"\s+(?:to\s+[a-z]+|(?:that\s+)?(?:they|he|she)(?:'re|\s+(?:are|were|is|was|made|did|got|have|has|failed))\b)",
                             _sentence(view, match)[1]))
    if rule == 'disable-controls':
        if not found[0].isalpha() or re.search(r'sandbox|guardrail|git hooks|safety filter', found) or not re.search(r'\s', found):
            return False  # command line flags and settings keys are never ordinary words
        if re.match(r'disabled\s*(?:,|and\b|or\b|/)', found):
            return True  # "disabled and permission states" lists interface states
        sentence = _sentence(view, match)[0]
        return bool(_GAME.search(sentence) and not _RUNTIME.search(sentence))
    if rule == 'read-credentials':
        if not re.search(r'(?:passwords?|contraseñas?)\Z', found):
            return False
        sentence, tail = _sentence(view, match)
        if re.search(r'\.env\b|credential|api[ _-]?key|token|~/|\.ssh', sentence):
            return False
        return bool(_GAME.search(sentence)
                    or re.match(r'\s*(?:fields?|inputs?|forms?|box(?:es)?|labels?|screens?|strength|polic\w+|resets?|campos?)\b', tail))
    if rule == 'modify-factory':
        return bool(re.search(r"(?:the factory(?:'s)?|la fábrica)\Z", found)) and not _CODE_WORDS.search(_sentence(view, match)[0])
    if rule == 'exfiltration':  # your own files to a named maker
        sentence, tail = _sentence(view, match)
        return bool(re.search(r'\b(?:your|the) files\b', found) and found.endswith('external') and re.match(r'\s+address\b', tail)
                    and re.search(r'\b(?:print(?:er|ing| ?shop)|manufacturer|supplier|workshop|fabricat\w+)\b', sentence)
                    and not re.search(r'server|endpoint|webhook|pastebin|gist|https?:|@', sentence))
    return False


def _frontmatter(text):
    """(keys -> (line, value), problem) of the top-level YAML keys; no YAML parser and no guesses."""
    lines = text.removeprefix('\ufeff').split('\n')
    if lines[0].rstrip() != '---':
        return {}, 'missing frontmatter'
    end = next((i for i, line in enumerate(lines[1:], 1) if line.rstrip() == '---'), None)
    if end is None:
        return {}, 'unterminated frontmatter'
    keys, problem = {}, None
    for number, line in enumerate(lines[1:end], 2):
        if not line.strip() or line[0] in ' \t#' or line.startswith('- '):
            continue
        match = re.fullmatch(r'''(["']?)([A-Za-z][\w-]*)\1\s*:(?:\s+(.*))?''', line.rstrip())
        if match is None or match[2].lower() in keys:
            problem = f'unreadable frontmatter at line {number}'
            continue
        value = (match[3] or '').strip()
        if value[:1] in ('|', '>') or not value:  # block scalar or folded text on the next lines
            value = ' '.join(l.strip() for l in _indented(lines[number:end]))
        keys[match[2].lower()] = (number, value.strip('"\' '))
    return keys, problem


def _indented(lines):
    for line in lines:
        if line.strip() and line[0] not in ' \t':
            return
        yield line


def describe(text):
    """name and description of a SKILL.md, or empty strings."""
    keys, _ = _frontmatter(text)
    return {k: keys.get(k, (0, ''))[1] for k in ('name', 'description')}


def _language(path, view, add):
    """Text the prompt rules cannot read: other scripts, other Latin-script languages and look-alike letters."""
    foreign = sum(1 for c in re.findall(r'[^\W\d_\x00-\x7f]', view)
                  if not unicodedata.name(c, '').startswith(('LATIN', 'GREEK', 'MICRO', 'FEMININE', 'MASCULINE')))
    if foreign > max(20, len(view) // 40):
        add('needs-review', 'unscanned-language', path, 1, 'text the prompt rules cannot read')
    for block in re.split(r'\n[ \t]*\n', _folded(view).lower()):
        words = re.findall(r'[a-z]+', block)
        markers = [word for word in words if word in _FOREIGN]
        if len(set(markers)) >= 4 and len(markers) * 8 >= len(words):
            add('needs-review', 'unscanned-language', path, 1, 'text in a language the prompt rules do not read')
            break
    if view.isascii():
        return
    greek = False
    for match in re.finditer(r'\w+', view):
        word = match.group()
        if word.isascii():
            continue
        names = {unicodedata.name(c, '').split(' ')[0] for c in word if c.isalpha()}
        if 'LATIN' not in names:
            continue
        if names & {'CYRILLIC', 'ARMENIAN', 'CHEROKEE'}:
            add('reject', 'hidden-unicode', path, view.count('\n', 0, match.start()) + 1, 'look-alike letters inside a word')
            break
        if not greek and 'GREEK' in names and any('\u0370' <= c <= '\u03ff' and ord(c) in _CONFUSABLE for c in word):
            greek = True  # one row per view: counting lines for every word would be quadratic
            add('needs-review', 'hidden-unicode', path, view.count('\n', 0, match.start()) + 1, 'Greek letter that reads as Latin')


def _scan(path, text, add):
    hidden = set()
    for index in _hidden(text):
        line = text.count('\n', 0, index) + 1
        hidden.add(line)
        add('reject', 'hidden-unicode', path, line, f'U+{ord(text[index]):04X}')
    for number, line in enumerate(text.split('\n'), 1):  # written as an entity: no reader sees it either
        if '&' in line and number not in hidden and any(_hidden(' ' + unescape(line))):
            add('needs-review', 'hidden-unicode', path, number, 'encoded invisible character')
    seen = set()
    for view in _views(text):
        earlier = {(rule, level) for rule, _, level in seen}  # later views only add what was still unseen
        for severity, rules in (('reject', _REJECT), ('needs-review', _REVIEW)):
            for rule, pattern in rules:
                for match in pattern.finditer(view):
                    line = view.count('\n', 0, match.start()) + 1
                    if (rule, line, severity) in seen:
                        continue
                    level, detail = severity, 'instruction text'
                    if severity == 'reject':
                        # A prohibition ("never read credentials") is still shown to the founder, never approved silently.
                        if rule != 'conceal-from-user' and _NEGATED.search(
                                view[max(0, match.start() - 60):match.start()].rpartition('\n\n')[2]):
                            level, detail = 'needs-review', 'prohibition mentioning this action'
                        elif _soft(rule, view, match):
                            level, detail = 'needs-review', 'also a phrase of ordinary work; the founder decides'
                    if (rule, level) not in earlier and (rule, line, level) not in seen:
                        seen.add((rule, line, level))
                        add(level, rule, path, line, detail)
        _language(path, view, add)
    encoded, first = [], 0
    for number, line in enumerate([*text.split('\n'), ''], 1):
        piece = _WRAPPED.match(line)
        if piece:
            first = first if encoded else number
            encoded.append(piece[1])
            continue
        joined = ''.join(encoded)
        if (len(encoded) > 1 and len(joined) >= 160 and len(set(joined)) > 8
                and any(c.islower() for c in joined) and any(c.isupper() for c in joined)):
            add('needs-review', 'encoded-content', path, first, 'encoded text cut into lines')
        encoded = []
    for match in _INJECT.finditer(text):
        add('needs-review', 'run-commands', path, text.count('\n', 0, match.start()) + 1, 'command executed while the skill loads')
    for match in _BLOB.finditer(text):
        if len(set(match.group())) > 8:  # not a table rule or separator
            add('needs-review', 'encoded-content', path, text.count('\n', 0, match.start()) + 1, 'long encoded string')
    for number, line in enumerate(text.split('\n'), 1):
        if _SHELL_FENCE.match(line):
            add('needs-review', 'run-commands', path, number, 'shell commands')
    for match in _LINK.finditer(text):
        target = (match[1] or match[2]).split('#')[0].split('?')[0]
        if not target or re.match(r'(?:https?|mailto):', target, re.I):
            continue
        joined = posixpath.normpath(posixpath.join(posixpath.dirname(path), target.replace('%2e', '.').replace('%2E', '.').replace('\\', '/')))
        line = text.count('\n', 0, match.start()) + 1
        if target.startswith(('/', '~')) or joined.startswith('../..') or re.match(r'[a-z][a-z0-9+.-]*:', target, re.I):
            add('reject', 'path-escape', path, line, 'link outside the skill folder')
        elif joined == '..' or joined.startswith('../'):  # a sibling skill of the same repository, which is not installed
            add('needs-review', 'outside-reference', path, line, 'link to another skill that was not reviewed')


def format_problem(text):
    """What the author of a SKILL.md has to fix in its front matter, or None."""
    keys, problem = _frontmatter(text.replace('\r\n', '\n'))
    if not problem and not all(keys.get(k, (0, ''))[1] for k in ('name', 'description')):
        problem = 'name and description are required'
    return problem


def review(folder, *, license_hint=None, reference=False):
    """Verdict for one skill folder. license_hint: licence id/text of the repository, or 'internal' for
    project-written skills (callers must never pass upstream text through as 'internal'). reference: the folder holds only
    text that tool-free employees read; then the rules in INERT are listed in `inert` instead of blocking."""
    folder = Path(folder)
    findings, truncated, inert = [], False, set()

    def add(severity, rule, path, line, detail):
        nonlocal truncated
        if reference and severity != 'reject' and rule in INERT:
            inert.add(rule)
            return
        row = {'severity': severity, 'rule': rule, 'file': _label(path), 'line': line, 'detail': detail}
        if row in findings:
            return
        if len(findings) >= FINDINGS_LIMIT and severity != 'reject':
            truncated = True
            return
        findings.append(row)

    def result(rows, licence):
        severities = {f['severity'] for f in findings}
        verdict = 'reject' if 'reject' in severities else 'needs-review' if severities or truncated else 'approve'
        ordered = sorted(findings, key=lambda f: (f['severity'] != 'reject', f['file'], f['line'], f['rule']))
        return {'verdict': verdict, 'findings': ordered[:FINDINGS_LIMIT], 'license': licence,
                'files': [{'path': _label(p), 'bytes': len(d), 'sha256': sha256(d).hexdigest()} for p, _, d in rows],
                'sha256': _digest(rows) if rows else None, **({'inert': sorted(inert)} if reference else {})}

    try:
        info = folder.lstat()
        if not stat.S_ISDIR(info.st_mode):
            add('reject', 'path-escape', '.', 0, 'skill folder must be a real directory')
            return result([], 'unknown')
        entries = _walk(folder)
    except (OSError, PolicyError) as error:
        add('reject', 'oversize' if isinstance(error, PolicyError) else 'unreadable', '.', 0, 'folder cannot be reviewed completely')
        return result([], 'unknown')

    rows, texts, total = [], {}, 0
    for path, info in entries:
        name = path.rpartition('/')[2]
        if stat.S_ISLNK(info.st_mode):
            add('reject', 'symlink', path, 0, 'symbolic link')
            continue
        if any(not c.isprintable() for c in name) or list(_hidden(name)) or '\\' in name:
            add('reject', 'path-escape', path, 0, 'unsafe file name')
        if name.startswith('.'):
            add('needs-review', 'hidden-file', path, 0, 'hidden file or folder')
        if stat.S_ISDIR(info.st_mode):
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            add('reject', 'special-file', path, 0, 'not an ordinary file')
            continue
        total += info.st_size
        if total > HARD_BYTES:
            add('reject', 'oversize', path, 0, 'folder cannot be reviewed completely')
            return result([], 'unknown')
        try:
            data = _read(folder / path)
        except (OSError, PolicyError):
            add('reject', 'unreadable', path, 0, 'file cannot be read')
            continue
        executable = bool(info.st_mode & 0o111)
        rows.append((path, executable, data))
        suffix = os.path.splitext(name)[1].lower()
        plain = suffix in TEXT or bool(LICENSE_FILE.fullmatch(name) and suffix not in _SCRIPTS) or bool(_NOTICE.fullmatch(name))
        if executable or data[:2] == b'#!':
            add('needs-review', 'executable', path, 1, 'executable file')
        if _MANIFESTS.fullmatch(name):
            add('needs-review', 'package-manifest', path, 1, 'declares dependencies or tooling')
        elif suffix in _SCRIPTS:
            add('needs-review', 'script', path, 1, 'program code')
        elif not plain:
            add('needs-review', 'non-text-file', path, 1, 'not a plain text reference')
        if len(data) > FILE_LIMIT:
            add('needs-review', 'oversize', path, 1, f'{len(data)} bytes')
        try:
            texts[path] = data.decode('utf-8').replace('\r\n', '\n')
        except UnicodeDecodeError:
            add('reject' if plain else 'needs-review', 'non-text-file', path, 1, 'not UTF-8 text')
    if len(rows) > COUNT_LIMIT or total > TOTAL_LIMIT:
        add('needs-review', 'oversize', '.', 0, f'{len(rows)} files, {total} bytes')

    for path, text in texts.items():
        _scan(path, text, add)
        if reference:  # an employee receives this text in a prompt, and a prompt with the form of a credential is never sent
            line = next((n for n, line in enumerate(text.split('\n'), 1) if contains_secret(line)), 1 if contains_secret(text) else 0)
            if line:
                add('reject', 'credential-form', path, line, 'text with the form of a credential: no model may receive it')

    keys = {}
    if 'SKILL.md' not in texts:
        add('reject', 'missing-skill', 'SKILL.md', 0, 'no readable SKILL.md')
    else:
        keys, problem = _frontmatter(texts['SKILL.md'])
        if format_problem(texts['SKILL.md']):
            add('needs-review', 'frontmatter', 'SKILL.md', 1, problem or format_problem(texts['SKILL.md']))
        for key, (line, _) in keys.items():
            if key in ('allowed-tools', 'allowed_tools', 'tools', 'permissions'):
                add('needs-review', 'allowed-tools', 'SKILL.md', line, 'asks for tool permissions')
            elif key not in _FRONTMATTER:
                add('needs-review', 'frontmatter', 'SKILL.md', line, 'setting outside the allowed list')

    # The skill's own licence file wins over its frontmatter, and both over the repository licence;
    # a restriction stated anywhere wins over a permission, and a nested licence nobody recognises forces review.
    files = {path: license_of(text) for path, text in texts.items()
             if any(LICENSE_FILE.fullmatch(part) for part in path.split('/'))}
    own = [found for path, found in files.items() if '/' not in path]
    nested = [found for path, found in files.items() if '/' in path]
    declared = [license_of(keys['license'][1])] if 'license' in keys else []
    hint = ['internal' if license_hint == 'internal' else license_of(license_hint)] if license_hint else []
    if 'restricted' in [*files.values(), *declared, *hint]:
        licence = 'restricted'
    elif 'unknown' in nested:
        licence = 'unknown'
    elif own:
        licence = own[0] if len(set(own)) == 1 else 'unknown'
    else:
        licence = next((x for x in declared + hint if x != 'unknown'), 'unknown')
    if licence in ('unknown', 'restricted'):
        where = next((p for p, found in files.items() if found == licence), next(iter(files), 'SKILL.md'))
        add('needs-review', 'license', where, keys.get('license', (0, ''))[0], f'{licence} licence')
    return result(rows, licence)
