"""MCP server of one project, started by its own session: workflows, skills, Human Resources and technology.

Newline-delimited JSON-RPC on stdio. The project is fixed by whoever launches the server and cannot be chosen by a call.
Nothing here approves, publishes or runs generated code outside the isolation.
"""

import json
import os
import sys

from . import settings
from .authorization import contains_secret
from .checkpoints import _unique
from .core import InvalidTask

NAME, VERSION = 'factory-workflows', '1.0.0'
_FRAME, _TEXT, _HR_TEXT = 48_000, 16_384, 48_000  # bytes: one request, one result and one Human Resources result
_VERSIONS = frozenset({'2024-11-05', '2025-03-26', '2025-06-18', '2025-11-25'})
# Everything else of the session's environment is dropped before any work: only the login, the user's own switches and the
# provider keys that the user's configuration names.
_KEPT = {'LANG', 'LC_CTYPE', 'HOME', 'CLAUDE_CONFIG_DIR', 'CLAUDE_CODE_OAUTH_TOKEN', 'FACTORY_SHARED_CLAUDE_LOGIN', 'FACTORY_CLAUDE_BIN', 'FACTORY_NODE',
         'AIFACTORY_HOME', 'AIFACTORY_CONFIG'}

_SKILLS_TOOL={
    'name':'company_skills',
    'description':'Find, install or write one reviewed skill for an employee of this project. search needs competency; '
                  'acquire needs source and employee (optional skill, ref); author needs skill (a new id of up to 32 lower-case letters, digits and hyphens), content (an original SKILL.md that '
                  'starts with name and description between --- lines) and employee; '
                  'status lists installed and pending skills. A skill that needs review waits for the founder.',
    'inputSchema':{'type':'object','additionalProperties':False,'required':['action'],'properties':{
        'action':{'enum':['search','acquire','author','status']},
        **{name:{'type':'string','minLength':1,'maxLength':cap} for name,cap in (
            ('competency',200),('source',300),('skill',120),('ref',120),('employee',64),('content',12_000))}}},
    'annotations':{'readOnlyHint':False,'destructiveHint':False,'idempotentHint':True,'openWorldHint':True},
}


def company_skills(project, args):
    """The refusal text is what lets the Director choose another skill, so it is returned instead of hidden."""
    limits={k:v.get('maxLength',16) for k,v in _SKILLS_TOOL['inputSchema']['properties'].items()}
    if (not isinstance(args,dict) or not args.keys()<=limits.keys()
            or any(not isinstance(v,str) or not 1<=len(v)<=limits[k] for k,v in args.items())):
        raise InvalidTask('Expected an action and its bounded text fields.')
    from . import skill_acquisition
    try:
        return skill_acquisition.tool(project,args)
    except ValueError as error:
        text=str(error)[:500]
        raise InvalidTask('Skill refused.' if contains_secret(text) else text or 'Skill refused.') from None


_HR_TOOL={
    'name':'company_hr',
    'description':'Human Resources and technology of this project: hire, train by real GitHub stars, add the skill the founder chose, try people out '
                  'with a real sample, compare the same person with and without one skill, replace, update a skill, roll it back or take it away, show the team, compare platforms and install free official tools. '
                  'Call action guide first: it explains every field. Never starts a venture, approves or publishes.',
    'inputSchema':{'type':'object','additionalProperties':False,'required':['action'],'properties':{
        'action':{'enum':['guide','team','tools','install','hire','train','skill','update','rollback','remove','trial','compare','replace','platform']},
        **{name:{'type':'string','minLength':1,'maxLength':cap} for name,cap in (
            ('employee',64),('tool',40),('skill',64),('subject',48),('source',400),('content',24_000),('capability',80),('words',600))},
        'again':{'type':'boolean'},'change_choice':{'type':'boolean'},'repeats':{'type':'integer','minimum':1,'maximum':3},'capabilities':{'type':'array','maxItems':6},
        **{name:{'type':'object'} for name in ('profile','sample','decision')}}},
    'annotations':{'readOnlyHint':False,'destructiveHint':False,'idempotentHint':False,'openWorldHint':True},
}


def company_hr(project, args):
    """Refusals explain what to correct, so they are returned; the text of a skill never is."""
    if not isinstance(args,dict) or not args.keys()<=_HR_TOOL['inputSchema']['properties'].keys():
        raise InvalidTask('Expected an action and its fields.')
    from . import hr
    try:
        return hr.tool(project,args)
    except ValueError as error:
        text=str(error)[:4000]
        raise InvalidTask('Request refused.' if contains_secret(text) else text or 'Request refused.') from None


def _json(value):
    return json.dumps(value, ensure_ascii=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def _send(out, ident, *, value=None, error=None):
    row = {'jsonrpc': '2.0', 'id': ident}
    row.update({'error': {'code': error[0], 'message': error[1]}} if error is not None else {'result': value})
    out.write(_json(row) + b'\n')
    out.flush()


def serve(source, out, handlers):
    """`handlers` maps a tool name to (its description, function of the arguments)."""
    from .local_workflow import compact_workflow_view
    ready = initialized = False
    while True:
        frame = source.readline(_FRAME + 1)
        if not frame:
            return
        if len(frame) > _FRAME or not frame.endswith(b'\n'):
            _send(out, None, error=(-32700, 'Invalid frame'))
            while frame and not frame.endswith(b'\n'):
                frame = source.readline(65_536)
            continue
        try:
            obj = json.loads(frame.decode('utf-8'), object_pairs_hook=_unique)
        except (ValueError, RecursionError):
            _send(out, None, error=(-32700, 'Invalid JSON'))
            continue
        if (not isinstance(obj, dict) or obj.get('jsonrpc') != '2.0' or not isinstance(obj.get('method'), str)
                or set(obj) - {'jsonrpc', 'id', 'method', 'params'}):
            _send(out, None, error=(-32600, 'Invalid request'))
            continue
        method, params = obj['method'], obj.get('params', {})
        if 'id' not in obj:
            ready = ready or (method == 'notifications/initialized' and initialized)
            continue
        ident = obj['id']
        if not ((isinstance(ident, str) and 1 <= len(ident) <= 96) or (type(ident) is int and abs(ident) <= 2**53 - 1)):
            _send(out, None, error=(-32600, 'Invalid request ID'))
        elif method == 'initialize' and not initialized:
            version = params.get('protocolVersion') if isinstance(params, dict) else None
            if not isinstance(version, str):
                _send(out, ident, error=(-32602, 'Invalid initialization'))
                continue
            initialized = True
            _send(out, ident, value={'protocolVersion': version if version in _VERSIONS else '2025-06-18', 'capabilities': {'tools': {}},
                                     'serverInfo': {'name': NAME, 'version': VERSION}})
        elif method == 'ping':
            _send(out, ident, value={})
        elif not ready:
            _send(out, ident, error=(-32600, 'MCP initialization required'))
        elif method == 'tools/list':
            _send(out, ident, value={'tools': [spec for spec, _ in handlers.values()]})
        elif method == 'tools/call':
            name = params.get('name') if isinstance(params, dict) else None
            if name not in handlers or set(params) - {'name', 'arguments', '_meta'}:
                _send(out, ident, error=(-32602, f'Unknown tool; available: {", ".join(handlers)}'))
                continue
            try:
                result = handlers[name][1](params.get('arguments'))
                text = _json(result).decode('ascii')
                if name == 'run_workflow' and len(text) > _TEXT:
                    text = _json(compact_workflow_view(result)).decode('ascii')
                if len(text) > (_HR_TEXT if name == 'company_hr' else _TEXT):
                    raise ValueError('oversized tool result')
            except InvalidTask as error:
                _send(out, ident, error=(-32602, str(error)))
            except (OSError, ValueError, RecursionError, TypeError):
                _send(out, ident, value={'content': [{'type': 'text', 'text': 'Factory work blocked: unsafe or busy state.'}], 'isError': True})
            else:
                _send(out, ident, value={'content': [{'type': 'text', 'text': text}]})
        else:
            _send(out, ident, error=(-32601, 'Method not supported'))


_QUALITY_TOOL = {
    'name': 'factory_quality', 'description': 'Read the recorded Quality summary for this project only. This never approves anything.',
    'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False},
    'annotations': {'readOnlyHint': True, 'openWorldHint': False},
}


def _quality(workspace, args):
    from . import quality_report
    if args != {}:
        raise InvalidTask('Quality is bound to this project and accepts no selectors.')
    rows = quality_report.collect(workspace)['ventures']
    return {'status': 'recorded' if any(row['status'] for row in rows) else 'not-measured',
            'ventures': [{key: row.get(key) for key in ('slug', 'stage', 'status', 'level1', 'receipt')}
                         for row in rows[-20:]]}


def _restricted(tool, runner, actions):
    from copy import deepcopy
    public = deepcopy(tool)
    public['description'] = 'Read local project information. External or mutating actions are not enabled in the Codex Director.'
    public['inputSchema']['properties']['action']['enum'] = list(actions)

    def run(args):
        if not isinstance(args, dict) or set(args) != {'action'} or args['action'] not in actions:
            raise InvalidTask('This Director may only consult local HR and skill information.')
        return runner(args)

    return public, run


def handlers(project, *, codex=False):
    from .local_workflow import WORKFLOW_TOOL, run_workflow
    workspace = project.workspace()
    tools = {'run_workflow': (WORKFLOW_TOOL, lambda args: run_workflow(workspace, args)),
             'company_skills': (_SKILLS_TOOL, lambda args: company_skills(project, args)),
             'company_hr': (_HR_TOOL, lambda args: company_hr(project, args))}
    from . import code_graph
    if code_graph.has_snapshot(project):
        tools['factory_code_graph'] = ({'name': 'factory_code_graph',
            'description': 'Who uses one function, class or file of the indexed code and what it uses, with file and line. Ask it before reading several files to find dependencies.',
            'inputSchema': {'type': 'object', 'properties': {'term': {'type': 'string'},
                            'budget': {'type': 'integer', 'minimum': 128, 'maximum': 2000}},
                            'required': ['term'], 'additionalProperties': False},
            'annotations': {'readOnlyHint': True, 'openWorldHint': False}}, lambda args: code_graph.lookup(project, args))
    if not codex:
        return tools
    from copy import deepcopy
    from . import floor
    workflow, run = tools['run_workflow']
    workflow = deepcopy(workflow)
    workflow['description'] = 'Plan or run a bounded synthetic workflow with the fixed local worker. Builds remain with the founder.'
    workflow['inputSchema']['properties']['phase']['enum'] = ['plan']

    def plan_only(args):
        if isinstance(args, dict) and args.get('action') == 'venture' and args.get('phase') == 'build':
            raise InvalidTask('The founder runs an approved build outside the Director session.')
        return run(args)

    tools['run_workflow'] = (workflow, plan_only)
    tools['company_skills'] = _restricted(*tools['company_skills'], ('status',))
    tools['company_hr'] = _restricted(*tools['company_hr'], ('guide', 'team', 'tools'))
    tools['factory_quality'] = (_QUALITY_TOOL, lambda args: _quality(workspace, args))

    def observe(label, runner):
        def called(args):
            floor.director(workspace, 'working', label)
            return runner(args)
        return called

    labels = {'run_workflow': 'Coordinating workflow', 'company_skills': 'Checking skills',
              'company_hr': 'Consulting Human Resources', 'factory_quality': 'Checking quality',
              'factory_code_graph': 'Reading code graph'}
    return {name: (spec, observe(labels[name], fn)) for name, (spec, fn) in tools.items()}


def main(argv=None):
    from . import projects
    argv = sys.argv[1:] if argv is None else argv
    codex = len(argv) == 4 and argv[2:] == ['--director', 'codex']
    if (len(argv) != 2 and not codex) or argv[0] != '--project':
        sys.exit('usage: mcp_server --project <id> [--director codex]')
    kept = _KEPT | set(settings.key_names())
    if codex:
        if os.environ.get('FACTORY_SESSION') != argv[1]:
            sys.exit('Codex MCP requires the exact project session binding')
        kept = {'LANG', 'HOME', 'AIFACTORY_HOME', 'AIFACTORY_CONFIG', 'FACTORY_SESSION'}
    for name in set(os.environ) - kept:
        del os.environ[name]
    for name in [n for n, v in os.environ.items() if not v]:
        del os.environ[name]
    project = projects.open_project(argv[1])
    if codex:
        from . import profiles
        profiles.require_codex_swift(profiles.describe(project.workspace()))
        os.environ['FACTORY_CODEX_DIRECTOR'] = project.id
    serve(sys.stdin.buffer, sys.stdout.buffer, handlers(project, codex=codex))
