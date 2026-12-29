"""Human Resources of a project, from a request in Spanish to an accepted sample. Models, network and engines are fakes."""
import contextlib
import copy
import io
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch

from aifactory import (assessment, company, consult, hr, local_workflow, organization, project_skills, projects,
                              quality, skill_acquisition as sa, toolchains, words)
from aifactory.adapters.claude_cli import ClaudeWorker
from aifactory.adapters.strata import StrataResult

from test_deliverables import GODOT, SCENE, SHIP
from test_skill_ranking import EMPLOYEE, RankingCase, SENTENCE, Github, skill

FILES = {'ship.gd': SHIP, 'main.tscn': SCENE, 'project.godot': GODOT}
PROFILE = {
    'title': 'Diseñador sénior de combate 2D', 'department': 'Estudio de juego', 'words': 'RRHH, contrata un diseñador sénior de combate 2D con experiencia en mando.',
    'capabilities': [{'name': 'Física de vuelo 2D', 'id': 'physics-2d', 'searches': ['flight', 'flight physics']}], 'programs': ['Godot 4'],
    'practice': 'Tune thrust, drag and turn together and answer every input with something visible.',
    'sample': {k: copy.deepcopy(v) for k, v in hr.SAMPLE['sample'].items()}}


class HrCase(RankingCase):
    def setUp(self):
        super().setUp()
        self.written, self.replies, self.passes, self.applies = [], {}, [True], None
        self.report = {'tool': 'godot', 'version': '4.8', 'status': 'completed', 'reason': '', 'errors': {}, 'notes': [], 'pictures': [], 'artifacts': [],
                       'steps': [{'id': 'accelerate', 'passed': True, 'detail': 'faster'}]}
        for target in (patch.object(ClaudeWorker, 'chat', lambda _, ws, prompt, budget, system=None, images=(): self.write(prompt)),
                       patch.object(toolchains, 'ensure', lambda tool: []), patch.object(toolchains, 'status', lambda tool, real=toolchains.status: {**real(tool), 'state': 'ready'})):
            target.start(); self.addCleanup(target.stop)

    def write(self, prompt):
        body = json.loads(prompt[prompt.index('{"acceptance"'):])
        self.written.append((body['file'], prompt))
        reply = self.replies.get(body['file'], FILES[body['file']])
        if isinstance(reply, StrataResult):
            return reply
        return StrataResult('proposed', f'```\n{reply}\n```', 10, metrics={'prompt_tokens': 100, 'completion_tokens': 10, 'latency_seconds': 1.0, 'finish_reason': 'stop'})

    def judge(self, ws, org, files, texts, reports, methods=None, **_):
        good = self.passes.pop(0) if len(self.passes) > 1 else self.passes[0]
        paths = {r['id']: r['path'] for r in org['deliverables']}
        criteria = [{'id': 'c1', 'file': 'ship.gd', 'text': 'The exhaust shows.', 'verdict': 'pass' if good else 'fail', 'proof': 'picture 1',
                     'fix': '' if good else 'Make the exhaust visible.', 'fix_in': 'ship.gd'}]
        return {'status': 'sample-passed' if good else 'revise', 'artifact': assessment.artifact_hash({paths[i]: t for i, t in texts.items()}),
                'reviewer': assessment.EVALUATOR, 'authors': [], 'criteria': criteria, 'scores': {'visual': {'score': 4 if good else 1, 'why': 'x'}}, 'problems': [],
                'applied': [{'skill': s, 'practice': 'x', 'file': 'ship.gd', 'fragment': 'x'} for s in (methods or {} if self.applies is None else self.applies)],
                'failed': [], 'missing': []}

    def cli(self, *argv, stdin=None):
        out, err = io.StringIO(), io.StringIO()
        feed = patch('sys.stdin', io.TextIOWrapper(io.BytesIO(json.dumps(stdin).encode()))) if stdin else contextlib.nullcontext()
        with patch.object(projects, 'active', lambda *_: self.project), feed, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = hr.main(list(argv))
        return code, json.loads(out.getvalue()) if code == 0 else err.getvalue()

    def report_html(self):
        return company.report(project_skills.load(self.project), self.project.root, ws=self.project.workspace()).read_text()

    def hire(self, **changes):
        return hr.hire(self.project, {**copy.deepcopy(PROFILE), **changes})

    def train(self, employee, **options):
        return hr.train(self.project, employee, bridge=self.bridge, github=Github(self.stars), ask=self.ask, **options)

    def try_out(self, employee, sample=None):
        return hr.try_out(self.project, employee, sample, examine=lambda *_, **__: self.report, judge=self.judge)

    def card(self, employee):
        return hr._load(self.project)['people'][employee]

    def person(self, employee):
        return next(e for e in project_skills.load(self.project)['employees'] if e['id'] == employee)

    def fit(self):
        employee = self.hire()['employee']; self.train(employee); self.try_out(employee)
        return employee


def on_screen(html):
    """What the sections of Human Resources show before anybody opens a detail."""
    shown = ''.join(re.findall(r'<section id="(?:summary|people|comparisons|samples)">.*?</section>', html, re.S))
    return re.sub(r'<[^>]+>', ' ', re.sub(r'<(details|code)\b[^>]*>.*?</\1>', ' ', shown, flags=re.S))


class CatalogueTests(unittest.TestCase):
    def test_every_fixed_text_that_the_report_can_show_has_a_spanish_form(self):
        data = company.load()
        texts = []
        for person in (data['director'], *data['employees']):
            texts += [person['title'], *person['responsibilities'], *person.get('competencies', ()), *person['quality'],
                      *person['contract'].values(), *([person['practice']] if person.get('practice') else []),
                      *(t for t in person['tools'] if ' ' in t)]  # a name without spaces is the identifier of a tool
        for department in data['departments'].values():
            texts += [department['name'], *(x for field in company.DEPARTMENT_LISTS for x in department.get(field, ()))]
        for row in data.get('candidates', ()):
            texts += [row['license'], row['version'], row['local_first'], row['decision'], *row['covers'], *row['dependencies'], *row['risks']]
        for adapter in toolchains.ADAPTERS.values():
            texts += [t for t in (adapter.licence, adapter.terms) if ' ' in t]
        self.assertEqual([t for t in dict.fromkeys(texts) if ' '.join(t.split()) not in words.SPANISH], [])


class StaffingTests(unittest.TestCase):
    goal = {'id': 'physics', 'department': 'gameplay', 'capabilities': ['physics-2d', 'input']}
    person = {'id': 'physics', 'department': 'gameplay', 'project': 'p-a', 'verified': ['input']}

    def test_hire_train_without_losing_skills_and_reuse(self):
        self.assertEqual(hr.staffing('p-a', [], [self.goal])[0]['action'], 'hire')
        trained = hr.staffing('p-a', [self.person], [self.goal])[0]
        self.assertEqual((trained['action'], trained['missing'], trained['keep']), ('train', ['physics-2d'], ['input']))
        self.assertEqual(hr.staffing('p-a', [{**self.person, 'verified': self.goal['capabilities']}], [self.goal])[0]['action'], 'reuse')

    def test_other_projects_and_repeated_jobs_are_refused(self):
        for project, staff, requests in (('p-b', [self.person], [self.goal]), ('p-a', [], [self.goal, self.goal]), ('p-a', [{**self.person, 'department': 'art'}], [self.goal]),
                                         ('p-a', [], [{**self.goal, 'capabilities': []}])):
            with self.assertRaises(hr.HrError): hr.staffing(project, staff, requests)


class HiringTests(HrCase):
    def test_a_request_in_spanish_becomes_an_employee_of_this_project_only(self):
        out = self.hire()
        self.assertEqual((out['status'], out['department'], out['state']), ('hired', 'estudio-de-juego', 'proposed'))
        person = self.person(out['employee'])
        self.assertLessEqual(set(person['tools']), set(company.WORKER_TOOLS)); self.assertEqual(person['model'], 'worker')
        self.assertIn('contrata un diseñador', hr._load(self.project)['requests'][0]['words'])
        other = projects.create(self.project.root.parent.parent, label='B', profile='opus')
        self.assertNotIn('estudio-de-juego', project_skills.load(other)['departments']); self.assertNotIn('estudio-de-juego', company.load()['departments'])
        self.assertEqual(hr.team(other)['gaps'], []); self.assertFalse(list((self.project.root / 'ventures').iterdir()))  # hiring starts no venture
        events = (self.project.root / 'floor/events.jsonl').read_text()
        self.assertIn(f'Selecting {out["employee"]}'[:40], events); self.assertNotIn('contrata un', events)

    def test_the_same_specialist_is_not_hired_twice_unless_asked(self):
        first = self.hire()['employee']
        again = self.hire(title='Diseñador de combate 2D')
        self.assertEqual((again['status'], again['candidates'][0]['employee']), ('already-employed', first))
        self.assertNotEqual(self.hire(another=True)['employee'], first)

    def test_a_profile_cannot_ask_for_tools_models_or_paths(self):
        for change in ({'tools': ['Bash']}, {'model': 'director'}, {'path': '/etc'}, {'types': ['model/blend']}, {'capabilities': []}, {'practice': 'x'},
                       {'words': 'password = "abcdef123456"'}, {'department': {'id': 'hr', 'name': 'x'}}, {'id': '../x'}, {'department': 'marketing'}):
            before = project_skills.load(self.project)
            with self.assertRaises(ValueError, msg=change): self.hire(**change)
            self.assertEqual(project_skills.load(self.project), before)

    def test_the_department_is_permanent_and_reaches_older_projects(self):
        data = project_skills.load(self.project)
        self.assertEqual({e['id'] for e in data['employees'] if e['department'] == 'hr'}, {
            'hr-people-lead', 'hr-skills-scout', 'hr-tooling-architect', 'hr-talent-evaluator'})
        theirs, others = ({s for p in (data['director'], *data['employees']) if (p['department'] == 'hr') is own for s in p['skills']} for own in (True, False))
        old = {**data, 'departments': {k: v for k, v in data['departments'].items() if k != 'hr'}, 'employees': [e for e in data['employees'] if e['department'] != 'hr'],
               'capabilities': [c for c in data['capabilities'] if not c['id'].startswith('hr/')], 'skills': {k: v for k, v in data['skills'].items() if k not in theirs - others}}
        project_skills._commit(self.project, old, 'as before Human Resources')
        self.assertIn('hr', hr.ensure(self.project)['departments']); self.assertEqual(sa.audit(self.project)[next(e for e in data['employees'] if e['id'] == assessment.EVALUATOR)['skills'][0]], 'verified')
        with self.assertRaisesRegex(hr.HrError, 'permanent'): hr.replace(self.project, 'hr-talent-evaluator', PROFILE)


class TrainingTests(HrCase):
    def test_the_best_starred_fitting_skill_is_learned_and_reaches_the_prompt(self):
        employee = self.hire()['employee']
        out = self.train(employee)
        self.assertEqual((out['state'], out['missing'], out['competencies'][0]['source'], out['competencies'][0]['stars']), ('trial', [], 'studio/flight@physics', 600))
        self.try_out(employee)
        self.assertTrue(all(SENTENCE in prompt for _, prompt in self.written))  # not a label: every file was written with its text

    def test_the_founders_choice_is_used_as_chosen_and_never_shown_as_the_star_leader(self):
        employee = self.hire()['employee']; self.train(employee)
        out = hr.add_skill(self.project, employee, source='https://github.com/small/sample/tree/main/skills/drift', capability='physics-2d', bridge=self.bridge)
        self.assertEqual((out['status'], out['source'], out['chosen']), ('installed', 'small/sample@drift', 'founder'))
        entry = self.card(employee)['capabilities']['physics-2d']
        self.assertEqual((entry['skill'], entry['chosen'], entry['stars'], entry['previous']), ('drift', 'founder', None, 'physics'))
        self.assertEqual(self.person(employee)['skills'][0], 'drift')
        written = hr.add_skill(self.project, employee, content=skill('house-style', 'Use warm colours and thick lines in every fictional poster.'))
        self.assertEqual(written['status'], 'installed')
        out = self.train(employee, again=True)  # a better-starred one is told, never put in its place
        self.assertEqual(out['competencies'][0]['status'], 'founder-choice-kept'); self.assertEqual(self.card(employee)['capabilities']['physics-2d']['skill'], 'drift')
        self.assertEqual(self.card(employee)['capabilities']['physics-2d']['alternative']['id'], 'studio/flight@physics')
        self.assertEqual(self.train(employee, again=True, change_choice=True)['competencies'][0]['status'], 'learned')
        for bad in ({}, {'source': 'a/b@c', 'content': 'x'}, {'source': 'https://github.com/small/sample'}, {'source': 'https://example.org/x'}):
            with self.assertRaises(ValueError): hr.add_skill(self.project, employee, bridge=self.bridge, **bad)

    def test_a_better_skill_replaces_the_old_one_only_after_a_sample_accepts_it(self):
        self.hits = [('small/sample@physics', 9)]
        employee = self.fit(); old = self.card(employee)['capabilities']['physics-2d']['skill']
        self.hits = [('studio/flight@physics', 1)]
        self.train(employee, again=True, words='Compara las skills que ya tiene con las mejores disponibles')
        entry = self.card(employee)['capabilities']['physics-2d']; new = entry['skill']
        self.assertNotEqual(new, old); self.assertEqual(set(self.person(employee)['skills']), {new, old})
        self.passes = [False]
        self.assertEqual(self.try_out(employee)['status'], 'failed')
        self.assertEqual((self.person(employee)['skills'], self.card(employee)['capabilities']['physics-2d']['skill']), ([old], old))
        self.train(employee, again=True); self.passes = [True]
        self.assertEqual(self.try_out(employee)['status'], 'passed'); self.assertEqual(self.person(employee)['skills'], [new])

    def test_a_failed_sample_does_not_bring_back_a_skill_that_never_proved_anything(self):
        self.hits = [('small/sample@physics', 9)]
        employee = self.hire()['employee']; self.train(employee)
        self.hits = [('studio/flight@physics', 1)]
        self.train(employee, again=True); new = self.card(employee)['capabilities']['physics-2d']['skill']
        self.passes = [False]; self.assertEqual(self.try_out(employee)['status'], 'failed')
        self.assertEqual((self.person(employee)['skills'], self.card(employee)['capabilities']['physics-2d']['skill']), ([new], new))

    def test_nothing_that_fits_is_said_and_quota_stops_politely(self):
        employee = self.hire()['employee']
        self.verdicts = {'physics': {'status': 'irrelevant'}}
        out = self.train(employee)
        self.assertEqual(out['competencies'][0]['status'], 'unfilled'); self.assertIn('original method', out['next'])
        with self.assertRaisesRegex(hr.HrError, 'no verified skill'): self.try_out(employee)

        def refused(*_, **__):
            raise consult.ConsultError('login-required', False)
        self.assertEqual(hr.train(self.project, employee, again=True, bridge=self.bridge, github=Github(self.stars), ask=refused)['competencies'][0]['status'], 'paused')

    def test_rolling_a_skill_back_asks_for_a_new_sample(self):
        employee = self.fit(); self.commit = 'b' * 40; self.texts['studio/flight@physics'] = skill('physics', SENTENCE + ' Second edition.')
        self.train(employee, again=True); self.try_out(employee)
        self.assertEqual(hr.rollback(self.project, 'physics')['version'], 'a' * 12)
        self.assertEqual((self.card(employee)['state'], self.card(employee)['capabilities']['physics-2d']['state']), ('trial', 'skill-ready'))

    def test_after_a_rollback_the_next_task_carries_the_earlier_version_and_its_text(self):
        employee = self.fit(); old = project_skills.load(self.project)['skills']['physics']['sha256']
        self.commit = 'b' * 40; self.texts['studio/flight@physics'] = skill('physics', SENTENCE + ' Second edition.')
        self.train(employee, again=True); self.written.clear(); self.try_out(employee, PROFILE['sample'])
        self.assertTrue(any('Second edition' in p for _, p in self.written))
        code, out = self.cli('rollback', 'physics')
        self.assertEqual((code, out['status'], out['version'], out['sha256']), (0, 'rolled-back', 'a' * 12, sa.lock(self.project)['skills']['physics']['sha256']))
        self.written.clear(); self.try_out(employee, PROFILE['sample'])
        trial = hr._trial(self.project, self.card(employee)['trials'][-1])
        self.assertEqual(trial['skills'], [['physics', 'a' * 12, old]])
        self.assertTrue(all(SENTENCE in p and 'Second edition' not in p for _, p in self.written[:3]))


    def test_a_rollback_without_an_earlier_version_is_refused_and_names_how_to_take_the_skill_away(self):
        employee = self.fit(); before = (self.person(employee), self.card(employee), project_skills.versions(self.project))
        code, err = self.cli('rollback', 'physics')
        self.assertEqual(code, 2)
        for needle in ('no earlier version', 'nothing was changed', 'hr remove physics'):
            self.assertIn(needle, err)
        self.assertEqual((self.person(employee), self.card(employee), project_skills.versions(self.project)), before)

    def test_after_taking_a_skill_away_the_next_task_has_neither_its_text_nor_its_receipt(self):
        employee = self.fit()
        hr.add_skill(self.project, employee, content=skill('house-style', 'Use warm colours and thick lines in every fictional poster.'))
        code, out = self.cli('ask', stdin={'action': 'remove', 'skill': 'physics'})
        self.assertEqual((code, out['status']), (0, 'withdrawn'))
        self.written.clear(); self.try_out(employee, PROFILE['sample'])
        self.assertFalse(any(SENTENCE in p for _, p in self.written))
        self.assertEqual([r[0] for r in hr._trial(self.project, self.card(employee)['trials'][-1])['skills']], ['house-style'])

    def test_a_skill_of_a_replaced_employee_can_still_be_taken_away(self):
        old = self.fit()
        new = hr.replace(self.project, old, copy.deepcopy(PROFILE))['employee']
        self.assertEqual(self.cli('remove', 'physics')[0], 0)
        self.assertEqual((self.person(old)['skills'], self.person(new)['skills']), ([], []))

    def test_a_skill_without_an_earlier_version_is_taken_away_and_the_rest_stays(self):
        data = hr.ensure(self.project); designer = next(e for e in data['employees'] if e['id'] == 'software-frontend-developer'); before = list(designer['skills'])
        self.texts['studio/flight@physics'] = skill('physics', SENTENCE)
        hr.add_skill(self.project, designer['id'], source='studio/flight@physics', bridge=self.bridge)
        now = lambda: next(e for e in project_skills.load(self.project)['employees'] if e['id'] == designer['id'])['skills']
        self.assertIn('physics', now()); self.assertIn('physics', self.card(designer['id'])['capabilities'])
        out = hr.remove(self.project, 'physics')
        self.assertEqual((out['status'], now()), ('withdrawn', before)); self.assertNotIn('physics', self.card(designer['id'])['capabilities'])
        self.assertNotIn('physics', project_skills.load(self.project)['skills']); self.assertTrue(list(self.project.path('skills', 'revisions').glob('physics-r1*')))
        self.assertTrue(sa.lock(self.project)['history'][-1]['withdrawn'])
        self.assertEqual(hr.add_skill(self.project, designer['id'], source='studio/flight@physics', bridge=self.bridge)['status'], 'installed')  # and it can come back


class SampleTests(HrCase):
    def test_an_accepted_sample_verifies_the_competency_with_its_exact_files(self):
        employee = self.fit(); card = self.card(employee)
        entry = card['capabilities']['physics-2d']
        self.assertEqual((card['state'], entry['state']), ('fit', 'verified'))
        self.assertEqual(entry['artifact'], assessment.artifact_hash(FILES))
        folder = self.project.path('hr', 'trials', card['trials'][0], 'product')
        self.assertEqual({p.name for p in folder.iterdir()}, set(FILES)); self.assertFalse(list((self.project.root / 'ventures').iterdir()))

    def test_only_a_skill_seen_applied_in_a_proven_sample_is_called_verified(self):
        employee = self.hire()['employee']; self.train(employee)
        hr.add_skill(self.project, employee, content=skill('house-style', 'Use warm colours and thick lines in every fictional poster.'))
        self.applies = ['house-style']; self.assertEqual(self.try_out(employee)['status'], 'passed')
        states = {k: c['state'] for k, c in self.card(employee)['capabilities'].items()}
        self.assertEqual((states['house-style'], states['physics-2d']), ('verified', 'given'))
        team = {c['id']: c for c in next(p for p in self.cli('team')[1]['people'] if p['id'] == employee)['capabilities']}
        self.assertEqual((team['physics-2d']['state'], team['house-style']['proof']), ('given', 'tool'))
        html = self.report_html()
        self.assertIn('en la tarea, sin demostrar que se aplicó', html)
        with patch.object(company, '_language', lambda *_: 'en'):
            self.assertIn('in the task, not shown to be applied', self.report_html())

    def test_an_applied_skill_in_a_sample_that_was_only_read_is_not_verified(self):
        employee = self.hire()['employee']; self.train(employee)
        with patch.object(hr, '_proof', lambda _: 'reading'):
            self.try_out(employee)
        self.assertEqual(self.card(employee)['capabilities']['physics-2d']['state'], 'applied-not-run')
        self.assertNotIn('verified', json.dumps(hr._load(self.project)['people']).replace('verified_at', ''))
        self.assertIn('juzgada sobre papel, no se ejecutó nada', self.report_html())

    def test_a_sample_that_was_only_read_is_never_called_proven(self):
        employee = self.fit()
        self.assertEqual(self.card(employee)['capabilities']['physics-2d']['proof'], 'tool')
        rows = lambda *files: hr._proof({'deliverables': [{'type': kind, 'level': level} for kind, level in files]})
        works, read = 'functionally-verified', 'static-valid'
        self.assertEqual([rows(('code/source', read)), rows(('doc/markdown', read)), rows(('web/html-app', works), ('image/svg', read), ('doc/markdown', read)),
                          rows(('web/html-app', works), ('code/source', read)), rows(('godot/script', works), ('godot/project', works))], ['reading', 'reading', 'tool', 'partly', 'tool'])
        with hr._change(self.project) as ledger:
            ledger['people'][employee]['capabilities']['physics-2d']['proof'] = 'reading'
        html = company.report(project_skills.load(self.project), self.project.root, ws=self.project.workspace()).read_text()
        self.assertIn('juzgada sobre papel, no se ejecutó nada', html); self.assertNotIn('demostrada en su herramienta', html)

    def test_one_correction_and_then_the_cause(self):
        employee = self.hire()['employee']; self.train(employee)
        self.passes = [False, True]
        out = self.try_out(employee)
        self.assertEqual((out['status'], out['scores_before']['visual']['score'], out['scores']['visual']['score']), ('passed', 1, 4))
        self.assertEqual([name for name, _ in self.written].count('ship.gd'), 2); self.assertEqual(len(self.written), 4)  # only the file at fault
        self.assertIn('Make the exhaust visible.', self.written[-1][1])
        self.passes = [False]
        out = self.try_out(employee, PROFILE['sample'])
        self.assertEqual(out['status'], 'failed'); self.assertIn('competency', out['cause']); self.assertEqual(self.card(employee)['state'], 'needs-review')
        self.written.clear(); self.passes = [True]
        self.assertEqual(self.try_out(employee)['status'], 'passed')  # the next attempt improves the refused files with the reasons
        first = self.written[0][1]
        self.assertIn('Make the exhaust visible.', first); self.assertIn('Previous version', first); self.assertIn('move_and_slide()', first)

    def test_a_missing_tool_is_the_cause_and_nothing_is_called_verified(self):
        employee = self.hire()['employee']; self.train(employee)
        self.report.update(status='unavailable', reason='Godot is not installed', steps=[])
        self.passes = [False]
        out = self.try_out(employee)
        self.assertIn('tool: Godot', out['cause']); self.assertNotIn('functionally-verified', {f['level'] for f in out['files']})

    def test_an_evaluator_cannot_accept_what_was_never_opened(self):
        employee = self.hire()['employee']; self.train(employee)
        for change in ({'status': 'unavailable', 'reason': 'Godot is not installed', 'steps': []}, {'status': 'completed', 'reason': '', 'steps': []}):
            self.report.update(change); self.passes = [True]
            self.assertEqual(self.try_out(employee, PROFILE['sample'])['status'], 'failed', change); self.assertEqual(self.card(employee)['state'], 'needs-review')

    def test_a_paused_sample_continues_without_repeating_accepted_files(self):
        employee = self.hire()['employee']; self.train(employee)
        self.replies['main.tscn'] = StrataResult('quota-exhausted', None, 0)
        out = self.try_out(employee)
        self.assertEqual((out['status'], out['waiting']), ('running', 'quota-exhausted'))
        with self.assertRaisesRegex(hr.HrError, 'unfinished'): self.try_out(employee, PROFILE['sample'])
        self.replies.clear()
        self.assertEqual(self.try_out(employee)['status'], 'passed')
        self.assertEqual([name for name, _ in self.written].count('ship.gd'), 1)

    def test_a_sample_is_no_way_around_the_founders_approval(self):
        employee = self.fit(); ident = self.card(employee)['trials'][0]; ws = self.project.workspace()
        plan = hr._trial(self.project, ident)['plan']
        for change in ({'workflow_id': 'b-other'}, {'trial': 'other'}, {'venture_approval': 'x'}, {'trial': None}):
            with self.assertRaises(ValueError, msg=change): local_workflow._parse(ws, {**plan, **change})
        with self.assertRaises(ValueError): local_workflow._parse(ws, {k: v for k, v in plan.items() if k != 'trial'})
        folder = self.project.path('hr', 'trials', ident); record = json.loads((folder / 'trial.json').read_text())
        more = copy.deepcopy(plan); more['tasks'].append({**more['tasks'][0], 'task_id': 'extra'})  # a record written by hand cannot widen it
        other = copy.deepcopy(plan); other['tasks'][0]['contract'] = {'path': 'shop.html', 'type': 'web/html-app'}
        for change, forged in (({'plan': more}, more), ({'plan': other}, other), ({'employee': 'nobody'}, plan), ({'employee': assessment.EVALUATOR}, plan)):
            (folder / 'trial.json').write_text(json.dumps({**record, **change}))
            with self.assertRaises(ValueError, msg=str(change)[:60]): local_workflow._parse(ws, forged)
        big = copy.deepcopy(PROFILE['sample']); big['deliverables'] *= 3
        with self.assertRaisesRegex(hr.HrError, '1-6'): self.try_out(employee, big)

    def test_a_sample_without_steps_is_refused(self):
        employee = self.hire()['employee']; self.train(employee)
        sample = copy.deepcopy(PROFILE['sample']); del sample['deliverables'][2]['play']
        with self.assertRaisesRegex(organization.OrganizationError, 'declare `play`'): self.try_out(employee, sample)


class TeamTests(HrCase):
    def test_replacing_keeps_the_history_and_retires_the_former(self):
        old = self.fit()
        out = hr.replace(self.project, old, {**copy.deepcopy(PROFILE), 'words': 'Sustituye a este especialista'})
        self.assertEqual((out['replaces'], self.person(old)['status']), (old, 'inactive'))
        self.assertEqual(self.card(old)['replaced_by'], out['employee']); self.assertTrue(self.project.path('hr', 'trials', self.card(old)['trials'][0], 'product').is_dir())
        with self.assertRaisesRegex(hr.HrError, 'no active employee'): self.train(old)
        team = {p['id']: p for p in hr.team(self.project)['people']}
        self.assertEqual((team[old]['state'], team[out['employee']]['state']), ('replaced', 'proposed'))
        self.assertIn(out['employee'], {g['employee'] for g in hr.team(self.project)['gaps']})

    def test_hr_people_can_work_in_ventures_but_the_evaluator_cannot(self):
        employee = self.fit(); data = project_skills.load(self.project)
        raw = {'product': 'A fictional drift game', 'disciplines': ['games'], 'departments': [], 'employees': [], 'tool_gaps': [], 'professional_review': False,
               'tasks': [{'id': 'design', 'employee': employee, 'objective': 'Decide the numbers of the flight model.', 'acceptance': ['Has numbers.'], 'depends_on': []}],
               'deliverables': [{**d, 'depends_on': d.get('depends_on', []), 'employee': employee} for d in PROFILE['sample']['deliverables']],
               'covers': {**dict.fromkeys(organization.TOPICS, 'not now: a fictional game for this test'), 'customer': ['design'], 'alternatives': ['design']}}
        self.assertEqual(organization._normalise({**raw, 'reuse': [employee]}, data)[1], [])
        self.assertTrue(any('cannot make it' in p for p in organization._normalise({**raw, 'reuse': [employee, assessment.EVALUATOR]}, data)[1]))

    def test_the_report_shows_people_stars_samples_and_usage(self):
        employee = self.fit(); ws = self.project.workspace()
        html = company.report(project_skills.load(self.project), self.project.root, ws=ws).read_text()
        for needle in (employee, 'studio/flight@physics', '600★', 'apto para el puesto', 'demostrada en su herramienta', 'styles, not physics', 'id="samples"', 'id="technology"', 'contrata un diseñador', 'claude-opus-5-6'):
            self.assertIn(needle, html)
        for private in ('Fictional method for', str(Path.home())):
            self.assertNotIn(private, html)

    def test_a_profile_is_updated_and_the_next_task_follows_it(self):
        employee = self.fit()
        change = {'action': 'update', 'employee': employee, 'words': 'Actualiza su perfil', 'profile': {
            'title': 'Diseñador principal de combate 2D', 'practice': 'Measure every reaction time and keep the slowest one under a tenth of a second.',
            'capabilities': [{'id': 'input', 'name': 'Mando y teclado'}]}}
        code, out = self.cli('ask', stdin=change)
        self.assertEqual((code, out['status'], out['changed']), (0, 'updated', ['capabilities', 'practice', 'title']))
        self.assertEqual((self.person(employee)['title'], self.card(employee)['state'], self.card(employee)['capabilities']['input']['state']),
                         ('Diseñador principal de combate 2D', 'training', 'missing'))
        self.assertIn('Mando y teclado', self.person(employee)['competencies'])
        self.written.clear(); self.try_out(employee, PROFILE['sample'])
        self.assertTrue(all('Measure every reaction time' in p for _, p in self.written))
        for bad in ({}, {'tools': ['Bash']}, {'practice': 'x'}):
            self.assertEqual(self.cli('ask', stdin={**change, 'profile': bad})[0], 2)
        self.assertEqual(self.cli('ask', stdin={**change, 'employee': assessment.EVALUATOR})[0], 2)

    def test_a_replacement_works_end_to_end_and_the_former_cannot_work_any_more(self):
        old = self.fit()
        code, out = self.cli('ask', stdin={'action': 'replace', 'employee': old, 'profile': PROFILE})
        new = out['employee']
        self.assertEqual((code, self.train(new)['missing']), (0, []))
        self.assertEqual(self.try_out(new)['status'], 'passed')
        self.assertEqual((self.card(new)['state'], self.card(new)['replaces'], self.person(old)['status']), ('fit', old, 'inactive'))
        for action in ({'action': 'trial', 'employee': old}, {'action': 'train', 'employee': old}):
            self.assertEqual(self.cli('ask', stdin=action)[0], 2)

    def test_a_more_starred_but_irrelevant_skill_never_beats_a_relevant_one_and_says_why(self):
        self.hits = [('studio/common@physics', 1000), ('studio/flight@physics', 1), ('old/dead@physics', 2)]
        self.stars.update({'old/dead': 'archived'}); self.verdicts = {}
        self.texts['studio/common@physics'] = skill('physics', 'A general checklist of style sheets for any web page.')
        employee = self.hire()['employee']
        code, out = self.cli_train(employee)
        row = out['competencies'][0]
        self.assertEqual((code, row['source'], row['stars']), (0, 'studio/flight@physics', 600))
        listed = next(p for p in hr.team(self.project)['people'] if p['id'] == employee)['capabilities'][0]['discarded']
        why = {r['id']: r['why'] for r in listed}
        self.assertEqual(set(why), {'studio/common@physics', 'old/dead@physics'}); self.assertIn('archived', why['old/dead@physics']); self.assertTrue(all(why.values()))

    def cli_train(self, employee):
        real = hr.train
        with patch.object(hr, 'train', lambda project, who, **options: real(project, who, **{**options, 'bridge': self.bridge, 'github': Github(self.stars), 'ask': self.ask})):
            return self.cli('train', employee)

    def test_hiring_adding_and_rolling_back_change_one_project_only(self):
        other = projects.create(self.project.root.parent.parent, label='B', profile='opus')

        def bytes_of():
            files = [p for p in sorted(other.root.rglob('*')) if p.is_file()]
            return [(str(p), p.read_bytes()) for p in [*files, company.ROOT / 'config' / 'company.json', *sorted((company.ROOT / 'config' / 'skills').rglob('*.md'))]]
        before = bytes_of()
        employee = self.fit(); self.commit = 'b' * 40; self.texts['studio/flight@physics'] = skill('physics', SENTENCE + ' Second edition.')
        self.train(employee, again=True); self.try_out(employee)
        self.assertEqual(self.cli('rollback', 'physics')[0], 0)
        hr.add_skill(self.project, employee, content=skill('house-style', 'Use warm colours and thick lines in every fictional poster.'))
        self.judge_patched(); self.assertEqual(self.cli('compare', employee, '--skill', 'house-style')[0], 0)
        self.assertEqual(bytes_of(), before)

    def judge_patched(self):
        for target in (patch.object(assessment, 'judge', self.judge), patch.object(toolchains, 'examine', lambda *_, **__: self.report)):
            target.start(); self.addCleanup(target.stop)

    def test_the_report_of_a_spanish_project_has_no_english_of_the_program(self):
        employee = self.fit()
        self.passes = [False]; self.try_out(employee, PROFILE['sample'])
        hr.hire(self.project, {**copy.deepcopy(PROFILE), 'another': True})
        html = self.report_html()
        page = re.sub(r'<(style|code|script)[^>]*>.*?</\1>|<(\w+)[^>]* translate="no"[^>]*>.*?</\2>', ' ', html, flags=re.S)
        for english in ('organisation report', 'Skills audit', 'Hiring recommendations', 'Human Resources', 'Practical tests', 'Where things stand',
                        'still missing', 'needs review', 'competency', 'Organisation chart', 'Employee inventory', 'Competencies and skills',
                        'departments', 'Responsibilities', 'Verification', 'Uncovered', 'Installed SKILL', 'Gaps', 'Model usage', 'Skip to report'):
            self.assertNotIn(english, re.sub(r'<[^>]+>', ' ', page), english)
        summary = re.search(r'<section id="summary">.*?</section>', html, re.S)[0]
        self.assertNotIn(employee, summary)
        self.assertIn('sin cambios desde que se fijó', html)
        with patch.object(company, '_language', lambda *_: 'en'):
            english = self.report_html()
        self.assertIn('unchanged since pinned', english)
        for needle in ('organisation report', 'Skills audit', 'Human Resources: people', 'Where things stand'):
            self.assertIn(needle, english)

    def test_the_report_takes_the_language_of_the_sample_when_the_founder_left_no_words(self):
        for language, expected, needle in (('Spanish', 'es', 'Recursos Humanos: personas'), ('English', 'en', 'Human Resources: people')):
            self.setUp()
            self.hire(words='', sample={**copy.deepcopy(PROFILE['sample']), 'language': language})
            html = self.report_html()
            self.assertIn(f'<html lang="{expected}"', html); self.assertIn(needle, html)

    def spanish(self):
        """The shape of the real cases: a specialist hired with words in Spanish and somebody of the base team who was given a skill."""
        employee = self.fit()
        self.texts['studio/flight@physics'] = skill('physics', SENTENCE)
        self.hits = [('studio/flight@physics', 1)]
        data = project_skills.load(self.project)
        base = next(e for e in data['employees'] if e['id'] == 'software-frontend-developer')
        hr.add_skill(self.project, base['id'], content=skill('house-style', 'Use warm colours and thick lines in every fictional poster.'),
                     words='Añade esta skill a nuestra desarrolladora de interfaces')
        return employee

    def test_a_spanish_report_has_no_sentence_of_the_program_in_english_and_no_id_on_screen(self):
        employee = self.spanish()
        html = self.report_html()
        self.assertEqual(quality.report_problems(html, 'es'), [])
        shown = on_screen(html)
        for hidden in (employee, 'software-frontend-developer', self.card(employee)['trials'][0], 'physics-2d', 'house-style'):
            self.assertNotIn(hidden, shown)
            self.assertIn(hidden, html)  # still there, inside a detail
        self.assertNotRegex(shown, r'\d{4}-\d\d-\d\dT')
        for english in ('Self-contained', 'visual 4', 'Judge technology', 'Every source'):
            self.assertNotIn(english, re.sub(r'<[^>]+>', ' ', re.sub(r'<(style|code)\b[^>]*>.*?</\1>', ' ', html, flags=re.S)), english)
        check = json.loads((self.project.root / 'ventures' / 'company-report-check.json').read_text())
        self.assertEqual(check, {'language': 'es', 'problems': []})

    def test_training_and_the_sample_ask_for_the_language_of_the_project(self):
        prompts = []

        def asked(ws, employee, purpose, prompt, **options):
            prompts.append((purpose, prompt))
            return self.ask(ws, employee, purpose, prompt, **options)

        def evaluate(*args, **options):
            def answer(ws, employee, purpose, prompt, **more):
                prompts.append((purpose, prompt))
                return json.dumps({'criteria': []}), {'id': 'q', 'model': 'fake'}
            return assessment.judge(*args, ask=answer, **options)
        for language, expected in (('Spanish', True), (None, False)):
            self.setUp(); prompts.clear()
            sample = {k: v for k, v in copy.deepcopy(PROFILE['sample']).items() if k != 'language'}
            employee = self.hire(words='RRHH, contrata una persona para el vuelo de nuestra nave' if language else 'Hire a flight designer', sample=sample)['employee']
            hr.train(self.project, employee, bridge=self.bridge, github=Github(self.stars), ask=asked)
            hr.try_out(self.project, employee, examine=lambda *_, **__: self.report, judge=evaluate)
            found = {purpose: 'in Spanish' in prompt for purpose, prompt in prompts if purpose in ('skill-names', 'skill-review', 'quality')}
            self.assertEqual(found, dict.fromkeys(('skill-names', 'skill-review', 'quality'), expected), language)

    def test_a_skill_whose_text_did_not_fit_is_said_so(self):
        employee = self.hire()['employee']; self.train(employee)
        with patch.object(hr, '_in_task', lambda *_: False):
            self.try_out(employee)
            html = self.report_html()
        self.assertEqual(self.card(employee)['capabilities']['physics-2d']['state'], 'skill-ready')
        self.assertIn('su texto no llegó a la tarea', html)
        self.assertNotIn('Skills que se notan en el trabajo', html)

    def test_the_tool_only_accepts_its_own_fields(self):
        self.assertIn('Human Resources', hr.tool(self.project, {'action': 'guide'})['guide'])
        self.assertEqual(hr.tool(self.project, {'action': 'team'})['project'], self.project.id)
        hired = hr.tool(self.project, {'action': 'hire', 'words': 'Contrata un ilustrador', 'profile': {'title': 'Ilustrador ficticio', 'capabilities': ['Ink drawing']}})
        self.assertEqual((hired['status'], hr._load(self.project)['requests'][-1]['words']), ('hired', 'Contrata un ilustrador'))
        for bad in (None, {}, {'action': 'approve'}, {'action': 'hire'}, {'action': 'team', 'project': 'p-x'}, {'action': 'train', 'employee': 'nobody'},
                    {'action': 'trial', 'employee': EMPLOYEE}):
            with self.assertRaises(ValueError, msg=bad): hr.tool(self.project, bad)


if __name__ == '__main__':
    unittest.main()
