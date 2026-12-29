"""Company registry, staffing and org report; mocked Swift only, no live inference."""
import copy
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from aifactory import company, local_workflow, product_build, venture
from aifactory.adapters.strata import StrataAdapter, StrataResult
from aifactory.authorization import authorize

from tests.test_organization import deliverable, employee, proposal, task, teach
from tests.test_product_build import FILES, PYTHON, VISUAL, ProductCase, blocked, seen_or_not, worker
from tests.test_venture import IDEA, SOURCES, reply


def plain(html):
    """The page without the names of the columns that its cells carry for phones."""
    return re.sub(r' data-label="[^"]*"', '', html)


class CompanyRegistryTests(unittest.TestCase):
    def setUp(self):
        self.data = company.load()

    def test_registry_maps_every_template_task_to_one_worker_with_existing_capability(self):
        owners = company.owners(self.data)
        for task_id, (harness, role) in company._tasks().items():
            employee = owners[task_id]
            self.assertIn(f'{harness}/{role}', employee['capabilities'])
            self.assertEqual(employee['department'], harness)
            self.assertEqual(employee['model'], 'worker')
        heads = {d['head'] for d in self.data['departments'].values()}
        self.assertEqual({e['manager'] for e in self.data['employees'] if e['id'] in heads}, {'factory-director'})

    def test_incoherent_registries_are_rejected(self):
        cases = []
        bad = copy.deepcopy(self.data); bad['employees'][1]['capabilities'] = ['startup/launch']; cases.append(bad)
        bad = copy.deepcopy(self.data); next(e for e in bad['employees'] if e['id'] == 'software-devops-engineer')['capabilities'] = ['software/tests']; cases.append(bad)
        bad = copy.deepcopy(self.data); bad['employees'][0]['manager'] = 'startup-market-analyst'; cases.append(bad)
        bad = copy.deepcopy(self.data); bad['employees'][2]['tasks'] = ['st-market']; cases.append(bad)
        bad = copy.deepcopy(self.data); bad['employees'][1]['skills'] = ['made-up/skill']; cases.append(bad)
        bad = copy.deepcopy(self.data); del bad['employees'][1]['escalation']; cases.append(bad)
        for case in cases:
            with self.assertRaises(company.CompanyError):
                company.validate(case)

    def test_skill_pins_detect_drift_and_missing_files(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            skill = root / 'skills/x/SKILL.md'; skill.parent.mkdir(parents=True); skill.write_text('v1')
            data = {'skills': {'x': {'path': 'skills/x/SKILL.md', 'version': '1', 'source': 'test', 'license': 'MIT',
                                     'license_path': None},
                               'gone': {'path': 'skills/gone/SKILL.md', 'version': '1', 'source': 'test',
                                        'license': 'MIT', 'license_path': None}}}
            first = company.verify_skills(data, root)
            self.assertEqual((first['x']['status'], first['gone']['status']), ('unpinned', 'missing'))
            data['skills']['x']['sha256'] = first['x']['sha256']
            self.assertEqual(company.verify_skills(data, root)['x']['status'], 'verified')
            skill.write_text('v2 tampered')
            self.assertEqual(company.verify_skills(data, root)['x']['status'], 'drift')

    def test_director_selection_adds_specialists_only_for_stated_needs(self):
        base = company.select(self.data)
        self.assertNotIn('mk-seo', base['tasks'])
        seo = company.select(self.data, ['seo'])
        self.assertEqual(seo['assignments']['mk-seo'], 'marketing-seo-specialist')
        self.assertIn('marketing-head', seo['employees'])
        with self.assertRaisesRegex(company.CompanyError, 'available'):
            company.select(self.data, ['blockchain'])


    def test_software_department_has_the_requested_roles_without_duplicates(self):
        titles = {e['title'] for e in self.data['employees'] if e['department'] == 'software'}
        self.assertTrue({'Solution Architect', 'Frontend Developer', 'Backend Developer', 'QA Engineer',
                         'Security Reviewer', 'DevOps Engineer'} <= titles)
        deterministic = {e['id'] for e in self.data['employees'] if e['model'] == 'deterministic'}
        self.assertEqual(deterministic, {'software-security-reviewer', 'software-devops-engineer'})


class DynamicRegistryTests(unittest.TestCase):
    def setUp(self):
        self.data = company.load()
        # The master catalogue ships no invented discipline: only the permanent Human Resources and Quality departments.
        self.assertEqual({c['id'].split('/')[0] for c in self.data['capabilities']}, {'hr', 'quality'})
        lists = {key: ['Fictional entry'] for key in company.DEPARTMENT_LISTS}
        self.data['departments']['luthiery'] = {'name': 'Luthiery', 'head': 'luthiery-head', 'origin': 'demo-venture', **lists}
        self.data['capabilities'] += [{'id': 'luthiery/maker', 'outputs': ['draft/v1', 'file/v1'], 'deliverable_types': ['cad/dxf']}]
        shared = {'department': 'luthiery', 'responsibilities': ['Shape instruments'], 'skills': [], 'quality': ['Playable'],
                  'contract': {'input': 'idea', 'output': 'drafts'}, 'escalation': ['luthiery-head'], 'origin': 'demo-venture'}
        self.data['employees'] += [
            {**shared, 'id': 'luthiery-head', 'title': 'Head', 'manager': 'factory-director', 'model': 'director',
             'tools': list(company.HEAD_TOOLS)},
            {**shared, 'id': 'luthiery-maker', 'title': 'Maker', 'manager': 'luthiery-head', 'model': 'worker',
             'tools': [company.DRAFT_TOOL], 'capabilities': ['luthiery/maker'], 'competencies': ['wood joinery']}]

    def test_a_complete_dynamic_department_is_valid_next_to_the_base_ones(self):
        self.assertTrue(company.validate(self.data))
        for base in company.BASE_DEPARTMENTS:
            self.assertTrue(set(company.DEPARTMENT_LISTS) <= set(self.data['departments'][base]))

    def test_dynamic_entries_cannot_redefine_the_base_or_widen_anything(self):
        def person(d, eid='luthiery-maker'):
            return next(e for e in d['employees'] if e['id'] == eid)
        changes = {
            'base department removed': lambda d: d['departments'].pop('marketing'),
            'incomplete department': lambda d: d['departments']['luthiery'].pop('acceptance'),
            'unknown department field': lambda d: d['departments']['luthiery'].update(permissions=['network']),
            'base role redefined': lambda d: d['capabilities'].append({'id': 'software/shell', 'outputs': ['draft/v1'], 'deliverable_types': []}),
            'unknown output': lambda d: d['capabilities'][-1].update(outputs=['code/v1'], deliverable_types=[]),
            'unknown type': lambda d: d['capabilities'][-1].update(deliverable_types=['model/blend']),
            'files without type': lambda d: d['capabilities'][-1].update(deliverable_types=[]),
            'director model for a worker': lambda d: person(d).update(model='director'),
            'extra tool': lambda d: person(d).update(tools=['Bash']),
            'extra tool for a head': lambda d: person(d, 'luthiery-head').update(tools=['Bash']),
            'undeclared capability': lambda d: person(d).update(capabilities=['luthiery/boss']),
            'capability of another department': lambda d: person(d).update(capabilities=['software/implementation']),
            'template task taken over': lambda d: person(d).update(tasks=['st-market']),
            'credential in a text': lambda d: d['departments']['luthiery'].update(inputs=['api_key = "abcdef123456"']),
        }
        for name, change in changes.items():
            bad = copy.deepcopy(self.data)
            change(bad)
            with self.assertRaises(company.CompanyError, msg=name):
                company.validate(bad)

    def test_a_malformed_registry_file_is_refused_not_crashed(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / 'company.json'
            for bad in ({'version': 1}, {**self.data, 'employees': [None]}, {**self.data, 'departments': []}):
                path.write_text(json.dumps(bad))
                with self.assertRaises(company.CompanyError):
                    company.load(path=path)


class QualityDepartmentTests(unittest.TestCase):
    def test_the_quality_department_has_a_head_and_seven_specialists_with_their_written_method(self):
        data = company.load()
        people = {e['id']: e for e in data['employees'] if e['department'] == 'quality'}
        self.assertEqual(sorted(e['title'] for e in people.values()), sorted([
            'Head of Quality', 'Functional QA Engineer', 'Visual Quality Reviewer', 'UX Reviewer', 'Technical Reviewer',
            'Product Acceptance Reviewer', 'Domain Expert Reviewer', 'Regression Tester']))
        self.assertEqual(data['departments']['quality']['head'], 'quality-head')
        status = company.verify_skills(data)
        for eid, person in people.items():
            self.assertEqual((person['skills'], status[f'factory/{eid}']['status']), ([f'factory/{eid}'], 'verified'))
        self.assertIn('hr-talent-evaluator', {e['id'] for e in data['employees']})


class StaffedVentureTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.ws = authorize(self.root, self.root, scope='prototype', origin='direct', synthetic=True)
        guard = patch('aifactory.adapters.strata._SHARED_ROOT', self.root / 'shared')
        guard.start(); self.addCleanup(guard.stop)
        engram = patch.object(venture, '_remember', return_value='saved'); engram.start(); self.addCleanup(engram.stop)
        self.slug = venture.create(self.ws, IDEA)['slug']
        venture.add_evidence(self.ws, self.slug, SOURCES)

    def test_staffing_shapes_the_plan_and_injects_employee_practice(self):
        venture.staff(self.ws, self.slug, ['seo'])
        plan = venture.plan(self.ws, self.slug)
        self.assertEqual([t['task_id'] for t in plan['tasks']][-1], 'mk-seo')
        local_workflow._parse(self.ws, plan)
        architect = next(t for t in plan['tasks'] if t['task_id'] == 'sw-architecture')
        self.assertTrue(any(c.startswith('Professional practice: Map every component') for c in architect['constraints']))
        with self.assertRaisesRegex(venture.VentureError, 'fixed'):
            venture.staff(self.ws, self.slug, [])

    @patch.object(StrataAdapter, '_chat', autospec=True, side_effect=reply)
    def test_company_report_links_tasks_results_and_usage_to_employees(self, chat):
        venture.staff(self.ws, self.slug, ['seo'])
        venture.run(self.ws, self.slug, simulated=True)
        self.assertEqual(chat.call_count, 9)
        self.assertEqual(venture.collect(self.ws, self.slug, simulated=True)['verification'], 'passed')
        director = [{'model': 'gpt-6.2-sol', 'input_tokens': 10, 'output_tokens': 5, 'usage_records': 1}]
        path = company.report(company.load(), ws=self.ws, slug=self.slug, director=director)
        html = plain(path.read_text())
        for needle in ('id="orgchart"', 'id="assignments"', 'id="usage"', 'marketing-seo-specialist',
                       'gpt-6.2-sol', 'qwen4-35b-a3b-swift-gsq-rco-iq3_s'):
            self.assertIn(needle, html)
        self.assertIn('<td><code>marketing-seo-specialist</code></td><td>marketing</td><td>qwen4-35b-a3b-swift-gsq-rco-iq3_s</td><td>900</td><td>60</td>', html)
        self.assertIn('Trabajo local', html)
        self.assertIn('99.1%', html)  # 540 local / (540 + 5 Director) output tokens
        self.assertNotIn('<script>', html)


class ProjectReportTests(ProductCase):
    """What the founder reads about one project venture; mocked worker and fictional fixtures only."""

    @property
    def report(self):
        return plain((venture._dir(self.ws, self.slug) / 'report.html').read_text())

    def company_html(self):
        return plain(company.report(company.load_for(self.ws), self.ws.root, ws=self.ws, slug=self.slug).read_text())

    def collected(self, files, **changes):
        crew = list(dict.fromkeys(f[3] for f in files))
        self.propose(proposal(employees=[employee(e) for e in crew], tasks=[task('needs', 'startup-market-analyst')],
                              deliverables=[deliverable(*f) for f in files], **changes))
        teach(self.project, crew)
        chat = patch.object(StrataAdapter, '_chat', autospec=True, side_effect=worker(FILES))
        self.chat = chat.start(); self.addCleanup(chat.stop)
        venture.run(self.ws, self.slug, simulated=True)
        return venture.collect(self.ws, self.slug, simulated=True)

    def approve(self, out):
        return venture.approve(self.ws, self.slug, out['approval']['phrase'])

    def test_the_founder_sees_the_command_the_reachable_level_and_the_review_before_approving(self):
        out = self.collected(PYTHON[:1] + VISUAL, professional_review=True)
        command = f'aifactory approve {self.project.id} {self.slug} --phrase "{out["approval"]["phrase"]}"'
        self.assertEqual(out['approval']['command'], command)
        html = self.report
        self.assertIn(f'<code>{command}</code>', html)
        self.assertIn('Can reach', html)
        self.assertIn('no test deliverable covers it', html)  # a module without tests stops at static-valid
        self.assertNotIn('<td>functionally-verified', html)
        self.assertIn(seen_or_not(), html)
        self.assertGreaterEqual(html.count('needs professional review'), 3)
        self.assertNotIn('aifactory.model_usage', html)  # not a command of the project's ./factory
        page = self.company_html()
        self.assertIn('needs professional review', page); self.assertIn('not built', page)

    def test_a_tested_module_can_reach_functional_verification(self):
        self.collected(PYTHON)
        self.assertEqual(self.report.count('<td>functionally-verified</td>'), 2)

    def test_deliverables_that_cannot_be_built_never_reach_the_approval_phrase(self):
        with patch.object(product_build, 'check_fit', create=True, return_value=['deliverables "model": it does not fit']) as fit:
            out = self.collected(PYTHON)
        self.assertEqual(fit.call_args.args, (self.ws, self.slug))
        self.assertEqual(out['verification'], 'failed')
        self.assertNotIn('approval', out)
        self.assertIn('it does not fit', self.report); self.assertNotIn('APPROVE MVP', self.report)
        self.assertIn('deliverables-buildable', venture.next_step(self.ws, venture.load(self.ws, self.slug), simulated=True))

    def test_the_approval_covers_the_skill_each_employee_uses(self):
        self.approve(self.collected(PYTHON))
        venture.require_build_approval(self.ws, self.slug, f'b-{self.slug}')
        path = self.ws.root / 'skills/company.json'
        original = path.read_text()

        def coder(data, **changes):
            next(e for e in data['employees'] if e['id'] == 'craft-coder').update(changes)

        def text(data):
            skill = data['skills']['test/method']
            (self.ws.root / skill['path']).write_text('Forged method.')
            skill['sha256'] = venture._digest(b'Forged method.')
        for change in (lambda d: d['skills']['test/method'].update(version='1 forged'), lambda d: coder(d, practice='Forged.'),
                       lambda d: coder(d, skills=[]), text):
            data = json.loads(original); change(data); path.write_text(json.dumps(data))
            with self.assertRaisesRegex(venture.VentureError, 'does not match'):
                venture.require_build_approval(self.ws, self.slug, f'b-{self.slug}')

    def test_a_project_approved_before_the_founder_folder_can_be_approved_again(self):
        self.approve(self.collected(PYTHON))
        (self.master / 'founder-only/approvals' / self.project.id / f'{self.slug}.json').unlink()
        folder = venture._dir(self.ws, self.slug)
        record, state = (json.loads((folder / name).read_text()) for name in ('deliverables.json', 'venture.json'))
        old = {k: v for k, v in record.items() if k not in ('sha256', 'verification', 'idea_sha256', 'staff')}
        digest = venture._digest(venture._encode(old))
        (folder / 'deliverables.json').write_text(json.dumps({**old, 'sha256': digest, 'verification': record['verification']}))
        (folder / 'venture.json').write_text(json.dumps({**state, 'deliverables_sha256': digest}))
        with self.assertRaisesRegex(venture.VentureError, 'collect'):  # the old digest did not cover the idea or the team
            venture.approve(self.ws, self.slug, f'APPROVE MVP {self.slug} {digest[:12]}')
        self.approve(venture.collect(self.ws, self.slug, simulated=True))
        self.assertEqual(self.build()[0]['status'], 'verified')

    def test_the_report_and_the_next_step_follow_the_build(self):
        done = self.approve(self.collected(PYTHON + VISUAL, professional_review=True))
        self.assertIn(f'aifactory build {self.project.id} {self.slug}', done['next'])
        self.assertIn('Approved by the founder', self.report); self.assertNotIn('Ready for founder review', self.report)
        out, _ = self.build(runner=blocked)
        self.assertEqual(out['stage'], 'build-blocked')  # the stored stage name stays; the words say what exists
        self.assertIn('4 files', out['summary']); self.assertIn('tests not run', out['summary'])
        self.assertIn(f'aifactory build {self.project.id} {self.slug}', out['next'])
        self.assertNotIn('isolation_diagnose', out['next'])
        self.assertIn(out['summary'], self.report)
        out, _ = self.build()
        self.assertEqual(out['stage'], 'build-static-valid')
        self.assertIn('needs professional review', out['summary']); self.assertIn('professional', out['next'])
        self.assertIn(out['summary'], self.report)
        self.assertIn('functionally-verified · needs professional review', self.company_html())
        rows = {p['id']: p for p in company.roster(self.ws, self.slug, simulated=True)}
        self.assertTrue(all(d['needs_professional_review'] for d in rows['craft-writer']['deliverables']))

    def test_the_founder_reads_where_the_result_is_and_what_is_still_open(self):
        gap = {'tool': 'Print shop', 'needed_for': 'paper copies', 'limitation': 'Nobody has printed it.'}
        self.approve(self.collected(PYTHON + VISUAL, tool_gaps=[gap]))
        self.assertNotIn('How to see it', self.report)
        with patch.dict('os.environ', {'WSL_DISTRO_NAME': 'Fiction-26.04'}):
            self.build()
        html, folder = self.report, venture._dir(self.ws, self.slug) / 'build'
        self.assertLess(html.index('How to see it'), html.index('What you have to decide'))
        self.assertIn(f'<code>{folder / "product"}</code>', html); self.assertIn('wsl.localhost\\Fiction-26.04' + str(folder).replace('/', '\\'), html)
        self.assertIn('manual.md', html); self.assertIn('What is still open', html); self.assertIn('Nobody has printed it.', html)
        org = {'deliverables': [{'id': 's', 'type': 'service/python-app', 'path': 'app.py', 'depends_on': []}, {'id': 'p', 'type': 'web/html-app', 'path': 'app.html', 'depends_on': ['s']},
                                {'id': 'c', 'type': 'cad/openscad', 'path': 'part.scad', 'depends_on': []}]}
        build = {'deliverables': [{'id': i, 'path': p, 'level': 'static-valid'} for i, p in (('s', 'app.py'), ('p', 'app.html'), ('c', 'part.scad'))],
                 'native': [{'target': 'windows', 'file': 'game.exe'}, {'target': 'linux', 'reason': 'no templates'}]}
        with patch.dict('os.environ', {'WSL_DISTRO_NAME': '"><script>'}):
            said = venture._see_html(self.ws, self.slug, org, build)
        for text in ('python3 serve.py app.py app.html --demo', 'its .stl with any 3D viewer', f'<code>{folder / "native"}</code>', 'computer with Windows'):
            self.assertIn(text, said)
        self.assertNotIn('script', said); self.assertEqual(said.count('serve.py'), 1)
        with patch.dict('os.environ', {'WSL_DISTRO_NAME': 'Fiction-26.04'}):  # the program for Windows is looked for from Windows
            self.assertIn('wsl.localhost\\Fiction-26.04' + str(folder / 'native').replace('/', '\\'), venture._see_html(self.ws, self.slug, org, build))

    def test_a_paused_build_tells_the_founder_what_to_do(self):
        self.approve(self.collected(VISUAL))
        self.chat.side_effect = lambda *_: StrataResult('login-required', None, 0, metrics={})
        with patch.object(local_workflow.core, 'REFUSALS', frozenset({'login-required'})):
            out, _ = self.build()
        self.assertEqual((out['stage'], out['status'], out['stopped']['reason']), ('approved', 'generation-paused', 'login-required'))
        self.assertIn(f'aifactory login {self.project.id}', out['next'])
        self.assertIn('the employees are not logged in', self.report)  # said in words, never as a code
        self.assertNotIn('login-required', self.report)
        self.assertIn('login-required', venture.next_step(self.ws, venture.load(self.ws, self.slug)))

    def test_work_is_credited_to_the_model_that_did_it_after_a_profile_switch(self):
        out = self.collected(VISUAL)
        path = venture.workflow_dir(self.ws, f'v-{self.slug}', True) / 'checkpoint.json'
        state = json.loads(path.read_text())
        attempt = state['records']['needs']['attempts'][-1]
        attempt.update(model='claude-opus-5-6', profile='opus')  # as if this draft had been written before the switch
        attempt['receipt_sha256'] = local_workflow._hash(local_workflow._encode(
            {k: v for k, v in attempt.items() if k != 'receipt_sha256'}))
        path.write_text(json.dumps(state))
        self.approve(out)
        self.build()
        swift = 'qwen4-35b-a3b-swift-gsq-rco-iq3_s'
        self.assertIn('claude-opus-5-6', self.report)
        page = self.company_html()
        self.assertIn('<td><code>startup-market-analyst</code></td><td>startup</td><td>claude-opus-5-6</td>', page)
        self.assertIn(f'<td><code>craft-writer</code></td><td>craft</td><td>{swift}</td>', page)
        self.assertNotIn('Local generation share', page)  # not all of it was local
        rows = {p['id']: p for p in company.roster(self.ws, self.slug, simulated=True)}
        self.assertEqual(rows['startup-market-analyst']['models_used'], ['claude-opus-5-6'])
        self.assertEqual(rows['startup-market-analyst']['model'], swift)  # what would run next
        self.assertEqual(rows['craft-writer']['deliverables'][0]['model'], swift)

    def test_people_without_work_are_an_appendix(self):
        self.collected(PYTHON)
        page = self.company_html()
        team = page[page.index('<section id="team">'):page.index('<section id="assignments">')]
        self.assertIn('craft-coder', team); self.assertIn('startup-market-analyst', team)
        self.assertNotIn('marketing-', team)
        self.assertLess(page.index('<section id="usage">'), page.index('<section id="orgchart">'))
        self.assertIn('no work in this venture', page[page.index('<section id="inventory">'):])

    def test_next_steps_of_a_project_name_its_own_commands(self):
        hint = lambda: venture.next_step(self.ws, venture.load(self.ws, self.slug), simulated=True)
        self.assertIn('company guide', hint()); self.assertIn(f'venture organize {self.slug}', hint())
        self.assertNotIn('venture run', hint())
        self.propose()
        self.assertIn('company_skills', hint()); self.assertIn('"phase":"plan"', hint())
        teach(self.project, ['craft-designer', 'craft-modeller'])
        venture.plan(self.ws, self.slug)
        self.assertIn('"phase":"plan"', hint()); self.assertIn(f'venture collect {self.slug}', hint())


if __name__ == '__main__':
    unittest.main()
