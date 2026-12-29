"""The quality dashboard of the factory: one self-contained HTML5 page made only of what a project recorded.

`collect` reads the records of one project, `collect_all` those of every project of a home, `render` writes the page and
`write` stores it. Older projects lack many records: what is missing stays None and is shown as "not recorded", never as
a number. Nothing here calls a model or the network.
"""
import base64
from datetime import datetime
from html import escape
import json
from pathlib import Path
import re
import types

from . import words

PICTURE_BYTES = 400_000  # a larger picture is named but not embedded
PICTURES_BYTES = 6_000_000  # all the pictures of one page
_RECORD_BYTES = 8_000_000
_MIME = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp', '.svg': 'image/svg+xml'}
_SECRET = re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:sk|ghp|gho|xox[abp]|glpat)[-_][A-Za-z0-9_-]{16,}|\bAKIA[0-9A-Z]{16}\b|\bAIza[0-9A-Za-z_-]{30,}')
_HOMES = re.compile(r'(?:/(?:home|Users)/|[A-Z]:\\Users\\)[^\s/\\<"\']+')
_COLORS = ('#1f6feb', '#d1242f', '#1a7f37', '#9a6700', '#8250df', '#bf3989', '#0f766e', '#57606a', '#bc4c00')

# --- words -------------------------------------------------------------------------------------------------------
# key: (English, Spanish). Keys that are recorded values (verdicts, roles, dimensions...) are looked up as they are.

_WORDS = {
    'title': ('Quality dashboard', 'Panel de calidad'), 'product': ('Product', 'Producto'), 'all': ('All products', 'Todos los productos'),
    'sections': ('Sections shown', 'Secciones visibles'), 'none': ('not recorded', 'sin registrar'), 'summary': ('Summary', 'Resumen'),
    'before-after': ('Before and after', 'Antes y después'), 'products': ('Compliance per product', 'Cumplimiento por producto'),
    'departments': ('Compliance per department', 'Cumplimiento por departamento'), 'employees': ('Performance per employee', 'Rendimiento por empleado'),
    'skills': ('Effectiveness of skills', 'Efectividad de las skills'), 'evolution': ('Quality per iteration', 'Evolución de la calidad por iteración'),
    'defects': ('Defects and corrections', 'Defectos y correcciones'), 'consumption': ('Model consumption', 'Consumo de modelos'),
    'time': ('Execution time', 'Tiempo de ejecución'), 'evidence': ('Visual evidence', 'Evidencias visuales'),
    'evaluation': ('Independent evaluation', 'Evaluación independiente'), 'limitations': ('Pending limitations', 'Limitaciones pendientes'),
    'status': ('Result', 'Resultado'), 'obligatory': ('Obligatory requirements', 'Requisitos obligatorios'), 'nothing': ('Nothing has been built yet.', 'Todavía no se ha construido nada.'),
    'met': ('Met', 'Cumplidos'), 'not_met': ('Not met', 'Incumplidos'), 'pending': ('Pending', 'Pendientes'), 'of': ('of', 'de'), 'in_total': ('In total', 'En total'),
    'first': ('First inspection', 'Primera inspección'), 'final': ('Final', 'Final'), 'correction': ('Correction', 'Corrección'),
    'measure_of': ('Measure', 'Medida'), 'from': ('Earlier external measurement', 'Medición externa anterior'), 'unmet': ('Unmet then', 'Incumplido entonces'),
    'requirement': ('Requirement', 'Requisito'), 'verdict': ('Verdict', 'Veredicto'), 'origin': ('Comes from', 'Procede de'), 'check': ('Checked by', 'Se comprueba con'),
    'proof': ('Proof', 'Prueba'), 'show': ('show', 'ver'), 'said': ('Founder words', 'Palabras de quien lo pidió'), 'fix': ('Suggested fix', 'Arreglo propuesto'),
    'dimension': ('Dimension', 'Dimensión'), 'score': ('Score (0 to 5)', 'Puntuación (0 a 5)'), 'floor': ('Floor', 'Mínimo'), 'target': ('Target', 'Objetivo'),
    'standing': ('Standing', 'Situación'), 'below_floor': ('below the floor', 'por debajo del mínimo'), 'below_target': ('meets the floor, below the target', 'supera el mínimo, no llega al objetivo'),
    'at_target': ('meets the target', 'cumple el objetivo'), 'not_applicable': ('not applicable', 'no aplica'), 'criteria': ('Acceptance criteria passed', 'Criterios de aceptación superados'),
    'department': ('Department', 'Departamento'), 'deliverables': ('Deliverables', 'Entregables'), 'employee': ('Employee', 'Empleado'),
    'authored': ('Deliverables authored', 'Entregables creados'), 'first_time': ('Passed first time', 'Superados a la primera'), 'corrections': ('Corrections needed', 'Correcciones necesarias'),
    'found': ('Defects attributed', 'Defectos atribuidos'), 'tokens': ('Tokens (in / out)', 'Tokens (entrada / salida)'), 'seconds': ('Model time', 'Tiempo de modelo'),
    'skill': ('Skill', 'Skill'), 'holder': ('Who had it', 'Quién la tenía'), 'reached': ('Its text reached the task', 'Su texto llegó a la tarea'),
    'applied': ('Found applied by the evaluator', 'El evaluador la vio aplicada'), 'yes': ('yes', 'sí'), 'no': ('no', 'no'), 'times': ('times', 'veces'),
    'comparisons': ('With and without the skill', 'Con y sin la skill'), 'with': ('With', 'Con'), 'without': ('Without', 'Sin'), 'conclusion': ('Conclusion', 'Conclusión'),
    'samples': ('Samples', 'Muestras'), 'steps': ('Steps passed', 'Pasos superados'), 'better': ('better', 'mejor'), 'same': ('same', 'igual'), 'worse': ('worse', 'peor'),
    'inconclusive': ('inconclusive', 'no concluyente'), 'chart': ('Scores per inspection; the dashed line is the share of obligatory requirements met', 'Puntuaciones por inspección; la línea discontinua es la parte de requisitos obligatorios cumplidos'),
    'inspection': ('Inspection', 'Inspección'), 'strategy': ('Strategy', 'Estrategia'), 'kept': ('Version', 'Versión'), 'was_kept': ('kept', 'conservada'), 'not_kept': ('not kept', 'descartada'),
    'what': ('What failed', 'Qué falló'), 'cause': ('Cause', 'Causa'), 'who': ('Who corrected', 'Quién lo corrigió'), 'action': ('Action', 'Acción'),
    'first_seen': ('First seen', 'Visto por primera vez'), 'now': ('Now', 'Ahora'), 'fixed': ('fixed and stayed fixed', 'corregido y sigue corregido'),
    'open': ('still open', 'sigue abierto'), 'reverted': ('came with a version that was not kept', 'llegó con una versión descartada'),
    'reverted_version': ('Reverted version', 'Versión revertida'), 'causes': ('Causes and corrections', 'Causas y correcciones'),
    'by_stage': ('By product and stage', 'Por producto y etapa'), 'by_model': ('By model', 'Por modelo'), 'by_purpose': ('Consultations of Human Resources and evaluators', 'Consultas de Recursos Humanos y evaluadores'),
    'stage': ('Stage', 'Etapa'), 'draft': ('Draft', 'Borrador'), 'build': ('Build', 'Construcción'), 'model': ('Model', 'Modelo'), 'purpose': ('Purpose', 'Motivo'), 'total': ('Total recorded', 'Total registrado'),
    'director': ('The session of the Director is not included in these figures.', 'La sesión del Director no está incluida en estas cifras.'),
    'elapsed': ('From creation to last change (waiting included)', 'De la creación al último cambio (con esperas)'), 'inspections': ('Inspections and corrections', 'Inspecciones y correcciones'),
    'too_large': ('not embedded: the picture is too large', 'no incrustada: la imagen es demasiado grande'), 'outside': ('not read: the path is outside the project', 'no leída: la ruta está fuera del proyecto'),
    'missing_file': ('the recorded picture is not there', 'la imagen registrada no está'), 'reviewer': ('Reviewer role', 'Rol revisor'), 'scores': ('Scores and reasons', 'Puntuaciones y motivos'),
    'checks': ('Criteria and proofs', 'Criterios y pruebas'), 'independent': ('independent evaluator', 'evaluador independiente'),
    'kind': ('Kind', 'Tipo'), 'detail': ('Detail', 'Detalle'), 'unmet_req': ('unmet requirement', 'requisito incumplido'), 'pending_check': ('verification pending', 'verificación pendiente'),
    'tool': ('missing tool', 'herramienta que falta'), 'low': ('dimension below target', 'dimensión por debajo del objetivo'), 'open_item': ('left open', 'quedó abierto'),
    'unrecorded': ('not recorded', 'sin registrar'), 'self_review': ('the evaluator is also an author', 'el evaluador también es autor'), 'baseline_lost': ('external measurement without a matching product', 'medición externa sin producto correspondiente'),
    'none_found': ('Nothing pending was recorded.', 'No hay nada pendiente registrado.'), 'ids': ('Internal identifiers', 'Identificadores internos'),
    'sample-passed': ('accepted as a sample', 'aceptado como muestra'), 'below-target': ('below the target', 'por debajo del objetivo'), 'revise': ('needs changes', 'necesita cambios'),
    'evidence-missing': ('evidence missing', 'faltan pruebas'), 'pass': ('passed', 'superado'), 'fail': ('failed', 'fallado'), 'no-evidence': ('no evidence', 'sin pruebas'),
    'met-v': ('met', 'cumplido'), 'not-met': ('not met', 'incumplido'), 'pending-v': ('pending', 'pendiente'),
    'founder': ('the founder', 'quien lo pidió'), 'practice': ('professional practice', 'práctica profesional'), 'criteria-o': ('acceptance criteria', 'criterios de aceptación'),
    'step': ('a step in the tool', 'un paso en la herramienta'), 'test': ('a test', 'una prueba'), 'measure': ('a measurement', 'una medición'), 'picture': ('a picture', 'una imagen'), 'read': ('reading it', 'lectura'),
    'function': ('Function', 'Funcionalidad'), 'visual': ('Visual quality', 'Calidad visual'), 'experience': ('User experience', 'Experiencia de usuario'),
    'originality': ('Originality', 'Originalidad'), 'performance': ('Performance', 'Rendimiento'), 'maintainability': ('Maintainability', 'Mantenibilidad'),
    'technology': ('Technology fit', 'Adecuación tecnológica'), 'coherence': ('Coherence', 'Coherencia'), 'deliverables-d': ('Quality of deliverables', 'Calidad de los entregables'),
    'functional-qa': ('Functional tester', 'Pruebas funcionales'), 'visual-r': ('Visual reviewer', 'Revisión visual'), 'ux': ('Experience reviewer', 'Revisión de experiencia'),
    'technical': ('Technical reviewer', 'Revisión técnica'), 'acceptance': ('Product acceptance', 'Aceptación de producto'), 'domain': ('Domain expert', 'Experto del sector'),
    'regression': ('Regression tester', 'Pruebas de regresión'), 'head': ('Head of Quality', 'Dirección de Calidad'),
}
# recorded values that are spelled like another key
_VALUES = {'met': 'met-v', 'pending': 'pending-v', 'criteria': 'criteria-o', 'deliverables': 'deliverables-d'}


def _word(lang, key):
    pair = _WORDS.get(key)
    return pair[lang == 'es'] if pair else str(key)


# --- reading records ---------------------------------------------------------------------------------------------

def _d(value):
    return value if isinstance(value, dict) else {}


def _l(value):
    return value if isinstance(value, list) else []


def _rows(value):
    return [row for row in _l(value) if isinstance(row, dict)]


def _number(value):
    return value if type(value) in (int, float) else None


def _sum(values):
    """The sum of what was recorded; None when nothing was."""
    known = [v for v in values if _number(v) is not None]
    return round(sum(known), 3) if known else None


def _inside(root, name):
    """The file of a recorded path, only when it stays inside the project."""
    try:
        path = (root / str(name)).resolve()
    except (OSError, ValueError, RuntimeError):
        return None
    return path if path.is_relative_to(root) else None


def _read(root, name):
    path = _inside(root, name)
    try:
        if path is None or not path.is_file() or path.stat().st_size > _RECORD_BYTES:
            return None
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError):
        return None


def _spent(row, seconds='latency_seconds'):
    row = _d(row)
    return {'input': _number(row.get('prompt_tokens')), 'output': _number(row.get('completion_tokens')), 'seconds': _number(row.get(seconds))}


def _total(rows):
    return {key: _sum(row[key] for row in rows) for key in ('input', 'output', 'seconds')}


def _level(value):
    value = _d(value)
    if _number(value.get('met')) is None or _number(value.get('total')) is None:
        return None
    return {key: _number(value.get(key)) for key in ('met', 'not_met', 'pending', 'total')}


def _scores(value):
    """dimension -> number, from either shape: {name: number} or {name: {"score": number}}."""
    out = {name: _number(row.get('score') if isinstance(row, dict) else row) for name, row in _d(value).items()}
    return {name: score for name, score in out.items() if score is not None}


def _elapsed(start, end):
    try:
        return int((datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds())
    except (TypeError, ValueError):
        return None


def _defects(rounds, best):
    """One row per thing that failed in some inspection, and whether it is still there in the version that was kept."""
    if not rounds:
        return []
    kept = [n for n, row in enumerate(rounds) if row.get('kept') is not False]
    final = next((n for n, row in enumerate(rounds) if best and row.get('stage') == best), kept[-1] if kept else len(rounds) - 1)
    seen = {}
    for n, row in enumerate(rounds):
        for what in _l(row.get('failed')):
            seen.setdefault(str(what), n)
    present = {str(what) for what in _l(rounds[final].get('failed'))}
    return [{'what': what, 'first': n, 'state': 'open' if what in present else 'reverted' if n > final else 'fixed'} for what, n in seen.items()]


def _venture(root, slug, company):
    base = f'ventures/{slug}'
    state, org = _d(_read(root, f'{base}/venture.json')), _d(_read(root, f'{base}/organization.json'))
    results = _d(_read(root, f'{base}/build/results.json'))
    quality, improvement = _d(results.get('quality')), _d(results.get('improvement'))
    rounds = _rows(results.get('rounds'))
    declared = {row.get('id'): row for row in _rows(org.get('deliverables'))}
    deliverables = [{**declared.get(row.get('id'), {}), **row} for row in _rows(results.get('deliverables'))]
    staff = {**company['people'], **{row.get('id'): row for row in _rows(org.get('employees'))}}
    requirements, criteria = _rows(quality.get('requirements')), _rows(quality.get('criteria'))

    # the first inspection and the version that stayed
    before = _d(results.get('quality_before'))
    ends = {}
    for name, record, found in (('initial', _d(improvement.get('initial')), rounds[0] if rounds else before),
                                ('final', _d(improvement.get('final')), quality)):
        ends[name] = {'level1': _level(record.get('level1')) or _level(found.get('level1')), 'scores': _scores(record.get('scores')) or _scores(found.get('scores'))}

    plan = _d(_read(root, f'{base}/build/plan.json'))
    artifacts = _d(plan.get('artifacts'))
    given = {}  # deliverable id -> skills whose text was among its inputs
    for task in _rows(plan.get('tasks')):
        texts = ' '.join(str(_d(artifacts.get(a)).get('text')) + ' ' + str(_d(artifacts.get(a)).get('full')) for a in _l(task.get('input_artifacts')) if isinstance(a, str))
        given[str(task.get('task_id'))] = set(re.findall(r'Method reference from skill (\S+) ', texts))

    owner = {str(row.get('id')): str(row.get('employee')) for row in [*_rows(org.get('tasks')), *_rows(org.get('deliverables')), *deliverables]}
    tasks, models = [], []
    stages = [('draft', _read(root, f'{base}/usage.json')), *_d(_read(root, f'{base}/build/usage.json')).items()]
    for stage, record in stages:
        for row in _rows(_d(record).get('per_task')):
            tasks.append({'stage': stage, 'task': str(row.get('task_id')), 'employee': owner.get(str(row.get('task_id'))), **_spent(row)})
            models += [{'model': name, **_spent(used)} for name, used in _d(row.get('models')).items()]

    pictures = list(dict.fromkeys(str(p) for p in [*_l(quality.get('pictures')),
                                                   *(p for tool in _d(results.get('opened')).values() for p in _l(_d(tool).get('pictures')))]))
    failing_tools = [{'tool': name, 'limitation': _d(tool).get('reason') or _d(tool).get('status')} for name, tool in _d(results.get('opened')).items()
                     if _d(tool).get('status') not in (None, 'completed')]
    return {
        'slug': slug, 'title': str(org.get('product') or state.get('idea') or slug)[:120], 'language': org.get('language'), 'idea': str(state.get('idea') or ''),
        'stage': state.get('stage'), 'built': bool(results), 'status': quality.get('status'), 'floor': _number(quality.get('floor')),
        'target': _number(quality.get('target')), 'level1': _level(quality.get('level1')), 'requirements': requirements, 'criteria': criteria,
        'dimensions': {name: _d(row) for name, row in _d(quality.get('scores')).items()}, 'not_applicable': _d(quality.get('not_applicable')),
        **ends, 'rounds': rounds, 'improvement': improvement, 'defects': _defects(rounds, improvement.get('best')),
        'reviews': _rows(quality.get('reviews')), 'reviewer': quality.get('reviewer'), 'receipt': quality.get('receipt'), 'model': quality.get('model'),
        'authors': _l(quality.get('authors')), 'deliverables': deliverables, 'staff': staff,
        'departments': {**company['departments'], **{row.get('id'): row for row in _rows(org.get('departments'))}},
        'employed': [str(row.get('id')) for row in _rows(org.get('employees'))], 'applied': _rows(quality['applied']) if 'applied' in quality else None,
        'given': given, 'tasks': tasks, 'models': models, 'pictures': pictures, 'tool_gaps': _rows(org.get('tool_gaps')) + failing_tools,
        'elapsed': _elapsed(state.get('created_at'), state.get('updated_at')),
    }


def _people(ventures, consults):
    """One row per employee across the products."""
    out = {}

    def row(eid, staff):
        person = out.setdefault(eid, {'id': eid, 'name': None, 'authored': 0, 'first_time': None, 'corrections': None, 'defects': None, 'spent': []})
        person['name'] = person['name'] or _d(staff.get(eid)).get('title')
        return person
    for v in ventures:
        causes = [c for r in v['rounds'] for c in _rows(r.get('causes'))]
        for eid in v['employed']:
            row(eid, v['staff'])
        for item in v['deliverables']:
            eid = str(item.get('employee'))
            person = row(eid, v['staff'])
            person['authored'] += 1
            if not v['rounds']:
                continue
            names = {str(item.get('id')), str(item.get('path'))}
            corrected = sum(str(item.get('id')) in _l(r.get('corrected')) for r in v['rounds'])
            failed = {str(f) for r in v['rounds'] for f in _l(r.get('failed')) if str(f).split(':')[0] in names}
            early = any(str(f).split(':')[0] in names for f in _l(v['rounds'][0].get('failed')))
            person['corrections'] = (person['corrections'] or 0) + corrected
            person['first_time'] = (person['first_time'] or 0) + (not corrected and not early and not item.get('problems'))
            if not any('causes' in r for r in v['rounds']):
                person['defects'] = (person['defects'] or 0) + len(failed)
        if any('causes' in r for r in v['rounds']):
            for eid in v['employed']:
                person = row(eid, v['staff'])
                person['defects'] = (person['defects'] or 0) + sum(c.get('employee') == eid for c in causes)
        for task in v['tasks']:
            if task['employee']:
                row(task['employee'], v['staff'])['spent'].append(task)
    staff = {eid: person for v in ventures for eid, person in v['staff'].items()}
    for receipt in consults:
        if receipt['employee']:
            row(receipt['employee'], staff)['spent'].append(receipt)
    return [{**person, **_total(person.pop('spent'))} for person in list(out.values())]


def _departments(ventures):
    out = {}
    for v in ventures:
        authors = {str(item.get(key)): str(item.get('employee')) for item in v['deliverables'] for key in ('id', 'path')}

        def row(eid):
            did = _d(v['staff'].get(eid)).get('department')
            name = str(_d(v['departments'].get(did)).get('name') or (str(did).title() if did else '-'))
            return out.setdefault(name, {'name': name, 'deliverables': 0, 'met': 0, 'total': 0, 'criteria_passed': 0, 'criteria_total': 0})
        for item in v['deliverables']:
            row(str(item.get('employee')))['deliverables'] += 1
        for item in v['requirements']:
            if str(item.get('file')) in authors:
                found = row(authors[str(item.get('file'))])
                found['total'] += 1
                found['met'] += item.get('verdict') == 'met'
        for item in v['criteria']:
            if str(item.get('file')) in authors:
                found = row(authors[str(item.get('file'))])
                found['criteria_total'] += 1
                found['criteria_passed'] += item.get('verdict') == 'pass'
    return list(out.values())


def _skills(ventures):
    out = []
    for v in ventures:
        for eid in v['employed']:
            for sid in _l(_d(v['staff'].get(eid)).get('skills')):
                own = [str(item.get('id')) for item in v['deliverables'] if item.get('employee') == eid]
                known = [v['given'][i] for i in own if i in v['given']]
                out.append({'product': v['title'], 'skill': str(sid), 'employee': eid, 'name': _d(v['staff'].get(eid)).get('title'),
                            'reached': any(sid in got for got in known) if known else None,
                            'applied': None if v['applied'] is None else sum(row.get('skill') == sid and any(
                                row.get('file') == item.get('path') and item.get('employee') == eid for item in v['deliverables']) for row in v['applied'])})
    return out


def collect(ws):
    """The recorded quality figures of one project."""
    root = Path(ws.root).resolve()
    registry = _d(_read(root, 'skills/company.json'))
    company = {'people': {row.get('id'): row for row in _rows(registry.get('employees'))}, 'departments': _d(registry.get('departments'))}
    folder = _inside(root, 'ventures')
    slugs = sorted(p.name for p in folder.iterdir() if (p / 'venture.json').is_file() and not p.is_symlink()) if folder and folder.is_dir() else []
    ventures = [_venture(root, slug, company) for slug in slugs]
    consults = [{'id': row.get('id'), 'employee': row.get('employee'), 'purpose': row.get('purpose'), 'model': row.get('model'),
                 **_spent(row.get('metrics'))} for row in _rows(_read(root, 'hr/consult/consultations.json'))]
    hr = _inside(root, 'hr/comparisons')
    comparisons = [row for row in (_d(_read(root, f'hr/comparisons/{p.name}')) for p in sorted(hr.glob('*.json'))) if row] if hr and hr.is_dir() else []
    meta = _d(_read(root, 'project.json'))
    last = ventures[-1] if ventures else {}
    spent = [*(task for v in ventures for task in v['tasks']), *consults]
    return {'id': meta.get('id'), 'name': str(meta.get('label') or meta.get('id') or root.name), 'root': str(root),
            'language': words.code(last.get('language'), last.get('idea') or str(meta.get('idea') or '')),
            'ventures': ventures, 'consults': consults, 'comparisons': comparisons, 'company': company,
            'employees': _people(ventures, consults), 'departments': _departments(ventures), 'skills': _skills(ventures), 'totals': _total(spent)}


def collect_all(home):
    """Every project of a home (the folder that holds `projects/`)."""
    folder = Path(home) / 'projects'
    found = [collect(types.SimpleNamespace(root=p)) for p in (sorted(folder.iterdir()) if folder.is_dir() else ())
             if (p / 'project.json').is_file() and not p.is_symlink()]
    spanish = sum(p['language'] == 'es' for p in found)
    return {'projects': found, 'language': 'es' if spanish * 2 > len(found) else 'en'}


# --- the page ----------------------------------------------------------------------------------------------------

def _e(value):
    return escape(_HOMES.sub('~', _SECRET.sub('[hidden]', str(value))), quote=True)


class _Page:
    """The words and cells of one page in one language."""
    def __init__(self, lang):
        self.lang = lang
        self.pictures = 0  # bytes already embedded

    def t(self, key):
        return _e(_word(self.lang, key))

    def value(self, value):
        """A recorded value in plain words, when it is one the factory writes."""
        if value is None or value == '':
            return self.none()
        key = _VALUES.get(value, value)
        return self.t(key) if key in _WORDS else self.theirs(value)

    def none(self):
        return f'<span class="none">{self.t("none")}</span>'

    def theirs(self, text):
        """Words of somebody, shown as written."""
        return f'<span translate="no">{_e(text)}</span>' if text not in (None, '') else self.none()

    def num(self, value, unit=''):
        if _number(value) is None:
            return self.none()
        shown = f'{round(value):,}' if unit or value == int(value) else f'{value:,.1f}'
        return shown + unit

    def of(self, part, total):
        return f'{self.num(part)} {self.t("of")} {self.num(total)}' if _number(part) is not None and _number(total) is not None else self.none()

    def tokens(self, row):
        return f'{self.num(row.get("input"))} / {self.num(row.get("output"))}' if row.get('input') is not None or row.get('output') is not None else self.none()

    def table(self, head, rows, empty='none'):
        """`rows`: (product key or None, [cells as HTML])."""
        if not rows:
            return f'<p class="none">{self.t(empty)}</p>'
        body = ''.join('<tr{}>{}</tr>'.format(f' data-product="{key}"' if key else '', ''.join(f'<td>{c}</td>' for c in cells)) for key, cells in rows)
        headings = ''.join(f'<th scope="col"><button type="button">{self.t(h)}</button></th>' for h in head)
        return f'<div class="wrap scroll" tabindex="0"><table class="sortable"><thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table></div>'

    def more(self, label, inner):
        return f'<details><summary>{label}</summary>{inner}</details>'

    def block(self, key, title, inner):
        return f'<article data-product="{key}"><h3 translate="no">{_e(title)}</h3>{inner}</article>'

    def name(self, v, eid):
        """An employee by name; the id only when nobody wrote a name."""
        title = _d(v['staff'].get(eid)).get('title')
        return self.theirs(title or str(eid).replace('-', ' ').title()) if eid else self.none()

    def work(self, stage):
        """The stage of a usage record: draft, build, repair, repair-2..."""
        found = re.fullmatch(r'(draft|build|repair)(?:-(\d+))?', str(stage))
        if not found:
            return self.theirs(stage)
        return f'{self.t("correction")} {found[2] or 1}' if found[1] == 'repair' else self.t(found[1])

    def stage(self, n):
        return self.t('first') if n == 0 else f'{self.t("correction")} {n}'


def _standing(page, score, v):
    if score is None or v['floor'] is None or v['target'] is None:
        return page.none()
    key = 'below_floor' if score < v['floor'] else 'below_target' if score < v['target'] else 'at_target'
    return f'<strong class="{key}">{page.t(key)}</strong>'


def _before_after(page, items, baseline):
    out = []
    match = _d(_d(baseline).get('match'))
    for key, pid, v in items:
        if not v['built']:
            out.append(page.block(key, v['label'], f'<p>{page.t("nothing")}</p>'))
            continue
        ours = [outer for outer, target in match.items() if target == f'{pid}/{v["slug"]}']
        old = [_d(_d(baseline.get('products')).get(k)) for k in ours] if baseline else []
        first, last = v['initial'], v['final']
        head = ['measure_of', 'first', 'final'] + (['from'] if old else [])
        level = lambda side: page.of(side['level1']['met'], side['level1']['total']) if side['level1'] else page.none()
        rows = [(None, [page.t('obligatory'), level(first), level(last)] + ([' '.join(page.of(_d(o.get('obligatory')).get('met'), _d(o.get('obligatory')).get('total')) for o in old)] if old else []))]
        names = dict.fromkeys([*first['scores'], *last['scores'], *(n for o in old for n in _d(o.get('scores')))])
        rows += [(None, [page.value(n), page.num(first['scores'].get(n)), page.num(last['scores'].get(n))]
                  + ([' '.join(page.num(_scores(o.get('scores')).get(n)) for o in old)] if old else [])) for n in names]
        inner = page.table(head, rows)
        for o in old:
            unmet = ''.join(f'<li>{page.theirs(t)}</li>' for t in _l(o.get('unmet')))
            inner += f'<p>{page.t("from")}: {page.theirs(baseline.get("label"))} · {page.theirs(o.get("title"))}</p>'
            inner += page.more(page.t('unmet'), f'<ul>{unmet}</ul>') if unmet else ''
        out.append(page.block(key, v['label'], inner))
    return ''.join(out)


def _products(page, items):
    out = []
    for key, _, v in items:
        if not v['built']:
            out.append(page.block(key, v['label'], f'<p>{page.t("nothing")}</p>'))
            continue
        level = v['level1']
        counts = ' '.join(f'<span class="card">{page.t(k)} {page.num(level[k])}</span>' for k in ('met', 'not_met', 'pending')) + f' <span class="card">{page.t("in_total")} {page.num(level["total"])}</span>' if level else page.none()
        inner = f'<p>{page.t("status")}: {page.value(v["status"])}</p><h4>{page.t("obligatory")}</h4><p class="cards">{counts}</p>'
        inner += page.table(('requirement', 'verdict', 'origin', 'check', 'proof'), [(None, [
            page.theirs(r.get('text')), page.value(r.get('verdict')), page.value(r.get('origin')), page.value(r.get('check')),
            page.more(page.t('show'), f'<p>{page.theirs(r.get("proof"))}</p><p>{page.t("said")}: {page.theirs(r.get("source"))}</p>'
                                      f'<p>{page.t("fix")}: {page.theirs(r.get("fix"))}</p><p>{page.theirs(_d(r.get("evidence")).get("ref"))}</p>')]) for r in v['requirements']])
        if v['criteria']:
            passed = sum(c.get('verdict') == 'pass' for c in v['criteria'])
            inner += f'<p>{page.t("criteria")}: {page.of(passed, len(v["criteria"]))}</p>'
        names = dict.fromkeys([*v['dimensions'], *v['not_applicable']])
        rows = []
        for name in names:
            score = _number(v['dimensions'].get(name, {}).get('score'))
            standing = f'{page.t("not_applicable")}: {page.theirs(v["not_applicable"][name])}' if name in v['not_applicable'] and score is None else _standing(page, score, v)
            rows.append((None, [page.value(name), page.num(score), page.num(v['floor']), page.num(v['target']), standing]))
        inner += page.table(('dimension', 'score', 'floor', 'target', 'standing'), rows)
        inner += page.more(page.t('ids'), f'<p><code>{_e(v["slug"])}</code> {_e(v["stage"] or "")}</p>')
        out.append(page.block(key, v['label'], inner))
    return ''.join(out)


def _whose(projects, p):
    """With several projects, rows about a person or a department say which project they belong to."""
    return f' · <span translate="no">{_e(p["name"])}</span>' if len(projects) > 1 else ''


def _departments_table(page, projects):
    return page.table(('department', 'deliverables', 'obligatory', 'criteria'), [(keys, [
        page.theirs(d['name']) + _whose(projects, p), page.num(d['deliverables']), page.of(d['met'], d['total']) if d['total'] else page.none(),
        page.of(d['criteria_passed'], d['criteria_total']) if d['criteria_total'] else page.none()]) for keys, p in projects for d in p['departments']])


def _employees_table(page, projects):
    return page.table(('employee', 'authored', 'first_time', 'corrections', 'found', 'tokens', 'seconds'), [(keys, [
        page.theirs(e['name'] or e['id'].replace('-', ' ').title()) + _whose(projects, p), page.num(e['authored']), page.num(e['first_time']), page.num(e['corrections']),
        page.num(e['defects']), page.tokens(e), page.num(e['seconds'], ' s')]) for keys, p in projects for e in p['employees']])


def _skills_section(page, projects):
    flag = lambda value: page.none() if value is None else page.t('yes' if value else 'no')
    out = page.table(('skill', 'holder', 'product', 'reached', 'applied'), [(keys, [
        page.theirs(s['skill']), page.theirs(s['name'] or s['employee']), page.theirs(s['product']), flag(s['reached']),
        page.none() if s['applied'] is None else f'{flag(s["applied"])} ({page.num(s["applied"])} {page.t("times")})']) for keys, p in projects for s in p['skills']])
    rows = []
    for keys, p in projects:
        for c in p['comparisons']:
            sides = []
            for name in ('with', 'without'):
                side = _d(_d(c.get('variants')).get(name))
                parts = [page.value(side.get('status'))]
                parts += [f'{page.t(label)}: {page.of(_d(side.get(k)).get("passed"), _d(side.get(k)).get("total"))}' for k, label in (('criteria', 'criteria'), ('steps', 'steps'))]
                parts += [f'{page.t("scores")}: ' + (', '.join(f'{page.value(n)} {page.num(s)}' for n, s in _scores(side.get('scores')).items()) or page.none())]
                parts += [f'{page.t("tokens")}: {page.num(side.get("tokens")) if not isinstance(side.get("tokens"), dict) else page.tokens(side["tokens"])}',
                          f'{page.t("seconds")}: {page.num(side.get("seconds"), " s")}']
                sides.append('<br>'.join(parts))
            skill = c.get('skill')
            who = _d(p['company']['people'].get(c.get('employee'))).get('title') or next((v['staff'][c.get('employee')].get('title') for v in p['ventures'] if c.get('employee') in v['staff']), c.get('employee'))
            rows.append((keys, [page.theirs(skill[0] if isinstance(skill, list) and skill else skill), page.theirs(who), *sides, page.value(_d(c.get('conclusion')).get('verdict') if isinstance(c.get('conclusion'), dict) else c.get('conclusion')),
                               page.num(_d(c.get('conclusion')).get('samples') if isinstance(c.get('conclusion'), dict) else c.get('samples'))]))
    return out + f'<h3>{page.t("comparisons")}</h3>' + page.table(('skill', 'holder', 'with', 'without', 'conclusion', 'samples'), rows)


def _chart(page, rounds):
    """Lines per dimension on 0-5 and, dashed, the share of obligatory requirements met. The table below has the same numbers."""
    step = 520 / max(len(rounds) - 1, 1)
    series = {}
    for n, row in enumerate(rounds):
        for name, score in _scores(row.get('scores')).items():
            series.setdefault(name, []).append((n, min(max(score, 0), 5) / 5))
        level = _level(row.get('level1'))
        if level and level['total']:
            series.setdefault('obligatory', []).append((n, min(max(level['met'] / level['total'], 0), 1)))
    lines, legend = '', ''
    for i, (name, points) in enumerate(series.items()):
        color, dash = _COLORS[i % len(_COLORS)], ' stroke-dasharray="7 5"' if name == 'obligatory' else ''
        at = [(30 + n * step, 180 - share * 160) for n, share in points]
        lines += f'<polyline fill="none" stroke="{color}" stroke-width="2.5"{dash} points="{" ".join(f"{x:.0f},{y:.0f}" for x, y in at)}"/>'
        lines += ''.join(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{6 - i % 3}" fill="{color}"/>' for x, y in at)
        legend += f'<span class="key"><i style="background:{color}"></i>{page.value(name)}</span>'
    if not series:
        return page.none()
    grid = ''.join(f'<line x1="30" x2="550" y1="{180 - n * 32}" y2="{180 - n * 32}" class="grid"/><text x="8" y="{184 - n * 32}">{n}</text>' for n in range(6))
    grid += ''.join(f'<text x="{30 + n * step:.0f}" y="198" text-anchor="middle">{n + 1}</text>' for n in range(len(rounds)))
    return f'<svg viewBox="0 0 570 205" role="img" aria-label="{page.t("chart")}">{grid}{lines}</svg><p>{legend}</p><p class="note">{page.t("chart")}.</p>'


def _evolution(page, items):
    out = []
    for key, _, v in items:
        rows = []
        for n, row in enumerate(v['rounds']):
            level = _level(row.get('level1'))
            rows.append((None, [page.stage(n), page.value(row.get('verdict')),
                                page.of(level['met'], level['total']) if level else page.none(),
                                ', '.join(f'{page.value(k)} {page.num(s)}' for k, s in _scores(row.get('scores')).items()) or page.none(),
                                page.theirs(row.get('strategy')), page.none() if 'kept' not in row else page.t('not_kept' if row['kept'] is False else 'was_kept')]))
        inner = _chart(page, v['rounds']) + page.table(('inspection', 'status', 'obligatory', 'scores', 'strategy', 'kept'), rows) if rows else page.none()
        out.append(page.block(key, v['label'], inner))
    return ''.join(out)


def _defects_section(page, items):
    out = []
    for key, _, v in items:
        inner = page.table(('what', 'first_seen', 'now'), [(None, [page.theirs(d['what']), page.stage(d['first']), page.t(d['state'])]) for d in v['defects']])
        causes = [(None, [page.stage(n), page.theirs(c.get('deficiency')), page.theirs(c.get('cause')), page.name(v, c.get('employee')), page.theirs(c.get('action')),
                          page.theirs(row.get('strategy'))]) for n, row in enumerate(v['rounds']) for c in _rows(row.get('causes'))]
        inner += f'<h4>{page.t("causes")}</h4>' + page.table(('inspection', 'what', 'cause', 'who', 'action', 'strategy'), causes)
        reverted = v['improvement'].get('reverted_from')
        if reverted:
            index = next((n for n, row in enumerate(v['rounds']) if row.get('stage') == reverted), None)
            inner += f'<p>{page.t("reverted_version")}: {page.theirs(reverted) if index is None else page.stage(index)} ({page.t("not_kept")})</p>'
        out.append(page.block(key, v['label'], inner))
    return ''.join(out)


def _grouped(rows, *keys):
    groups = {}
    for row in rows:
        groups.setdefault(tuple(str(row.get(k)) for k in keys), []).append(row)
    return [(name, _total(found)) for name, found in groups.items()]


def _consumption(page, projects, items):
    totals = _total([p['totals'] for _, p in projects])
    out = f'<p class="cards"><span class="card">{page.t("total")}: {page.tokens(totals)}</span></p><p class="note">{page.t("director")}</p>'
    out += f'<h3>{page.t("by_stage")}</h3>' + page.table(('product', 'stage', 'tokens', 'seconds'), [
        (key, [page.theirs(v['label']), page.work(stage), page.tokens(t), page.num(t['seconds'], ' s')]) for key, _, v in items for (stage,), t in _grouped(v['tasks'], 'stage')])
    out += f'<h3>{page.t("by_model")}</h3>' + page.table(('model', 'tokens', 'seconds'), [
        (keys, [page.theirs(model), page.tokens(t), page.num(t['seconds'], ' s')]) for keys, p in projects
        for (model,), t in _grouped([*(m for v in p['ventures'] for m in v['models']), *p['consults']], 'model')])
    return out + f'<h3>{page.t("by_purpose")}</h3>' + page.table(('purpose', 'tokens', 'seconds'), [
        (keys, [page.theirs(purpose), page.tokens(t), page.num(t['seconds'], ' s')]) for keys, p in projects for (purpose,), t in _grouped(p['consults'], 'purpose')])


def _time(page, items):
    return page.table(('product', 'seconds', 'inspections', 'elapsed'), [(key, [
        page.theirs(v['label']), page.num(_total(v['tasks'])['seconds'], ' s'),
        page.num(_number(v['improvement'].get('seconds')) if 'seconds' in v['improvement'] else _sum(r.get('seconds') for r in v['rounds']), ' s'),
        page.num(v['elapsed'], ' s')]) for key, _, v in items])


def _evidence(page, items):
    out = []
    for key, _, v in items:
        figures, notes = '', []
        for name in v['pictures']:
            path, shown = _inside(Path(v['root']), name), Path(name).name
            if path is None:
                notes.append((shown, 'outside'))
                continue
            try:
                size = path.stat().st_size if path.is_file() and path.suffix.lower() in _MIME else None
                if size is None:
                    notes.append((shown, 'missing_file'))
                elif size > PICTURE_BYTES or page.pictures + size > PICTURES_BYTES:
                    notes.append((shown, 'too_large'))
                else:
                    data = base64.b64encode(path.read_bytes()).decode()
                    page.pictures += size
                    figures += f'<figure><img alt="{_e(path.stem)}" src="data:{_MIME[path.suffix.lower()]};base64,{data}"><figcaption translate="no">{_e(shown)}</figcaption></figure>'
            except OSError:
                notes.append((shown, 'missing_file'))
        listed = ''.join(f'<li>{page.theirs(shown)}: {page.t(why)}</li>' for shown, why in notes)
        inner = (f'<div class="grid-pictures">{figures}</div>' if figures else '') + (f'<ul>{listed}</ul>' if listed else '') or page.none()
        out.append(page.block(key, v['label'], inner))
    return ''.join(out)


def _evaluation(page, items):
    out = []
    for key, _, v in items:
        receipts = {r['id']: r for r in v['consults'] if r['id']}
        reviews = v['reviews'] or ([{'employee': v['reviewer'], 'model': v['model'], 'receipt': v['receipt']}] if v['reviewer'] else [])
        rows = []
        for review in reviews:
            eid, receipt = review.get('employee'), receipts.get(review.get('receipt'), {})
            tokens = _d(review.get('tokens')) or receipt
            own = {n: s for n, s in v['dimensions'].items() if s.get('reviewer') == eid or not v['reviews']}
            scores = ''.join(f'<p><strong>{page.value(n)} {page.num(s.get("score"))}</strong>: {page.theirs(s.get("why"))}</p>'
                             + ''.join(f'<p class="note">{page.theirs(x)}</p>' for x in _l(s.get('evidence'))) for n, s in own.items())
            rows.append((None, [page.value({'visual': 'visual-r'}.get(review.get('role'), review.get('role') or 'independent')), page.name(v, eid), page.theirs(review.get('model')),
                                page.value(review.get('status')), page.num(_number(review.get('seconds')) if 'seconds' in review else receipt.get('seconds'), ' s'),
                                page.tokens(tokens), page.more(page.t('show'), scores) if scores else page.none()]))
        inner = page.table(('reviewer', 'employee', 'model', 'status', 'seconds', 'tokens', 'scores'), rows)
        if v['criteria']:
            inner += page.more(page.t('checks'), page.table(('requirement', 'verdict', 'proof', 'fix'), [
                (None, [page.theirs(c.get('text')), page.value(c.get('verdict')), page.theirs(c.get('proof')), page.theirs(c.get('fix'))]) for c in v['criteria']]))
        out.append(page.block(key, v['label'], inner))
    return ''.join(out)


def _limitations(page, projects, items, baseline):
    rows = []
    for key, _pid, v in items:
        def add(kind, detail):
            rows.append((key, [page.theirs(v['label']), page.t(kind), detail]))
        if not v['built']:
            add('unrecorded', page.t('nothing'))
            continue
        for r in v['requirements']:
            if r.get('verdict') != 'met':
                add('pending_check' if r.get('verdict') == 'pending' else 'unmet_req', page.theirs(r.get('text')))
        for c in v['criteria']:
            if c.get('verdict') != 'pass':
                add('pending_check' if c.get('verdict') == 'no-evidence' else 'unmet_req', page.theirs(c.get('text')))
        for name, row in v['dimensions'].items():
            score = _number(row.get('score'))
            if score is not None and v['target'] is not None and score < v['target']:
                add('low', f'{page.value(name)}: {page.of(score, 5)}')
        for gap in v['tool_gaps']:
            add('tool', f'{page.theirs(gap.get("tool"))}: {page.theirs(gap.get("limitation"))}')
        for text in _l(v['improvement'].get('open')):
            add('open_item', page.theirs(text))
        if v['reviewer'] in v['authors'] and v['reviewer'] or any(r.get('employee') in v['authors'] for r in v['reviews']):
            add('self_review', page.name(v, v['reviewer'] or next(r.get('employee') for r in v['reviews'] if r.get('employee') in v['authors'])))
        for missing, label in ((v['level1'], 'obligatory'), (v['floor'], 'floor'), (v['target'], 'target'), (v['dimensions'], 'scores'), (v['rounds'], 'inspections'),
                               (v['improvement'], 'corrections'), (v['tasks'], 'tokens'), (v['applied'] is not None, 'applied'), (v['pictures'], 'evidence')):
            if missing is None or missing is False or missing in ({}, []):
                add('unrecorded', page.t(label))
    matched = {f'{pid}/{v["slug"]}' for _, pid, v in items}
    for name, target in _d(_d(baseline).get('match')).items():
        if target not in matched:
            rows.append((None, [page.theirs(_d(_d(baseline.get('products')).get(name)).get('title') or name), page.t('baseline_lost'), page.theirs(baseline.get('label'))]))
    return page.table(('product', 'kind', 'detail'), rows, 'none_found')


_CSS = '''
:root{--ink:#1c2128;--paper:#fff;--edge:#d0d7de;--soft:#f4f6f8}
@media (prefers-color-scheme:dark){:root{--ink:#e6edf3;--paper:#0d1117;--edge:#30363d;--soft:#161b22}}
*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,sans-serif;color:var(--ink);background:var(--paper)}
header,main{max-width:70rem;margin:auto;padding:1rem}section{margin-top:2rem}article{margin-block:1rem}
h1,h2,h3,h4{line-height:1.25;overflow-wrap:anywhere}[hidden]{display:none!important}
.wrap{overflow-x:auto;margin-block:.5rem}table{border-collapse:collapse;width:100%}
th,td{border:1px solid var(--edge);padding:.35rem .6rem;text-align:left;vertical-align:top;min-width:6rem;overflow-wrap:break-word}
th button{font:inherit;font-weight:600;background:none;border:0;color:inherit;cursor:pointer;padding:0;text-align:left}
th[aria-sort=ascending] button::after{content:" \\2191"}th[aria-sort=descending] button::after{content:" \\2193"}
.cards{display:flex;flex-wrap:wrap;gap:.5rem}.card{background:var(--soft);border:1px solid var(--edge);border-radius:.5rem;padding:.4rem .8rem}
.none,.note{opacity:.75;font-style:italic}.below_floor{color:#d1242f}.below_target{color:#9a6700}.at_target{color:#1a7f37}
select,.tools button{font:inherit;max-width:100%;color:inherit;background:var(--soft);border:1px solid var(--edge);border-radius:.4rem;padding:.3rem .7rem}
.tools{display:flex;flex-wrap:wrap;gap:.4rem}.tools button[aria-pressed=false]{text-decoration:line-through;opacity:.6}
:focus-visible{outline:3px solid #1f6feb;outline-offset:2px}code{overflow-wrap:anywhere}
svg{width:100%;height:auto;max-width:40rem;fill:currentColor;font-size:12px}svg .grid{stroke:var(--edge)}
.key{display:inline-block;margin-right:1rem}.key i{display:inline-block;width:.8rem;height:.8rem;margin-right:.3rem}
.grid-pictures{display:grid;grid-template-columns:repeat(auto-fill,minmax(14rem,1fr));gap:1rem}figure{margin:0}img{max-width:100%;height:auto;border:1px solid var(--edge)}
'''

_JS = '''
(function(){
  document.querySelector('.controls').hidden=false;
  var pick=document.getElementById('product');
  pick.addEventListener('change',function(){
    document.querySelectorAll('[data-product]').forEach(function(el){
      el.hidden=pick.value!==''&&el.getAttribute('data-product').split(' ').indexOf(pick.value)<0;});});
  document.querySelectorAll('.tools button').forEach(function(b){b.addEventListener('click',function(){
    var on=b.getAttribute('aria-pressed')!=='true';b.setAttribute('aria-pressed',on);document.getElementById(b.dataset.section).hidden=!on;});});
  document.querySelectorAll('table.sortable').forEach(function(table){
    table.querySelectorAll(':scope>thead th').forEach(function(th,n){th.querySelector('button').addEventListener('click',function(){
      var up=th.getAttribute('aria-sort')!=='ascending',body=table.tBodies[0];
      table.querySelectorAll(':scope>thead th').forEach(function(o){o.removeAttribute('aria-sort');});
      th.setAttribute('aria-sort',up?'ascending':'descending');
      Array.from(body.rows).sort(function(a,b){
        var x=a.cells[n].textContent.trim(),y=b.cells[n].textContent.trim();
        return (up?1:-1)*x.localeCompare(y,undefined,{numeric:true});}).forEach(function(r){body.appendChild(r);});});});});
})();
'''


def render(data, language=None, *, baseline=None):
    """One self-contained page for one project or for several (`collect_all`)."""
    found = data['projects'] if 'projects' in data else [data]
    page = _Page('es' if (language or data.get('language')) == 'es' else 'en')
    several = len(found) > 1
    items, projects = [], []  # (filter key, project id, venture) and (filter keys of the project, project)
    for p in found:
        keys = []
        for v in p['ventures']:
            key = f'p{len(items)}'
            keys.append(key)
            items.append((key, p['id'], {**v, 'label': f'{p["name"]} · {v["title"]}' if several else v['title'], 'root': p['root'], 'consults': p['consults']}))
        projects.append((' '.join(keys) or None, p))
    options = f'<option value="">{page.t("all")}</option>' + ''.join(f'<option value="{key}" translate="no">{_e(v["label"])}</option>' for key, _, v in items)
    cards = ''.join(page.block(key, v['label'], (
        f'<p class="cards"><span class="card">{page.t("status")}: {page.value(v["status"])}</span><span class="card">{page.t("obligatory")}: '
        f'{page.of(v["level1"]["met"], v["level1"]["total"]) if v["level1"] else page.none()}</span></p>') if v['built'] else f'<p>{page.t("nothing")}</p>') for key, _, v in items)
    cards = cards or f'<p>{page.t("nothing")}</p>'
    sections = (('before-after', _before_after(page, items, baseline)), ('products', _products(page, items)),
                ('departments', _departments_table(page, projects)), ('employees', _employees_table(page, projects)),
                ('skills', _skills_section(page, projects)), ('evolution', _evolution(page, items)), ('defects', _defects_section(page, items)),
                ('consumption', _consumption(page, projects, items)), ('time', _time(page, items)), ('evidence', _evidence(page, items)),
                ('evaluation', _evaluation(page, items)), ('limitations', _limitations(page, projects, items, baseline)))
    title = f'{page.t("title")} · {_e(", ".join(p["name"] for p in found) or "-")}'
    toggles = ''.join(f'<button type="button" aria-pressed="true" data-section="{sid}">{page.t(sid)}</button>' for sid, _ in sections)
    empty = f'<p>{page.t("nothing")}</p>'
    body = ''.join(f'<section id="{sid}" aria-labelledby="h-{sid}"><h2 id="h-{sid}">{page.t(sid)}</h2>{inner or empty}</section>' for sid, inner in sections)
    return (f'<!doctype html>\n<html lang="{page.lang}">\n<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{title}</title><style>{_CSS}</style></head>\n<body><header><h1>{title}</h1>'
            f'<div class="controls" hidden><p><label for="product">{page.t("product")}</label> <select id="product">{options}</select></p>'
            f'<p>{page.t("sections")}</p><div class="tools">{toggles}</div></div></header>\n<main><div id="summary"><h2>{page.t("summary")}</h2>{cards}</div>\n'
            f'{body}</main><script>{_JS}</script></body>\n</html>\n')


# --- files -------------------------------------------------------------------------------------------------------

def load_baseline(path):
    """An earlier external measurement: {"label", "products": {key: {...}}, "match": {key: "<project id>/<venture>"}}."""
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except OSError as error:
        raise ValueError(f'the baseline {path} cannot be read: {error.strerror}') from None
    except ValueError:
        raise ValueError(f'the baseline {path} is not valid JSON') from None
    if not isinstance(data, dict) or not isinstance(data.get('products'), dict) or not isinstance(data.get('match'), dict):
        raise ValueError(f'the baseline {path} needs the objects "products" and "match"')
    return data


def _store(data, target, baseline):
    from . import venture
    earlier = load_baseline(baseline) if baseline else None
    venture._write(Path(target), render(data, data['language'], baseline=earlier))
    return str(target)


def write(ws, *, baseline=None, out=None):
    """The page of one project, by default quality.html in its folder."""
    return _store(collect(ws), out or Path(ws.root) / 'quality.html', baseline)


def write_all(home, *, baseline=None, out=None):
    """One page for every project of a home, by default quality.html in it."""
    return _store(collect_all(home), out or Path(home) / 'quality.html', baseline)
