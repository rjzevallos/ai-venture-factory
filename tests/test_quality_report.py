"""The quality dashboard: every figure comes from records; what nobody recorded is said to be not recorded."""
import base64
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import types
import unittest

from aifactory import quality_report

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')
ROOT = Path(quality_report.__file__).resolve().parent.parent
CHECKER = next((p for p in (ROOT / 'release/public/skills/factory-reporting/scripts/check_report.py',
                            ROOT / 'skills/factory-reporting/scripts/check_report.py') if p.is_file()), None)


def put(root, name, value):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode())


def tasks(*rows):
    return [{'task_id': i, 'prompt_tokens': p, 'completion_tokens': c, 'latency_seconds': s,
             'models': {'model-x': {'prompt_tokens': p, 'completion_tokens': c, 'latency_seconds': s}}} for i, p, c, s in rows]


ORG = {'product': 'Lamp shop', 'language': 'English', 'slug': 'lamp',
       'departments': [{'id': 'design', 'name': 'Product Design'}],
       'employees': [{'id': 'design-maker', 'title': 'Lamp Maker', 'department': 'design', 'skills': ['openscad']},
                     {'id': 'software-builder', 'title': 'Page Builder', 'department': 'software', 'skills': ['web-ui']}],
       'deliverables': [{'id': 'base', 'path': 'base.scad', 'type': 'cad/openscad', 'employee': 'design-maker'},
                        {'id': 'page', 'path': 'page.html', 'type': 'web/page', 'employee': 'software-builder'}],
       'tasks': [{'id': 'customer', 'employee': 'software-builder'}],
       'tool_gaps': [{'tool': '3D printer', 'limitation': 'nothing is printed here', 'needed_for': 'the fit'}]}


def new_venture(root, slug='lamp', org=ORG):
    v = f'ventures/{slug}'
    put(root, f'{v}/venture.json', {'slug': slug, 'idea': 'A shop of printed lamps', 'stage': 'build-static-valid', 'rounds': 2,
                                    'build': {'accepted': False, 'summary': '2 files'}, 'created_at': '2026-12-01T10:00:00+00:00', 'updated_at': '2026-12-01T10:10:00+00:00'})
    put(root, f'{v}/organization.json', org)
    put(root, f'{v}/usage.json', {'per_task': tasks(('customer', 100, 10, 2.0))})
    put(root, f'{v}/build/usage.json', {'build': {'per_task': tasks(('base', 200, 20, 3.0), ('page', 300, 30, 4.0))},
                                        'repair': {'per_task': tasks(('page', 400, 40, 5.0))}})
    put(root, f'{v}/build/plan.json', {'tasks': [{'task_id': 'base', 'input_artifacts': ['idea', 'm1']}, {'task_id': 'page', 'input_artifacts': ['idea']}],
                                       'artifacts': {'m1': {'text': 'Method reference from skill openscad 1, not evidence: x', 'full': ''}}})
    put(root, f'{v}/build/pictures/page.png', PNG)
    quality = {'status': 'below-target', 'floor': 3, 'target': 4, 'artifact': 'a' * 64, 'authors': ['design-maker', 'software-builder'],
               'criteria': [{'id': 'c1', 'file': 'page.html', 'text': 'The price shows', 'verdict': 'pass', 'proof': 'price <b>12</b>', 'fix': ''}],
               'requirements': [{'id': 'r1', 'text': 'The lamp has a base', 'source': 'a base that stands', 'origin': 'founder', 'check': 'measure', 'verdict': 'met',
                                 'proof': '60 mm wide', 'evidence': {'kind': 'measure', 'ref': 'base.scad'}, 'fix': '', 'file': 'base.scad'},
                                {'id': 'r2', 'text': 'The page takes an order', 'source': 'orders', 'origin': 'practice', 'check': 'step', 'verdict': 'not-met',
                                 'proof': 'button does nothing', 'evidence': {'kind': 'step', 'ref': 'order'}, 'fix': 'wire it', 'file': 'page.html'},
                                {'id': 'r3', 'text': 'The lamp can be printed', 'source': 'printable', 'origin': 'criteria', 'check': 'test', 'verdict': 'pending',
                                 'proof': '', 'evidence': {}, 'fix': '', 'file': 'base.scad'}],
               'level1': {'met': 1, 'not_met': 1, 'pending': 1, 'total': 3},
               'scores': {'function': {'score': 4, 'why': 'steps pass', 'evidence': ['step order'], 'reviewer': 'quality-qa'},
                          'visual': {'score': 2, 'why': 'the button <script>alert(1)</script> overlaps', 'evidence': [], 'reviewer': 'quality-visual'}},
               'not_applicable': {'performance': 'no load'},
               'reviews': [{'role': 'functional-qa', 'employee': 'quality-qa', 'model': 'model-x', 'receipt': 'r-qa', 'seconds': 7, 'tokens': {'input': 70, 'output': 7}, 'status': 'answered'},
                           {'role': 'visual', 'employee': 'quality-visual', 'model': 'model-x', 'receipt': 'r-vi', 'seconds': 8, 'tokens': {'input': 80, 'output': 8}, 'status': 'answered'}],
               'problems': [], 'pictures': [f'{v}/build/pictures/page.png', '../outside.png']}
    rounds = [{'stage': 'first-pass', 'corrected': [], 'verdict': 'revise', 'scores': {'function': 2, 'visual': 3}, 'failed': ['page.html: the order fails'],
               'level1': {'met': 0, 'total': 3, 'pending': 2}, 'seconds': 30, 'tokens': {'input': 1, 'output': 1}},
              {'stage': 'after-repair', 'corrected': ['page'], 'verdict': 'revise', 'scores': {'function': 4, 'visual': 1}, 'failed': ['page.html: the label overlaps'],
               'level1': {'met': 1, 'total': 3, 'pending': 1}, 'strategy': 'targeted-fix', 'kept': True, 'seconds': 20, 'tokens': {'input': 2, 'output': 2},
               'causes': [{'deficiency': 'the order fails', 'cause': 'no handler', 'employee': 'software-builder', 'action': 'add the handler'}]},
              {'stage': 'after-round-2', 'corrected': ['page'], 'verdict': 'revise', 'scores': {'function': 1}, 'failed': ['page.html: the page is blank'],
               'level1': {'met': 0, 'total': 3, 'pending': 1}, 'strategy': 'rewrite', 'kept': False, 'seconds': 10, 'tokens': {'input': 1, 'output': 1}}]
    improvement = {'iterations': 2, 'max': 3, 'best': 'after-repair', 'reverted_from': 'after-round-2',
                   'initial': {'level1': {'met': 0, 'total': 3}, 'scores': {'function': 2, 'visual': 3}},
                   'final': {'level1': {'met': 1, 'total': 3}, 'scores': {'function': 4, 'visual': 2}},
                   'fixed': ['the order fails'], 'open': ['the button overlaps'], 'skills_added': [{'employee': 'design-maker', 'skill': 'openscad'}],
                   'employee_changes': [], 'tool_changes': [], 'tokens': {'input': 3, 'output': 3}, 'seconds': 50}
    put(root, f'{v}/build/results.json', {'status': 'static-valid', 'rounds': rounds, 'quality': quality, 'improvement': improvement,
                                          'deliverables': [{'id': 'base', 'path': 'base.scad', 'employee': 'design-maker', 'level': 'static-valid', 'state': 'generated', 'problems': []},
                                                           {'id': 'page', 'path': 'page.html', 'employee': 'software-builder', 'level': None, 'state': 'generated', 'problems': ['button']}],
                                          'opened': {'chromium': {'status': 'completed', 'version': '1', 'steps': [], 'pictures': []}}})


def project(root, label='Garden', ident='p-20261201-aaaaaaaa'):
    put(root, 'project.json', {'id': ident, 'label': label})
    put(root, 'skills/company.json', {'departments': {'software': {'name': 'Software'}},
                                      'employees': [{'id': 'quality-qa', 'title': 'Functional Tester', 'department': 'quality'}]})
    return types.SimpleNamespace(root=root)


class Case(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.tmp = Path(scratch.name).resolve()

    def full(self):
        root = self.tmp / 'full'
        ws = project(root)
        new_venture(root)
        put(self.tmp, 'full/hr/consult/consultations.json', [
            {'id': 'r-qa', 'employee': 'quality-qa', 'purpose': 'quality', 'model': 'model-x', 'metrics': {'latency_seconds': 7.0, 'prompt_tokens': 70, 'completion_tokens': 7}},
            {'id': 'r-s', 'employee': 'hr-skills-scout', 'purpose': 'skill-review', 'model': 'model-x', 'metrics': {'latency_seconds': 1.0, 'prompt_tokens': 5, 'completion_tokens': 1}}])
        put(root, 'hr/comparisons/c1.json', {'employee': 'design-maker', 'skill': ['openscad', '1', 'x'], 'conclusion': 'better', 'samples': 2,
                                             'variants': {'with': {'status': 'sample-passed', 'criteria': {'passed': 5, 'total': 6}, 'tokens': 900, 'seconds': 12},
                                                          'without': {'status': 'revise', 'criteria': {'passed': 3, 'total': 6}}}})
        return ws

    def old(self, name='old'):
        root = self.tmp / name
        ws = project(root, 'Old one', 'p-20261202-bbbbbbbb')
        put(root, 'ventures/box/venture.json', {'idea': 'Cajas de carton', 'stage': 'build-static-valid', 'build': {'accepted': True}})
        put(root, 'ventures/box/organization.json', {'product': 'Cajas', 'language': 'Spanish', 'employees': [{'id': 'design-maker', 'title': 'Diseño', 'department': 'design'}],
                                                     'deliverables': [{'id': 'caja', 'path': 'caja.svg', 'employee': 'design-maker'}]})
        put(root, 'ventures/box/build/results.json', {
            'status': 'static-valid', 'deliverables': [{'id': 'caja', 'path': 'caja.svg', 'employee': 'design-maker', 'problems': []}],
            'rounds': [{'stage': 'first-pass', 'corrected': [], 'verdict': 'revise', 'scores': {'visual': 2}, 'failed': []},
                       {'stage': 'after-repair', 'corrected': ['caja'], 'verdict': 'sample-passed', 'scores': {'visual': 3}, 'failed': []}],
            'quality': {'status': 'sample-passed', 'reviewer': 'hr-talent-evaluator', 'criteria': [{'id': 'c1', 'file': 'caja.svg', 'text': 'Se lee', 'verdict': 'pass', 'proof': 'nombre entero'}],
                        'scores': {'visual': {'score': 3, 'why': 'bien'}}, 'problems': [], 'pictures': []}})
        return ws

    def empty(self):
        return project(self.tmp / 'empty', 'Empty', 'p-20261203-cccccccc')

    def page(self, ws, **more):
        data = quality_report.collect(ws)
        return quality_report.render(data, data['language'], **more)

    @staticmethod
    def section(html, name):
        return re.search(rf'<section id="{name}".*?</section>', html, re.S)[0]


class SectionTests(Case):
    def test_before_and_after_uses_first_inspection_final_and_an_external_baseline(self):
        ws = self.full()
        baseline = {'label': 'Second judge', 'products': {'lamp-1': {'title': 'Lamp', 'obligatory': {'met': 4, 'total': 9}, 'unmet': ['no stand'], 'scores': {'visual': 2}}},
                    'match': {'lamp-1': 'p-20261201-aaaaaaaa/lamp'}}
        row = quality_report.collect(ws)['ventures'][0]
        self.assertEqual((row['initial']['level1']['met'], row['final']['level1']['met']), (0, 1))
        self.assertEqual((row['initial']['scores']['function'], row['final']['scores']['function']), (2, 4))
        text = self.section(self.page(ws, baseline=baseline), 'before-after')
        for wanted in ('0 of 3', '1 of 3', '4 of 9', 'Second judge', 'no stand'):
            self.assertIn(wanted, text)
        self.assertNotIn('Second judge', self.page(ws))
        with self.assertRaises(ValueError):
            quality_report.write(ws, baseline=self.tmp / 'missing.json')

    def test_compliance_per_product_counts_obligatory_requirements_and_dimensions(self):
        row = quality_report.collect(self.full())['ventures'][0]
        self.assertEqual(row['level1'], {'met': 1, 'not_met': 1, 'pending': 1, 'total': 3})
        text = self.section(self.page(self.full()), 'products')
        for wanted in ('Met 1', 'Not met 1', 'Pending 1', 'The page takes an order', 'button does nothing', 'below the floor', 'meets the target', 'not applicable', '<details>'):
            self.assertIn(wanted, text)

    def test_compliance_per_department(self):
        rows = {d['name']: d for d in quality_report.collect(self.full())['departments']}
        self.assertEqual((rows['Product Design']['met'], rows['Product Design']['total']), (1, 2))
        self.assertEqual((rows['Software']['met'], rows['Software']['total'], rows['Software']['criteria_passed']), (0, 1, 1))
        self.assertIn('Product Design', self.section(self.page(self.full()), 'departments'))

    def test_performance_per_employee(self):
        rows = {p['name']: p for p in quality_report.collect(self.full())['employees']}
        maker, builder = rows['Lamp Maker'], rows['Page Builder']
        self.assertEqual((maker['authored'], maker['first_time'], maker['corrections'], maker['defects']), (1, 1, 0, 0))
        self.assertEqual((builder['authored'], builder['first_time'], builder['corrections'], builder['defects']), (1, 0, 2, 1))
        self.assertEqual((builder['input'], builder['output'], builder['seconds']), (800, 80, 11.0))
        self.assertEqual(rows['Functional Tester']['input'], 70)
        self.assertIn('Page Builder', self.section(self.page(self.full()), 'employees'))

    def test_skills_who_had_them_whether_they_arrived_and_were_applied_and_comparisons(self):
        data = quality_report.collect(self.full())
        rows = {s['skill']: s for s in data['skills']}
        self.assertEqual((rows['openscad']['reached'], rows['web-ui']['reached'], rows['openscad']['applied']), (True, False, None))
        text = self.section(self.page(self.full()), 'skills')
        for wanted in ('openscad', 'Lamp Maker', 'better', '5 of 6', '3 of 6', 'not recorded'):
            self.assertIn(wanted, text)

    def test_quality_evolution_has_a_chart_and_a_table_per_product(self):
        text = self.section(self.page(self.full()), 'evolution')
        self.assertIn('<svg', text); self.assertEqual(text.count('<polyline'), 3)  # function, visual and obligatory requirements
        for wanted in ('First inspection', 'Correction 1', '1 of 3', 'targeted-fix'):
            self.assertIn(wanted, text)

    def test_defects_say_cause_who_strategy_and_whether_they_stayed_fixed(self):
        rows = {d['what']: d for d in quality_report.collect(self.full())['ventures'][0]['defects']}
        self.assertEqual((rows['page.html: the order fails']['state'], rows['page.html: the label overlaps']['state'], rows['page.html: the page is blank']['state']),
                         ('fixed', 'open', 'reverted'))
        text = self.section(self.page(self.full()), 'defects')
        for wanted in ('no handler', 'add the handler', 'Page Builder', 'targeted-fix', 'not kept', 'Reverted'):
            self.assertIn(wanted, text)

    def test_model_consumption_and_time(self):
        ws = self.full()
        self.assertEqual(quality_report.collect(ws)['totals'], {'input': 1075, 'output': 108, 'seconds': 22.0})
        html = self.page(ws)
        for wanted in ('1,075', 'skill-review'):
            self.assertIn(wanted, self.section(html, 'consumption'))
        for wanted in ('14 s', '600 s'):  # model time of the product, and from creation to the last change
            self.assertIn(wanted, self.section(html, 'time'))

    def test_visual_evidence_is_embedded_only_from_inside_the_project(self):
        ws = self.full()
        put(self.tmp, 'outside.png', PNG)
        put(ws.root, 'ventures/lamp/build/pictures/big.png', b'x' * (quality_report.PICTURE_BYTES + 1))
        results = json.loads((ws.root / 'ventures/lamp/build/results.json').read_text())
        results['quality']['pictures'] += ['ventures/lamp/build/pictures/big.png', str(self.tmp / 'outside.png')]
        put(ws.root, 'ventures/lamp/build/results.json', results)
        text = self.section(self.page(ws), 'evidence')
        self.assertEqual(text.count('data:image/png;base64,'), 1)
        self.assertIn('too large', text); self.assertIn('outside the project', text); self.assertNotIn(str(self.tmp), text)

    def test_independent_evaluation_shows_each_role_with_scores_reasons_and_proofs(self):
        text = self.section(self.page(self.full()), 'evaluation')
        for wanted in ('Functional tester', 'Visual reviewer', 'Functional Tester', 'steps pass', 'price &lt;b&gt;12&lt;/b&gt;', 'translate="no"', '70'):
            self.assertIn(wanted, text)
        self.assertNotIn('<script>alert', text)

    def test_pending_limitations_and_what_was_not_recorded(self):
        text = self.section(self.page(self.full()), 'limitations')
        for wanted in ('The page takes an order', 'The lamp can be printed', '3D printer', 'Visual quality: 2 of 5', 'the button overlaps'):
            self.assertIn(wanted, text)


class PageTests(Case):
    def test_old_projects_and_projects_with_nothing_built_are_not_errors(self):
        old = quality_report.collect(self.old())
        self.assertIsNone(old['ventures'][0]['level1']); self.assertIsNone(old['totals']['input']); self.assertEqual(old['language'], 'es')
        html = self.page(self.old())
        self.assertIn('<html lang="es"', html); self.assertIn('sin registrar', html); self.assertIn('Se lee', html); self.assertIn('Cumplimiento por producto', html)
        empty = self.page(self.empty())
        self.assertIn('not recorded', empty); self.assertIn('Nothing has been built yet', empty)

    def test_broken_records_are_not_an_error(self):
        ws = self.full()
        put(ws.root, 'ventures/lamp/build/results.json', b'{not json')
        put(ws.root, 'ventures/odd/venture.json', {'idea': 1, 'build': 'x'})
        put(ws.root, 'ventures/odd/build/results.json', {'rounds': 'x', 'quality': {'scores': {'visual': 'high'}, 'requirements': [1]}, 'deliverables': [None]})
        self.assertIn('not recorded', self.page(ws))

    def test_one_self_contained_page_without_internal_ids_on_the_first_screen(self):
        for ws in (self.full(), self.old(), self.empty()):
            path = Path(quality_report.write(ws))
            self.assertEqual(path, ws.root / 'quality.html')
            html = path.read_text()
            self.assertNotRegex(html, r'https?://|<link|@import|src="(?!data:)')
            first = html[html.index('<body'):html.index('<section id="before-after"')]
            for ident in ('p-2026', 'design-maker', 'software-builder', 'quality-qa', '>lamp<', 'r-qa'):
                self.assertNotIn(ident, first)
            for name in ('before-after', 'products', 'departments', 'employees', 'skills', 'evolution', 'defects', 'consumption', 'time', 'evidence', 'evaluation', 'limitations'):
                self.assertIn(f'<section id="{name}"', html)
            if CHECKER:
                done = subprocess.run([sys.executable, '-B', str(CHECKER), str(path)], capture_output=True, text=True, timeout=60)
                self.assertIn('0 problems, 0 warnings', done.stdout)

    def test_all_projects_of_a_home_in_one_page(self):
        home = self.tmp / 'home'
        for name, ident in (('one', 'p-20261201-aaaaaaaa'), ('two', 'p-20261202-bbbbbbbb')):
            root = home / 'projects' / ident
            project(root, name, ident); new_venture(root)
        data = quality_report.collect_all(home)
        self.assertEqual([p['name'] for p in data['projects']], ['one', 'two'])
        path = Path(quality_report.write_all(home, out=self.tmp / 'all.html'))
        html = path.read_text()
        self.assertIn('one · Lamp shop', html); self.assertIn('two · Lamp shop', html); self.assertEqual(html.count('<option'), 3)


if __name__ == '__main__':
    unittest.main()
