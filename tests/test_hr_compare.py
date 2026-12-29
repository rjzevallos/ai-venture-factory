"""The same employee does the same practical sample with and without one skill, through `hr compare`. All fakes."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

from aifactory import assessment, company, hr, project_skills, projects, quality, toolchains
from aifactory.adapters.strata import StrataResult

from test_hr import FILES, HrCase, PROFILE, on_screen
from test_skill_ranking import SENTENCE

MARK = '# CAPPED'
REAL_JUDGE = assessment.judge


class CompareCase(HrCase):
    """The fake author writes the mark only when the skill reached the task (or the mark is already in the file it corrects);
    the fake evaluator judges only the files, so it cannot know which variant it reads."""

    effect = 'better'

    def setUp(self):
        super().setUp()
        self.seen = []
        for target in (patch.object(assessment, 'judge', self.judge), patch.object(toolchains, 'examine', lambda *_, **__: self.report),
                       patch.object(projects, 'active', lambda *_: self.project)):
            target.start(); self.addCleanup(target.stop)

    def write(self, prompt):
        out = super().write(prompt)
        if (SENTENCE in prompt or MARK in prompt) and out.proposal_json and 'extends' in out.proposal_json:
            return StrataResult('proposed', out.proposal_json.replace('extends', f'{MARK}\nextends', 1), 10, metrics=out.metrics)
        return out

    def judge(self, ws, org, files, texts, reports, methods=None, subject='', **_):
        marked = MARK in ''.join(texts.values())
        self.seen.append({'subject': subject, 'methods': sorted(methods or {}), 'org': json.dumps(org, sort_keys=True)})
        good = {'better': marked, 'worse': not marked, 'same': True, 'one': marked}[self.effect]
        score = 4 if good or self.effect == 'one' else 2
        paths = {r['id']: r['path'] for r in org['deliverables']}
        applied = [{'skill': s, 'practice': 'cap the speed', 'file': 'ship.gd', 'fragment': MARK} for s in (methods or {})] if marked else []
        return {'status': 'sample-passed' if good else 'revise', 'artifact': assessment.artifact_hash({paths[i]: t for i, t in texts.items()}),
                'reviewer': assessment.EVALUATOR, 'authors': [], 'scores': {'quality': {'score': score, 'why': 'x'}}, 'problems': [], 'applied': applied,
                'criteria': [{'id': 'c1', 'file': 'ship.gd', 'text': 'The speed is capped.', 'verdict': 'pass' if good else 'fail', 'proof': 'line 1',
                              'fix': '' if good else 'Cap it.', 'fix_in': 'ship.gd'}], 'failed': [], 'missing': [], 'model': 'fake-evaluator'}

    def trained(self):
        employee = self.hire()['employee']; self.train(employee)
        self.written.clear()
        return employee

    def cli(self, *argv, stdin=None):
        out, err = io.StringIO(), io.StringIO()
        feed = contextlib.nullcontext() if stdin is None else patch('sys.stdin', io.TextIOWrapper(io.BytesIO(json.dumps(stdin).encode())))
        with feed, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = hr.main(list(argv))
        return code, json.loads(out.getvalue()) if code == 0 else err.getvalue()

    def record(self, ident):
        return json.loads(self.project.path('hr', 'comparisons', f'{ident}.json').read_text())

    def html(self):
        return company.report(project_skills.load(self.project), self.project.root, ws=self.project.workspace()).read_text()


class CompareTests(CompareCase):
    def test_the_same_sample_with_and_without_the_skill_is_measured_and_stored(self):
        employee = self.trained()
        self.effect = 'worse'; self.assertEqual(self.try_out(employee)['status'], 'failed')  # earlier files never seed a comparison
        self.effect = 'better'; self.written.clear(); self.seen.clear()
        before = (self.card(employee), self.person(employee))
        code, out = self.cli('compare', employee, '--skill', 'physics')
        self.assertEqual(code, 0, out)
        record = self.record(out['comparison'])
        self.assertEqual((record['employee'], record['status'], record['skill'][0], record['samples']), (employee, 'done', 'physics', 1))
        self.assertEqual(record['skill'][1:], [project_skills.load(self.project)['skills']['physics'][k] for k in ('version', 'sha256')])
        self.assertEqual(record['sample'], PROFILE['sample'])
        pair = record['pairs'][0]
        self.assertEqual((pair['with']['skill_in_task'], pair['without']['skill_in_task']), (True, False))
        self.assertEqual(([r[0] for r in pair['with']['skills']], pair['without']['skills']), (['physics'], []))
        self.assertEqual((pair['with']['status'], pair['without']['status']), ('sample-passed', 'revise'))
        self.assertEqual((pair['with']['criteria'], pair['without']['criteria']), ({'passed': 1, 'total': 1}, {'passed': 0, 'total': 1}))
        self.assertEqual(pair['with']['steps'], {'passed': 1, 'total': 1})
        self.assertEqual((pair['with']['scores'], pair['without']['scores']), ({'quality': 4}, {'quality': 2}))
        self.assertEqual([a['skill'] for a in pair['with']['applied']], ['physics']); self.assertEqual(pair['without']['applied'], [])
        for row in (pair['with'], pair['without']):
            self.assertGreater(row['tokens'], 0); self.assertGreater(row['seconds'], 0); self.assertIn('claude', row['model']); self.assertTrue(row['completed'])
        self.assertEqual((record['conclusion']['verdict'], record['conclusion']['samples'], out['verdict']), ('better', 1, 'better'))
        self.assertEqual(out['samples'], 1)
        # the evaluator: same criteria, same methods and no name that says which variant it reads
        self.assertEqual(len({s['org'] for s in self.seen}), 1); self.assertEqual({tuple(s['methods']) for s in self.seen}, {('physics',)})
        self.assertFalse([s for s in self.seen if 'with' in s['subject']])
        # both were generated fresh, and only one of them had the text
        first = [p for name, p in self.written if name == 'ship.gd'][:2]
        self.assertEqual([SENTENCE in p for p in first], [True, False]); self.assertFalse(any('Previous version' in p for _, p in self.written))
        self.assertEqual((self.card(employee), self.person(employee)), before)  # a comparison changes neither the card nor the person
        self.assertEqual(hr._load(self.project)['requests'][-1]['kind'], 'compare')

    def test_worse_and_same_are_reported_as_such_also_through_the_ask_action(self):
        employee = self.trained()
        for effect in ('worse', 'same'):
            self.effect = effect
            code, out = self.cli('ask', stdin={'action': 'compare', 'employee': employee, 'skill': 'physics'})
            self.assertEqual((code, out['verdict'], self.record(out['comparison'])['conclusion']['verdict']), (0, effect, effect))

    def test_one_check_of_difference_in_one_sample_is_noise(self):
        employee = self.trained(); self.effect = 'one'
        out = self.cli('compare', employee, '--skill', 'physics')[1]
        self.assertEqual(out['verdict'], 'inconclusive'); self.assertIn('noise', out['why'])

    def test_repeats_add_samples(self):
        employee = self.trained()
        code, out = self.cli('compare', employee, '--skill', 'physics', '--repeats', '2')
        record = self.record(out['comparison'])
        self.assertEqual((code, record['samples'], len(record['pairs']), record['conclusion']['samples'], out['verdict']), (0, 2, 2, 2, 'better'))
        self.assertEqual(len({v['trial'] for p in record['pairs'] for v in (p['with'], p['without'])}), 4)
        # identical tasks would be answered from the earlier sample: every variant was generated
        self.assertTrue(all(v['tokens'] > 0 for p in record['pairs'] for v in (p['with'], p['without'])))
        self.assertEqual(len([p for name, p in self.written if name == 'ship.gd' and 'Problems found' not in p]), 4)

    def test_an_unfinished_variant_is_inconclusive_and_continues_without_repeating_the_rest(self):
        employee = self.trained()
        replies, original = [], self.write

        def paused(prompt):
            body = json.loads(prompt[prompt.index('{"acceptance"'):])
            if body['file'] == 'main.tscn':
                replies.append(1)
            if body['file'] == 'main.tscn' and len(replies) == 2:  # the variant without the skill
                return StrataResult('quota-exhausted', None, 0)
            return original(prompt)
        self.write = paused
        out = self.cli('compare', employee, '--skill', 'physics')[1]
        record = self.record(out['comparison'])
        self.assertEqual((record['status'], record['conclusion']['verdict'], record['pairs'][0]['without']['completed']), ('running', 'inconclusive', False))
        self.write = original; self.written.clear()
        again = self.cli('compare', employee, '--skill', 'physics')[1]
        self.assertEqual((again['comparison'], again['verdict']), (out['comparison'], 'better'))
        self.assertNotIn('ship.gd', [name for name, p in self.written if 'Problems found' not in p])

    def test_a_comparison_needs_a_skill_of_that_employee_and_a_sample(self):
        employee = self.trained()
        for argv, needle in ((('compare', employee, '--skill', 'nothing'), 'does not have the skill'), (('compare', 'nobody', '--skill', 'physics'), 'no active employee'),
                             (('compare', employee, '--skill', 'physics', '--repeats', '9'), 'repeats')):
            code, err = self.cli(*argv)
            self.assertEqual(code, 2); self.assertIn(needle, err)
        bare = self.hire(another=True, sample=None)['employee']; self.train(bare)
        self.assertIn('no sample', self.cli('compare', bare, '--skill', 'physics')[1])
        self.assertFalse(self.project.path('hr', 'comparisons').exists())

    def test_a_variant_without_the_skill_never_shows_it_as_applied(self):
        employee = self.trained(); self.effect = 'same'
        real = self.judge

        def claims(*args, methods=None, **options):  # as the real evaluator did: it reads the method, not what each author got
            verdict = real(*args, methods=methods, **options)
            return {**verdict, 'applied': [{'skill': s, 'practice': 'p', 'file': 'ship.gd', 'fragment': 'f'} for s in methods]}
        with patch.object(assessment, 'judge', claims):
            out = self.cli('compare', employee, '--skill', 'physics')[1]
        pair = self.record(out['comparison'])['pairs'][0]
        self.assertEqual(([a['skill'] for a in pair['with']['applied']], pair['without']['applied']), (['physics'], []))
        html = self.html()
        self.assertIn('no la recibió', html)
        self.assertEqual(quality.report_problems(html, 'es'), [])
        self.assertNotRegex(on_screen(html), r'estudio-de-juego-')

    def test_a_variant_that_could_not_be_judged_ends_the_comparison_and_is_named(self):
        employee = self.trained()
        real = self.judge

        def blind(*args, **options):
            return {**real(*args, **options), 'status': 'evidence-missing'}
        with patch.object(assessment, 'judge', blind):
            first = self.cli('compare', employee, '--skill', 'physics')[1]
        self.assertEqual((first['status'], first['verdict'], 'next' in first), ('done', 'inconclusive', False))
        html = self.html()
        self.assertIn('sin pruebas suficientes', html); self.assertNotIn('sin hacer', html)
        self.assertNotEqual(self.cli('compare', employee, '--skill', 'physics')[1]['comparison'], first['comparison'])

    def test_the_evaluator_of_a_comparison_is_asked_for_the_language_of_the_project(self):
        employee, prompts, real = self.trained(), [], REAL_JUDGE

        def answer(ws, who, purpose, prompt, **more):
            prompts.append(prompt)
            return json.dumps({'criteria': []}), {'id': 'q', 'model': 'fake'}
        with patch.object(assessment, 'judge', lambda *a, **k: real(*a, ask=answer, **k)):
            self.cli('compare', employee, '--skill', 'physics')
        self.assertTrue(prompts and all('Write why, proof and fix in Spanish.' in p for p in prompts))

    def test_the_report_shows_the_comparison_in_both_languages(self):
        employee = self.trained()
        self.cli('compare', employee, '--skill', 'physics')
        html = self.html()
        for needle in ('id="comparisons"', 'Con la skill y sin ella', 'mejor con la skill', 'respaldado con 1 pareja completa de 1'):
            self.assertIn(needle, html)
        with patch.object(company, '_language', lambda *_: 'en'):
            html = self.html()
        for needle in ('With and without the skill', 'better with the skill', 'backed by 1 completed pair of 1'):
            self.assertIn(needle, html)


if __name__ == '__main__':
    unittest.main()
