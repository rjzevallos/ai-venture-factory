"""The bounded improvement loop: causes, the ladder of strategies, the best version kept, its record and the founder's revert.
Every model, Human Resources and the step writer are fakes; the files are invented."""
import contextlib
from hashlib import sha256
import io
import json
import unittest
from unittest.mock import patch

from aifactory import consult, local_workflow, organization, product_build, profiles, project_skills, quality, settings, skill_acquisition, toolchains, venture
from aifactory.checkpoints import _encode
from aifactory.adapters.claude_cli import ClaudeWorker
from aifactory.adapters.strata import StrataAdapter, StrataResult

from tests.test_deliverables import DOC, PAGE
from tests.test_organization import deliverable, employee, proposal, task, teach
from tests.test_product_build import ProductCase, isolated, worker

NEED = 'The manual names every part.'
MANUAL = [('manual', 'doc/markdown', 'manual.md', 'craft-designer', ['needs'])]
TWO = [*MANUAL, ('notes', 'doc/markdown', 'notes.md', 'craft-writer', ['needs'])]
METHOD = '---\nname: parts\ndescription: Fictional method about parts.\n---\n# Method\n\n- Name each fictional part with its number and its size.\n'


def versions(n=8):
    return [DOC + f'\nDraft {k}.\n' for k in range(n)]


def verdict(met, score, *, status=None, pending_dimensions=None, extra=()):
    status = status or ('revise' if not met else 'below-target' if score < 4 else 'sample-passed')
    return {'status': status, 'artifact': 'a' * 64, 'reviewer': 'quality-acceptance', 'authors': [], 'criteria': list(extra), 'problems': [], 'applied': [],
            'failed': [], 'missing': [], 'floor': 3, 'target': 4, 'level1': {'met': int(met), 'not_met': int(not met), 'pending': 0, 'total': 1},
            'requirements': [{'id': 'r1', 'text': NEED, 'source': 'parts', 'origin': 'founder', 'check': 'read', 'verdict': 'met' if met else 'not-met',
                              'proof': 'line 2', 'evidence': None, 'fix': 'Name every part.', 'file': 'manual.md'}],
            'scores': {'deliverables': {'score': score, 'why': 'fictional', 'fix': 'Add a table.', 'file': 'manual.md', 'reviewer': 'quality-acceptance', 'evidence': []}},
            'pending_dimensions': pending_dimensions or {}, 'not_applicable': {'visual': 'nothing in this product can be photographed'},
            'reviews': [{'role': 'acceptance', 'employee': 'quality-acceptance', 'model': 'm', 'receipt': 'r', 'seconds': 2, 'tokens': {'input': 7, 'output': 3}, 'status': 'answered'}]}


class Coach:
    """Stands for the Head of Quality, Human Resources and the step writer."""
    def __init__(self, case, cause='author-error', **answers):
        self.case, self.cause, self.answers, self.calls = case, cause, answers, []

    def classify(self, org, deficiencies, people, subject):
        self.calls.append(('classify', [d['key'] for d in deficiencies]))
        return {d['key']: {'cause': self.cause, 'employee': d['employee'], 'why': 'fictional'} for d in deficiencies}, {'input': 5, 'output': 2}

    def train(self, employee_id, need):
        self.calls.append(('train', employee_id))
        teach(self.case.project, [employee_id], 'test/parts', METHOD)
        return ['test/parts']

    def tool(self, row):
        self.calls.append(('tool', row['id']))
        return {'from': 'fictional tool', 'to': 'fictional tool', 'why': 'nothing better can be installed'}

    def specialist(self, row, need):
        self.calls.append(('specialist', row['id']))
        return self.answers.get('specialist')

    def steps(self, org, row, need):
        self.calls.append(('steps', row['id']))
        return self.answers.get('steps', [])


class LoopCase(ProductCase):
    def judged(self, *table, files=MANUAL, coach=None, **options):
        """table: (marker in the manual, verdict arguments); the first one that the text holds wins, else the last."""
        if not hasattr(self, 'chat'):
            self.approved(files, versions={'manual.md': options.pop('texts', versions()), 'notes.md': versions()})
        self.looks, self.coach = [], coach or Coach(self)

        def judge(ws, org, files_, texts, reports, **_):
            self.looks.append(files_['manual'])
            return next((verdict(*args) for marker, *args in table if marker in files_['manual']), verdict(*table[-1][1:]))
        self.options = {'runner': isolated, 'simulated': True, 'judge': judge, 'coach': self.coach}
        return venture.build(self.ws, self.slug, **self.options)

    @property
    def folder(self):
        return venture._dir(self.ws, self.slug) / 'build'

    def results(self):
        return json.loads((self.folder / 'results.json').read_text())

    def manual(self):
        return (self.folder / 'product' / 'manual.md').read_text()

    def fixes(self):
        return [prompt for name, prompt in self.answer.prompts if name == 'manual.md' and 'Problems found in the previous' in prompt]

    def report(self):
        return (venture._dir(self.ws, self.slug) / 'report.html').read_text()


class LoopTests(LoopCase):
    def test_it_improves_by_itself_and_stops_when_it_is_accepted(self):
        out = self.judged(('Draft 1.', True, 4), ('Draft', False, 3))
        self.assertEqual((out['status'], len(self.looks)), ('static-valid', 2), out)
        results = self.results()
        first, second = results['rounds']
        self.assertEqual((first['kept'], second['kept'], second['strategy'], second['corrected']), (True, True, 'correct', ['manual']))
        self.assertEqual(second['causes'][0], {'deficiency': NEED, 'cause': 'author-error', 'employee': 'craft-designer', 'action': 'correct'})
        self.assertEqual((second['verdict'], second['scores'], second['level1'], second['pending_dimensions']),
                         ('sample-passed', {'deliverables': 4}, {'met': 1, 'total': 1, 'pending': 0, 'not_met': 0}, {}))
        self.assertGreater(second['tokens']['input'], 7); self.assertGreaterEqual(second['seconds'], 2)
        done = results['improvement']
        self.assertEqual((done['iterations'], done['max'], done['best'], done['reverted_from'], done['stopped']), (1, 3, 'after-repair', None, 'it was accepted'))
        self.assertEqual((done['initial']['level1']['met'], done['final']['level1']['met'], done['final']['scores']), (0, 1, {'deliverables': 4}))
        self.assertIn(NEED, done['fixed']); self.assertEqual(done['open'], [])
        self.assertIn('Name every part.', self.fixes()[0]); self.assertIn('Draft 1.', self.manual())
        for stage, draft in (('first-pass', 'Draft 0.'), ('after-repair', 'Draft 1.')):
            self.assertIn(draft, (self.folder / 'versions' / stage / 'files' / 'manual.md').read_text())
            self.assertEqual(json.loads((self.folder / 'versions' / stage / 'version.json').read_text())['inspection'], f'{stage}.json')
        for text in ('Quality per iteration', 'What was fixed', NEED):
            self.assertIn(text, self.report())

    def test_without_progress_the_strategy_changes_and_the_request_is_never_the_same(self):
        self.judged(('Draft', False, 3), coach=Coach(self, 'skill-gap'))
        results = self.results()
        self.assertEqual([r['strategy'] for r in results['rounds']], ['first build', 'correct', 'correct again', 'train'])
        self.assertEqual(results['improvement']['stopped'], 'the maximum number of iterations was reached')
        self.assertEqual(results['improvement']['skills_added'], [{'employee': 'craft-designer', 'skill': 'test/parts'}])
        first, second, third = self.fixes()
        self.assertNotEqual(first, second); self.assertNotIn('Name each fictional part', second); self.assertIn('Name each fictional part', third)
        self.assertEqual([c[0] for c in self.coach.calls].count('train'), 1)
        self.assertEqual(results['improvement']['open'], [NEED, 'deliverables 3 of 5, the target is 4'])
        venture.build(self.ws, self.slug, **self.options)  # a skill that the loop added does not undo the approval or the build plan

    def test_a_correction_too_large_for_one_plan_takes_the_files_that_fit(self):
        other = {'id': 'c9', 'file': 'notes.md', 'text': 'The notes agree.', 'verdict': 'fail', 'proof': 'they do not', 'fix': 'Agree.', 'fix_in': 'notes.md'}
        real, sizes = product_build._repair_plan, []

        def small(ws, state, org, files, repairs, *args, **more):
            sizes.append(len(repairs))
            return None if len(repairs) > 1 else real(ws, state, org, files, repairs, *args, **more)
        plain = verdict
        with patch.object(product_build, '_repair_plan', small), patch.object(settings, 'QUALITY_ITERATIONS', 1), \
                patch.dict(globals(), verdict=lambda met, score, **more: plain(met, score, extra=(other,))):
            self.judged(('Draft', False, 3), files=TWO)
        results = self.results()
        self.assertEqual(sizes[:2], [2, 1]); self.assertEqual(len(results['rounds']), 2, results['improvement'])
        self.assertEqual(len(results['rounds'][1]['corrected']), 1); self.assertNotEqual(results['improvement']['stopped'], 'a correction could not be made')

    def test_a_ladder_with_no_untried_rung_stops_and_says_why(self):
        with patch.object(settings, 'QUALITY_ITERATIONS', 9):
            self.judged(('Draft', False, 3))
        done = self.results()['improvement']
        self.assertEqual(([r['strategy'] for r in self.results()['rounds']], done['stopped']),
                         (['first build', 'correct', 'correct again'], 'no untried strategy is left'))
        self.assertEqual([c[0] for c in self.coach.calls].count('specialist'), 1)

    def test_another_employee_takes_the_file_over_as_the_last_rung(self):
        self.judged(('Draft', False, 3), files=TWO)
        results = self.results()
        self.assertEqual([r['strategy'] for r in results['rounds']], ['first build', 'correct', 'correct again', 'takeover'])
        self.assertEqual(results['improvement']['employee_changes'], [{'from': 'craft-designer', 'to': 'craft-writer', 'why': NEED}])
        self.assertEqual({d['id']: d['employee'] for d in results['deliverables']}['manual'], 'craft-writer')

    def test_a_tool_limit_is_asked_to_human_resources_and_recorded(self):
        self.judged(('Draft', False, 3), coach=Coach(self, 'tool-limit'))
        self.assertEqual(self.results()['improvement']['tool_changes'], [{'from': 'fictional tool', 'to': 'fictional tool', 'why': 'nothing better can be installed'}])
        self.assertEqual([r['strategy'] for r in self.results()['rounds']][3], 'tool')

    def test_a_worse_version_is_not_kept_and_the_best_is_delivered(self):
        with patch.object(settings, 'QUALITY_ITERATIONS', 1):
            out = self.judged(('Draft 1.', False, 2), ('Draft', True, 3))
        results = self.results()
        self.assertEqual([r['kept'] for r in results['rounds']], [True, False])
        self.assertEqual((results['improvement']['best'], results['improvement']['reverted_from']), ('first-pass', 'after-repair'))
        self.assertIn('Draft 0.', self.manual()); self.assertEqual((out['status'], results['quality']['level1']['met']), ('below-target', 1))
        self.assertIn('Draft 1.', (self.folder / 'versions' / 'after-repair' / 'files' / 'manual.md').read_text())
        self.assertIn('not kept', self.report())

    def test_a_build_that_was_interrupted_asks_nothing_twice(self):
        self.approved(MANUAL, versions={'manual.md': versions()})
        real, refused = self.answer, []

        def no_quota_once(adapter, ws, prompt, budget):
            if 'Problems found in the previous' in prompt and not refused:
                refused.append(prompt)
                return StrataResult('quota-exhausted')
            return real(adapter, ws, prompt, budget)
        self.chat.side_effect = no_quota_once
        coach = Coach(self, 'skill-gap')
        out = self.judged(('Draft 3.', True, 4), ('Draft', False, 3), coach=coach)
        self.assertEqual(out['status'], 'generation-paused', out)
        out = venture.build(self.ws, self.slug, **self.options)
        self.assertEqual(out['status'], 'static-valid', out)
        self.assertEqual([c[0] for c in coach.calls], ['classify', 'classify', 'classify', 'train'])
        before = (self.chat.call_count, len(self.looks), len(coach.calls))
        venture.build(self.ws, self.slug, **self.options)
        self.assertEqual((self.chat.call_count, len(self.looks), len(coach.calls)), before)

    def test_the_programmer_writes_the_programs_and_the_worker_the_rest_also_in_the_corrections(self):
        asked = []

        def chosen(ws, name=None, role='worker'):
            class Seen(profiles.StrataWorker):
                def chat(self, workspace, prompt, budget, **more):
                    asked.append((role, next((path for path in ('manual.md', 'page.html') if f'"path":"{path}"' in prompt or f'called {path}' in prompt), None), 'Problems found' in prompt))
                    return super().chat(workspace, prompt, budget, **more)
            return Seen()
        self.approved([*MANUAL, ('page', 'web/html-app', 'page.html', 'craft-writer', ['needs'])], versions={'manual.md': versions(), 'page.html': PAGE})
        with patch.object(profiles, 'worker', chosen):
            self.judged(('Draft 1.', True, 4), ('Draft', False, 3))
        self.assertEqual({role for role, *_ in asked}, {'worker', 'coder'}, asked)
        self.assertEqual([role for role, _, repair in asked if repair], ['worker'], asked)  # the manual is a document
        self.assertEqual(sum(role == 'coder' for role, *_ in asked), 1, asked)

    def test_the_founder_may_ask_again_for_a_proof_that_was_tried_before(self):
        rows = [{'key': 'requirement:r1', 'text': NEED, 'file': 'page', 'employee': 'craft-writer', 'request': 'Prove it.', 'requirement': 'r1'}]
        org = {'product': 'x', 'deliverables': [{'id': 'page', 'type': 'web/html-app', 'path': 'page.html', 'employee': 'craft-writer', 'play': [{'id': 'start', 'click': '#go', 'expect': 'changes'}]}]}
        cause = {'requirement:r1': {'cause': 'missing-verification', 'employee': 'craft-writer'}}
        self.assertEqual(product_build._choose_rungs(org, rows, cause, [], 0, True, ())[0][0]['strategy'], 'verify')
        self.approved(MANUAL, versions={'manual.md': versions()})
        coach = Coach(self, steps=[{'id': 'more', 'click': '#go', 'expect': 'changes'}])
        acted = product_build._act(self.ws, self.slug, org, {'causes': [{**rows[0], 'cause': 'missing-verification', 'who': 'craft-writer', 'strategy': 'founder request'}], 'held': {}, 'founder': 1}, {}, {}, coach, {})
        self.assertEqual(acted['checks_added'][0]['steps'], ['more'])

    def test_added_steps_have_room_over_the_plan_and_a_refused_answer_is_told_why(self):
        have = [{'id': f's{n}', 'click': '#go', 'target': '#out', 'property': 'text', 'expect': 'changes'} for n in range(toolchains.MAX_STEPS)]
        self.assertEqual(toolchains.play_problems('web/html-app', have), []); self.assertTrue(toolchains.play_problems('web/html-app', [*have, {**have[0], 'id': 'more'}]))
        answers, prompts = [[{'id': 'more', 'click': '#go', 'reload': True}], [{**have[0], 'id': 'more'}]], []

        def ask(ws, employee, purpose, prompt, **_):
            prompts.append(prompt)
            return json.dumps({'steps': answers[len(prompts) - 1]}), {'metrics': {}}
        got = quality.Coach(self.ws, ask=ask).steps({'product': 'x'}, {'id': 'page', 'path': 'page.html', 'type': 'web/html-app', 'play': have}, NEED)
        self.assertEqual([s['id'] for s in got], ['more'])
        self.assertIn('6 at most', prompts[0]); self.assertIn('Your earlier answer was refused', prompts[1]); self.assertIn('needs id and expect', prompts[1])

    @contextlib.contextmanager
    def updated(self):
        """A newer version of the program, that words its requests in another way."""
        real = product_build._together
        with patch.object(product_build, '_together', lambda *args: [*real(*args), 'A new fictional rule.']):
            yield

    def test_corrections_made_before_an_update_are_kept_and_the_next_one_is_made(self):
        with patch.object(settings, 'QUALITY_ITERATIONS', 1):
            self.judged(('Draft 2.', True, 4), ('Draft', False, 3))
            asked = len(self.fixes())
            with self.updated():
                out = venture.improve(self.ws, self.slug, **self.options)
        self.assertEqual((out['status'], len(self.results()['rounds']), len(self.fixes()) - asked), ('static-valid', 3, 1), out)
        self.assertIn('Draft 2.', self.manual())

    def paused_then_updated(self, *, listed=True, forged=False):
        self.approved(MANUAL, versions={'manual.md': versions()})
        real, refused = self.answer, []

        def no_quota_once(adapter, ws, prompt, budget):
            if 'Problems found in the previous' in prompt and not refused:
                refused.append(prompt)
                return StrataResult('quota-exhausted')
            return real(adapter, ws, prompt, budget)
        self.chat.side_effect = no_quota_once
        self.assertEqual(self.judged(('Draft 1.', True, 4), ('Draft', False, 3))['status'], 'generation-paused')
        if not listed:  # a version that did not note its plans, or a session that wrote this one
            venture.anchor(self.ws, self.slug, lambda record: record.pop('plans', None))
        if forged:
            path = self.folder / 'repair-plan.json'
            plan = json.loads(path.read_text()); plan['tasks'][0]['constraints'].append('FORGED by a session.')
            path.write_text(json.dumps(plan))
        with self.updated():
            out = venture.build(self.ws, self.slug, **self.options)
        self.assertEqual((out['status'], self.results()['improvement']['iterations']), ('static-valid', 1), out)
        self.assertFalse([prompt for _, prompt in self.answer.prompts if 'FORGED' in prompt])

    def test_a_correction_paused_before_an_update_is_followed_as_it_was_sent(self):
        self.paused_then_updated()
        self.assertFalse((self.folder / 'repair-plan-2.json').exists())

    def test_a_paused_correction_that_the_program_does_not_recognise_is_asked_again_by_the_founder(self):
        self.paused_then_updated(listed=False)
        self.assertTrue((self.folder / 'repair-plan-2.json').exists())

    def test_a_forged_correction_is_never_sent_and_does_not_block_the_product(self):
        self.paused_then_updated(listed=False, forged=True)

    def test_a_crash_between_the_training_and_its_record_does_not_undo_the_approval(self):
        class Crashes(Coach):
            def train(self, employee_id, need):
                if any(c[0] == 'train' for c in self.calls):
                    return []
                super().train(employee_id, need)
                raise KeyboardInterrupt
        coach = Crashes(self, 'skill-gap')
        with self.assertRaises(KeyboardInterrupt):
            self.judged(('Draft 3.', True, 4), ('Draft', False, 3), coach=coach)
        self.assertEqual(venture.build(self.ws, self.slug, **self.options)['status'], 'static-valid')
        self.assertEqual(self.results()['improvement']['skills_added'], [{'employee': 'craft-designer', 'skill': 'test/parts'}])

    def test_the_founder_gets_one_more_correction_also_when_no_strategy_was_left(self):
        self.judged(('Draft 3.', True, 4), ('Draft', False, 3))
        self.assertEqual(self.results()['improvement']['stopped'], 'no untried strategy is left')
        out = venture.improve(self.ws, self.slug, **self.options)
        self.assertEqual((out['status'], self.results()['rounds'][-1]['strategy']), ('static-valid', 'founder request'), out)

    def test_a_problem_of_the_report_itself_stays_open_in_the_record(self):
        with patch.object(quality, 'report_problems', return_value=['internal id or raw code: r1']):
            self.judged(('Draft', True, 4))
        self.assertIn('internal id or raw code: r1', self.results()['improvement']['open'])

    def test_zero_iterations_turns_the_loop_off(self):
        with patch.object(settings, 'QUALITY_ITERATIONS', 0):
            out = self.judged(('Draft', False, 3))
        self.assertEqual((out['status'], len(self.looks), self.coach.calls), ('quality-rejected', 1, []))
        self.assertEqual((self.results()['improvement']['iterations'], self.results()['improvement']['stopped']), (0, 'improvement is turned off'))

    def test_a_build_that_passes_first_time_corrects_nothing(self):
        out = self.judged(('Draft', True, 4))
        self.assertEqual((out['status'], out['repair'], self.coach.calls), ('static-valid', None, []))
        self.assertEqual((self.results()['improvement']['iterations'], self.results()['improvement']['stopped']), (0, 'it was accepted'))

    def test_the_founder_still_gets_one_more_iteration_on_request(self):
        with patch.object(settings, 'QUALITY_ITERATIONS', 1):
            self.judged(('Draft 2.', True, 4), ('Draft', False, 3))
            self.assertEqual(len(self.looks), 2)
            out = venture.improve(self.ws, self.slug, **self.options)
        self.assertEqual((out['status'], len(self.looks), self.results()['improvement']['max']), ('static-valid', 3, 2), out)

    def test_the_founder_reverts_to_any_stored_version(self):
        self.judged(('Draft 1.', True, 4), ('Draft', True, 3))
        options = {k: v for k, v in self.options.items() if k != 'simulated'}
        before = self.chat.call_count
        out = venture.revert(self.ws, self.slug, simulated=True, **options)
        self.assertEqual((out['delivered'], [v['stage'] for v in out['versions']]), ('first-pass', ['first-pass', 'after-repair']))
        self.assertEqual(out['versions'][1]['scores'], {'deliverables': 4})
        self.assertIn('Draft 0.', self.manual())
        results = self.results()
        self.assertEqual((results['improvement']['best'], results['quality']['status'], results['improvement']['reverts'][-1]['to']),
                         ('first-pass', 'below-target', 'first-pass'))
        self.assertEqual(venture.load(self.ws, self.slug)['stage'], 'build-below-target')
        venture.revert(self.ws, self.slug, to='after-repair', simulated=True, **options)
        self.assertIn('Draft 1.', self.manual()); self.assertEqual(self.chat.call_count, before)
        with self.assertRaisesRegex(venture.VentureError, 'first-pass, after-repair'):
            venture.revert(self.ws, self.slug, to='after-round-9', simulated=True, **options)
        with patch.dict('os.environ', {'FACTORY_SESSION': self.project.id}), self.assertRaisesRegex(ValueError, 'founder only'):
            venture.revert(self.ws, self.slug, simulated=True, **options)

    def test_revert_is_a_command(self):
        with patch.object(venture, 'cli_workspace', return_value=self.ws), patch.object(venture, 'revert', return_value={'delivered': 'first-pass'}) as called, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(venture.main(['revert', 'some-venture', '--to', 'first-pass']), 0)
        self.assertEqual(called.call_args.kwargs['to'], 'first-pass')

    def test_a_missing_proof_is_added_and_no_file_is_written_again(self):
        step = lambda ident: {'id': ident, 'click': '#go', 'expect': 'changes'}
        page = {**deliverable('page', 'web/html-app', 'kit.html', 'craft-coder', ['needs']), 'play': [step('start')]}
        self.propose(proposal(reuse=['startup-market-analyst'], employees=[employee('craft-coder')],
                              tasks=[task('needs', 'startup-market-analyst')], deliverables=[page]))
        teach(self.project, ['craft-coder'])
        self.answer = worker({'kit.html': [PAGE.replace('</body>', f'<!-- {n} --></body>') for n in range(6)]})
        chat = patch.object(StrataAdapter, '_chat', autospec=True, side_effect=self.answer); self.chat = chat.start(); self.addCleanup(chat.stop)
        venture.run(self.ws, self.slug, simulated=True)
        digest = venture.collect(self.ws, self.slug, simulated=True)['deliverables_sha256']
        venture.approve(self.ws, self.slug, f'APPROVE MVP {self.slug} {digest[:12]}')
        played = []

        def examine(tool, files, plays, out, **_):
            played.append([s['id'] for s in plays['kit.html']])
            return {**toolchains._report('completed'), 'tool': tool, 'version': '1'}
        bad = verdict(False, 3)
        bad['requirements'][0].update(file='kit.html', check='step')
        def judge(*_, **__):
            proven = 'pause' in played[-1]
            said = verdict(proven, 4 if proven else 3)
            said['requirements'][0].update(file='kit.html', check='step', verdict='met' if proven else 'pending')
            return json.loads(json.dumps(said))
        asked = self.chat.call_count
        out = venture.build(self.ws, self.slug, runner=isolated, simulated=True, examine=examine, judge=judge, coach=Coach(self, 'missing-verification', steps=[step('pause')]))
        done = self.results()
        self.assertEqual([(r['strategy'], r['corrected'], r['kept']) for r in done['rounds']], [('first build', [], True), ('verify', [], True)], out)
        self.assertEqual((self.chat.call_count - asked, len(played), done['improvement']['iterations'], done['improvement']['stopped']), (1, 2, 1, 'it was accepted'))
        before = self.chat.call_count
        venture.build(self.ws, self.slug, runner=isolated, simulated=True, examine=examine, judge=judge, coach=Coach(self, 'missing-verification', steps=[step('pause')]))
        self.assertEqual((self.chat.call_count, len(played)), (before, 2))  # and asking again repeats nothing

    PAIR = {'product': 'x', 'deliverables': [
        {'id': 'page', 'type': 'web/html-app', 'path': 'page.html', 'employee': 'craft-writer', 'play': [{'id': 'start', 'click': '#go', 'expect': 'changes'}]},
        {'id': 'guide', 'type': 'doc/markdown', 'path': 'guide.md', 'employee': 'craft-writer'}]}

    def missing(self, number, strategy='founder request'):
        return {'key': f'requirement:r{number}', 'text': f'Need {number}.', 'file': 'page', 'employee': 'craft-writer', 'request': f'Prove {number}.', 'requirement': f'r{number}',
                'cause': 'missing-verification', 'who': 'craft-writer', 'strategy': strategy}

    def test_a_proof_that_nobody_could_write_does_not_rewrite_the_file_of_the_others(self):
        self.approved(MANUAL, versions={'manual.md': versions()})
        coach, answers = Coach(self), [[], [{'id': 'more', 'click': '#go', 'expect': 'changes'}]]
        coach.steps = lambda org, row, need: answers.pop(0)
        decision = {'causes': [self.missing(1), self.missing(2)], 'held': {}, 'founder': 1}
        acted = product_build._act(self.ws, self.slug, self.PAIR, decision, {}, {'page': ['A wish.']}, coach, {})
        self.assertEqual((acted['requests'], [s['id'] for s in acted['steps']['page']], decision['causes'][0]['failed']), ({}, ['more'], 'no step could show it yet'))
        coach.steps = lambda *_: []  # nothing could be proven at all: then the file is asked for, and it is told what does not change with it
        acted = product_build._act(self.ws, self.slug, self.PAIR, {'causes': [self.missing(1)], 'held': {}, 'founder': 1}, {}, {'page': ['A wish.']}, coach, {})
        self.assertIn('Only page.html changes now and guide.md stays as it is', acted['requests']['page'][-1])

    def test_a_request_that_names_a_document_corrects_the_document_in_the_same_iteration(self):
        self.approved(MANUAL, versions={'manual.md': versions()})
        item = {**self.missing(1), 'cause': 'author-error', 'strategy': 'correct', 'request': 'Give it something of its own.'}
        wish = 'Remove the timetable from the summary and change what guide.md says about it.'
        def act(org, wishes):
            return product_build._act(self.ws, self.slug, org, {'causes': [dict(item)], 'held': {}, 'founder': 1}, {}, wishes, Coach(self), {})['requests']
        asked = act(self.PAIR, {'page': [wish], 'guide': ['Shorter sentences.']})
        self.assertEqual(sorted(asked), ['guide', 'page'])
        self.assertIn(wish, asked['guide'][0]); self.assertIn('page.html is corrected at the same time', asked['guide'][0]); self.assertIn('Shorter sentences.', asked['guide'])
        self.assertFalse([text for texts in asked.values() for text in texts if 'stays as it is' in text])
        self.assertEqual(sorted(act(self.PAIR, {'page': ['A wish about another-guide.md, docs/guide.md and guide.md.bak.']})), ['page'])
        code = {**self.PAIR, 'deliverables': [self.PAIR['deliverables'][0], {**self.PAIR['deliverables'][1], 'type': 'service/python-app', 'path': 'app.py'}]}
        self.assertEqual(sorted(act(code, {'page': ['Agree with app.py.']})), ['page'])  # a program that works is not written again because of a mention

    def test_named_documents_do_not_depend_on_the_order_of_the_plan(self):
        self.approved(MANUAL, versions={'manual.md': versions()})
        item = {**self.missing(1), 'cause': 'author-error', 'strategy': 'correct', 'request': 'Give it something of its own.'}
        page, guide = self.PAIR['deliverables']
        notes = {**guide, 'id': 'notes', 'path': 'notes.md'}
        def act(rows, wishes):
            org = {**self.PAIR, 'deliverables': rows}
            return product_build._act(self.ws, self.slug, org, {'causes': [dict(item)], 'held': {}, 'founder': 1}, {}, wishes, Coach(self), {})['requests']
        both, chain = 'Change what guide.md and notes.md say.', 'Agree with notes.md.'
        for rows in ([page, guide, notes], [page, notes, guide], [notes, guide, page]):
            asked = act(rows, {'page': [both]})
            self.assertEqual([[both in text for text in asked[i]] for i in ('guide', 'notes')], [[True], [True]])  # once each, never a copy of a copy
            asked = act(rows, {'page': ['Change guide.md.'], 'guide': [chain]})
            self.assertEqual(sorted(asked), ['guide', 'notes', 'page'])
            self.assertIn('guide.md is corrected at the same time', asked['notes'][0]); self.assertIn(chain, asked['guide'])

    def test_steps_that_never_met_the_version_that_was_kept_are_tried_before_asking_for_more(self):
        step = {'id': 'more', 'click': '#go', 'expect': 'changes'}
        decisions = [{'causes': [self.missing(1)], 'acted': {'steps': {'page': [step]}, 'checks_added': [{'file': 'page.html', 'requirement': 'r1', 'steps': ['more']}]}}]
        digest = venture._digest(_encode({'page': [step]}))
        self.assertEqual([product_build._tried(decisions, {'checked_by': text}) for text in ('v opened:True', f'v opened:True steps:{digest}')], [0, 1])
        chosen, _ = product_build._choose_rungs(self.PAIR, [self.missing(1)], {'requirement:r1': {'cause': 'author-error', 'employee': 'craft-writer'}}, decisions, 0, False, (), {'r1'})
        self.approved(MANUAL, versions={'manual.md': versions()})
        coach = Coach(self)
        acted = product_build._act(self.ws, self.slug, self.PAIR, {'causes': chosen, 'untried': ['r1'], 'held': {}, 'founder': 0}, {}, {}, coach, {})
        self.assertEqual((acted['requests'], acted['steps'], coach.calls, chosen[0]['proof']), ({}, {}, [], True))

    def test_a_large_worker_reads_every_request_and_a_small_one_the_start_of_each(self):
        self.approved(MANUAL, versions={'manual.md': versions()})
        state, org = venture.load(self.ws, self.slug), organization.load(self.ws, self.slug)
        asked = '\n'.join([f'Request {n}: ' + 'very long words ' * 25 for n in range(6)] + ['originality 2 of 5: give it something of its own.'])
        for beside in (True, False):
            plan = product_build._repair_plan(self.ws, state, org, {'manual': DOC}, {'manual': asked}, beside=beside)
            told = plan['artifacts']['x1']
            self.assertLessEqual(len(told['text']), 1_000)
            for text in (told['text'], *([told['full']] if beside else [])):
                self.assertIn('give it something of its own', text)
                self.assertTrue(all(f'Request {n}' in text for n in range(6)), text)
            self.assertEqual('full' in told, beside)

    def test_a_new_step_that_was_wrong_is_corrected_before_anybody_judges_it(self):
        step = lambda ident: {'id': ident, 'click': '#go', 'expect': 'changes'}
        page = {**deliverable('page', 'web/html-app', 'kit.html', 'craft-coder', ['needs']), 'play': [step('start')]}
        self.propose(proposal(reuse=['startup-market-analyst'], employees=[employee('craft-coder')],
                              tasks=[task('needs', 'startup-market-analyst')], deliverables=[page]))
        teach(self.project, ['craft-coder'])
        self.answer = worker({'kit.html': [PAGE.replace('</body>', f'<!-- {n} --></body>') for n in range(6)]})
        chat = patch.object(StrataAdapter, '_chat', autospec=True, side_effect=self.answer); self.chat = chat.start(); self.addCleanup(chat.stop)
        venture.run(self.ws, self.slug, simulated=True)
        digest = venture.collect(self.ws, self.slug, simulated=True)['deliverables_sha256']
        venture.approve(self.ws, self.slug, f'APPROVE MVP {self.slug} {digest[:12]}')
        looks, judged, mended = [], [], []

        def examine(tool, files, plays, out, **_):
            looks.append([s['id'] for s in plays['kit.html']])
            return {**toolchains._report('completed'), 'tool': tool, 'version': '1',
                    'steps': [{'id': s['id'], 'passed': s['id'] != 'two-seats', 'detail': f'{s["id"]} saw one seat'} for s in plays['kit.html']]}

        def judge(*_, **__):
            judged.append(looks[-1])
            proven = 'one-seat' in looks[-1]
            said = verdict(proven, 4 if proven else 3)
            said['requirements'][0].update(file='kit.html', check='step', verdict='met' if proven else 'pending')
            return json.loads(json.dumps(said))
        coach = Coach(self, 'missing-verification', steps=[step('two-seats')])

        def mend(org, row, new, needs, seen):
            mended.append(([s['id'] for s in row['play']], [s['id'] for s in new], needs, seen))
            return [step('one-seat')]
        coach.mend = mend
        options = {'runner': isolated, 'simulated': True, 'examine': examine, 'judge': judge, 'coach': coach}
        venture.build(self.ws, self.slug, **options)
        self.assertEqual(judged, [['start'], ['start', 'one-seat']])  # the wrong one was never judged
        self.assertEqual(mended[0][:3], (['start'], ['two-seats'], [NEED])); self.assertIn('two-seats: failed: two-seats saw one seat', mended[0][3])
        self.assertEqual((self.results()['improvement']['stopped'], self.results()['rounds'][-1]['corrected']), ('it was accepted', []))
        venture.build(self.ws, self.slug, **options)
        self.assertEqual((len(judged), len(mended)), (2, 1))  # and asking again repeats nothing

    def test_what_a_document_promises_is_proven_in_the_page(self):
        play = [{'id': 'start', 'click': '#go', 'expect': 'changes'}]
        org = {'product': 'x', 'deliverables': [{'id': 'guide', 'type': 'doc/markdown', 'path': 'guide.md', 'employee': 'craft-writer'},
                                                {'id': 'page', 'type': 'web/html-app', 'path': 'page.html', 'employee': 'craft-writer', 'play': play}]}
        row = {'key': 'requirement:r1', 'text': NEED, 'file': 'guide', 'employee': 'craft-writer', 'request': 'Prove it.', 'requirement': 'r1'}
        chosen = product_build._choose_rungs(org, [row], {row['key']: {'cause': 'missing-verification', 'employee': 'craft-writer'}}, [], 0, True, ())[0]
        self.approved(MANUAL, versions={'manual.md': versions()})
        acted = product_build._act(self.ws, self.slug, org, {'causes': chosen, 'held': {}, 'founder': 0}, {}, {}, Coach(self, steps=[{'id': 'more', 'click': '#go', 'expect': 'changes'}]), {})
        self.assertEqual((acted['checks_added'][0]['file'], acted['requests']), ('page.html', {}))

    def test_the_step_writer_adds_checks_and_never_changes_the_existing_ones(self):
        step = lambda ident: {'id': ident, 'click': '#go', 'expect': 'changes'}
        page = {**deliverable('page', 'web/html-app', 'kit.html', 'craft-coder', ['needs']), 'play': [step('start')]}
        self.propose(proposal(reuse=['startup-market-analyst'], employees=[employee('craft-coder')],
                              tasks=[task('needs', 'startup-market-analyst')], deliverables=[page]))
        teach(self.project, ['craft-coder'])
        self.answer = worker({'kit.html': [PAGE.replace('</body>', f'<!-- {n} --></body>') for n in range(6)]})
        chat = patch.object(StrataAdapter, '_chat', autospec=True, side_effect=self.answer); self.chat = chat.start(); self.addCleanup(chat.stop)
        venture.run(self.ws, self.slug, simulated=True)
        digest = venture.collect(self.ws, self.slug, simulated=True)['deliverables_sha256']
        venture.approve(self.ws, self.slug, f'APPROVE MVP {self.slug} {digest[:12]}')
        played = []

        def examine(tool, files, plays, out, **_):
            played.append([s['id'] for s in plays['kit.html']])
            return {**toolchains._report('completed'), 'tool': tool, 'version': '1'}
        bad = verdict(False, 3)
        bad['requirements'][0].update(file='kit.html', check='step')
        coach = Coach(self, 'missing-verification', steps=[step('pause'), step('start')])
        venture.build(self.ws, self.slug, runner=isolated, simulated=True, examine=examine, judge=lambda *_, **__: json.loads(json.dumps(bad)), coach=coach)
        self.assertEqual((played[0], played[1], played[-1]), (['start'], ['start', 'pause'], ['start', 'pause']))  # the proof comes first, not a new version
        self.assertEqual(self.results()['improvement']['checks_added'], [{'file': 'kit.html', 'requirement': 'r1', 'steps': ['pause'], 'by': 'quality-functional'}])
        self.assertEqual([s['id'] for s in organization.load(self.ws, self.slug)['deliverables'][0]['play']], ['start'])

    def test_a_spanish_report_of_the_iterations_has_no_english_of_the_program(self):
        self.judged(('Draft', False, 3), coach=Coach(self, 'skill-gap'))
        state = venture.load(self.ws, self.slug)
        with patch.object(organization, 'load', lambda ws, slug, real=organization.load: {**real(ws, slug), 'language': 'Spanish'}):
            venture._write_report(self.ws, self.slug, state)
        self.assertIn('Calidad por iteración', self.report())
        self.assertEqual(quality.report_problems(self.report(), 'es'), [])
        for text in ('rewrite', 'no untried', 'What was fixed', 'Still open'):
            self.assertNotIn(f'>{text}', self.report())


def session():
    """A Director session: it may run a build and write anywhere in the project, never in the founder folder."""
    return patch.dict('os.environ', {'FACTORY_SESSION': 'fictional'})


class BoundaryTests(LoopCase):
    """What a session writes in the project never approves, widens what was approved or passes for an acceptance."""
    def write(self, name, value):
        path = self.folder / name; path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            path.chmod(0o644)
        path.write_text(json.dumps(value))

    def state(self):
        return venture.load(self.ws, self.slug)

    def approval_holds(self):
        venture.require_build_approval(self.ws, self.slug, f'b-{self.slug}')

    def test_a_forged_iteration_record_gives_nobody_a_file_and_puts_no_text_in_a_prompt(self):
        self.approved(MANUAL, versions={'manual.md': versions()})
        step = {'number': 1, 'base': 'first-pass', 'limit': 3, 'held': {}, 'causes': [
            {'key': 'k', 'text': 't', 'cause': 'author-error', 'who': 'software-architect', 'strategy': 'correct'}],
            'acted': {'requests': {'manual': ['SESSION-REQUEST']}, 'owners': {'manual': 'software-architect'},
                      'methods': {'manual': ['UNAPPROVED-METHOD', 'UNAPPROVED-METHOD']}, 'rewrite': [], 'steps': {'manual': [{'bad': 1}]}}}
        self.write('iteration-1.json', step)
        self.judged(('Draft 1.', True, 4), ('Draft', False, 3))
        said = ' '.join(self.fixes())
        self.assertNotIn('SESSION-REQUEST', said); self.assertNotIn('UNAPPROVED-METHOD', said)
        self.assertEqual(self.results()['deliverables'][0]['employee'], 'craft-designer')

    def test_a_session_build_takes_no_rung_that_widens_the_approval_and_the_founder_does(self):
        with session():
            self.judged(('Draft 3.', True, 4), ('Draft', False, 3), coach=Coach(self, 'skill-gap'))
        done = self.results()['improvement']
        self.assertEqual((done['stopped'], done['skills_added'], [c[0] for c in self.coach.calls if c[0] == 'train']),
                         ('the next strategy needs you: build or improve from your own terminal', [], []))
        self.assertEqual(venture.build(self.ws, self.slug, **self.options)['status'], 'static-valid')
        self.assertEqual(self.results()['improvement']['skills_added'], [{'employee': 'craft-designer', 'skill': 'test/parts'}])
        self.approval_holds()

    def test_a_session_build_is_not_accepted_until_a_build_of_the_founder_judges_it_again(self):
        with session():
            out = self.judged(('Draft', True, 4))
        self.assertNotIn('accepted', self.state()['build']); self.assertIn('only a build from your own terminal', out['summary'])
        venture.build(self.ws, self.slug, **self.options)
        self.assertTrue(self.state()['build']['accepted']); self.assertEqual(len(self.looks), 2)

    def test_a_forged_inspection_is_not_an_acceptance(self):
        with session():
            self.judged(('Draft', False, 2))
        forged = json.loads((self.folder / 'first-pass.json').read_text())
        forged['verdict'], forged['repairs'] = verdict(True, 5), {}
        self.write('first-pass.json', forged)
        out = venture.build(self.ws, self.slug, **self.options)
        self.assertNotIn('accepted', self.state()['build']); self.assertNotEqual(self.results()['quality']['status'], 'sample-passed', out)

    def test_the_founder_build_corrects_nothing_from_an_inspection_that_a_session_wrote(self):
        with session(), patch.object(settings, 'QUALITY_ITERATIONS', 0):
            self.judged(('Draft 1.', True, 4), ('Draft', False, 3))
        forged = json.loads((self.folder / 'first-pass.json').read_text())
        forged['verdict']['requirements'][0]['fix'] = 'SESSION-REQUEST'
        self.write('first-pass.json', forged)
        self.assertEqual(venture.build(self.ws, self.slug, **self.options)['status'], 'static-valid')
        self.assertNotIn('SESSION-REQUEST', ' '.join(self.fixes()))

    def test_a_forged_chosen_version_is_never_delivered(self):
        self.judged(('Draft', False, 2))
        row = {'state': 'generated', 'level': 'static-valid', 'problems': [], 'evidence': []}
        self.write('evil.json', {'runs': {}, 'opened': {}, 'repairs': {}, 'rows': {'manual': row}, 'verdict': verdict(True, 5),
                                 'artifact': quality.assessment.artifact_hash({'manual.md': 'NEVER INSPECTED CONTENT\n'})})
        self.write('versions/evil/version.json', {'stage': 'evil', 'raw': {'manual': 'NEVER INSPECTED CONTENT\n'}})
        self.write('chosen.json', {'stage': 'evil', 'rounds': 1, 'log': []})
        venture.build(self.ws, self.slug, **self.options)
        self.assertNotIn('NEVER INSPECTED', self.manual()); self.assertNotIn('accepted', self.state()['build'])

    def test_revert_refuses_a_version_whose_files_are_not_the_inspected_ones(self):
        with patch.object(settings, 'QUALITY_ITERATIONS', 1):
            self.judged(('Draft 1.', True, 4), ('Draft', False, 3))
        version = json.loads((self.folder / 'versions' / 'first-pass' / 'version.json').read_text())
        self.write('versions/first-pass/version.json', {**version, 'raw': {'manual': 'TAMPERED\n'}})
        options = {k: v for k, v in self.options.items() if k != 'simulated'}
        with self.assertRaisesRegex(venture.VentureError, 'no version first-pass'):
            venture.revert(self.ws, self.slug, to='first-pass', simulated=True, **options)
        self.assertNotIn('TAMPERED', self.manual())

    def test_a_forged_record_of_a_new_skill_does_not_revive_a_stale_approval(self):
        self.approved(MANUAL, versions={'manual.md': versions()})
        teach(self.project, ['craft-designer'], 'test/parts', METHOD)
        with self.assertRaisesRegex(venture.VentureError, 'approval does not match'):
            self.approval_holds()
        self.write('iteration-9.json', {'acted': {'skills_added': [{'employee': 'craft-designer', 'skill': 'test/parts'}]}})
        with self.assertRaisesRegex(venture.VentureError, 'approval does not match'):
            self.approval_holds()

    def approved_with_requirements(self):
        real = self.propose
        reply = {'requirements': [{'text': 'The kit shows how tides work.', 'source': 'how tides work', 'origin': 'founder', 'check': 'read'}]}

        def propose(raw=None):
            out = real(raw)
            quality.derive(self.ws, self.slug, ask=lambda *_, **__: (json.dumps(reply), {}))
            return out
        self.propose = propose
        self.approved(MANUAL, versions={'manual.md': versions()})
        return venture._dir(self.ws, self.slug) / 'quality' / 'requirements.json'

    def test_the_approval_binds_the_requirements(self):
        path = self.approved_with_requirements()
        self.approval_holds()
        stored = json.loads(path.read_text())
        rows = [{**stored['requirements'][0], 'text': 'A file exists.'}]
        path.write_text(json.dumps({**stored, 'requirements': rows, 'digest': sha256(_encode(rows)).hexdigest()}))
        with self.assertRaisesRegex(venture.VentureError, 'venture reopen'):
            self.approval_holds()
        path.unlink()
        with self.assertRaisesRegex(venture.VentureError, 'venture reopen'):
            self.approval_holds()

    def test_requirements_that_the_approval_never_covered_count_only_when_the_founder_builds(self):
        self.approved(MANUAL, versions={'manual.md': versions()})
        rows = [{'id': 'r1', 'text': 'A file exists.', 'source': '', 'origin': 'practice', 'check': 'read'}]
        path = venture._dir(self.ws, self.slug) / 'quality' / 'requirements.json'; path.parent.mkdir()
        path.write_text(json.dumps({'version': 1, 'slug': self.slug, 'requirements': rows, 'digest': sha256(_encode(rows)).hexdigest()}))
        self.assertIsNone(venture.bound_requirements(self.ws, self.slug))
        reply = {'requirements': [{'text': 'The kit shows how tides work.', 'source': 'how tides work', 'origin': 'founder', 'check': 'read'}]}
        with patch.object(consult, 'ask', lambda *_, **__: (json.dumps(reply), {})), patch.object(product_build, 'prepare', return_value={}), \
                patch.object(product_build, 'produce', return_value={}), patch.object(organization, 'tool_gaps', return_value=[]):
            product_build.run(self.ws, self.slug, runner=isolated)
        self.assertEqual([r['text'] for r in venture.bound_requirements(self.ws, self.slug)], ['The kit shows how tides work.'])
        self.assertTrue(venture.anchored(self.ws, self.slug)['after_approval'])


def two_skills(case, employee_id='craft-designer'):
    for skill, title in (('test/method', 'first'), ('test/second', 'second')):
        teach(case.project, [employee_id], skill, f'---\nname: {title}\ndescription: {title}\n---\n# {title}\n\n- Fictional {title} rule.\n')


def skills_of(case, employee_id='craft-designer'):
    return next(p['skills'] for p in project_skills.load(case.project)['employees'] if p['id'] == employee_id)


def reorder(case, first, employee_id='craft-designer'):
    """What Human Resources does when it gives somebody a skill: it goes first, also when they already had it."""
    data = project_skills.load(case.project)
    person = next(p for p in data['employees'] if p['id'] == employee_id)
    person['skills'] = [first, *(s for s in person['skills'] if s != first)]
    project_skills._commit(case.project, data, 'fictional training')


class TrainingKeepsTheApprovalTests(LoopCase):
    def approved_with_two_skills(self):
        real = venture.run

        def run(ws, slug, **options):
            two_skills(self)
            return real(ws, slug, **options)
        with patch.object(venture, 'run', run):
            self.approved(MANUAL, versions={'manual.md': versions()})

    def trained(self, train):
        self.approved_with_two_skills()
        before = skills_of(self)

        class Trainer(Coach):
            def train(self, employee_id, need):
                self.calls.append(('train', employee_id))
                return train(employee_id) or []
        out = self.judged(('Draft 3.', True, 4), ('Draft', False, 3), coach=Trainer(self, 'skill-gap'))
        self.assertEqual(out['status'], 'static-valid', out)
        venture.require_build_approval(self.ws, self.slug, f'b-{self.slug}')
        venture.build(self.ws, self.slug, **self.options)  # and the build plan is still the one that was sent
        return before

    def test_a_training_that_only_reorders_what_was_held_changes_nothing(self):
        before = self.trained(lambda who: reorder(self, 'test/second'))
        self.assertEqual(skills_of(self), before)
        self.assertEqual(self.results()['improvement']['skills_added'], [])

    def test_a_new_skill_goes_after_the_approved_ones(self):
        def train(who):
            teach(self.project, [who], 'test/parts', METHOD)
            reorder(self, 'test/parts')
        before = self.trained(train)
        self.assertEqual(skills_of(self), [*before, 'test/parts'])
        self.assertEqual(self.results()['improvement']['skills_added'], [{'employee': 'craft-designer', 'skill': 'test/parts'}])

    def test_a_held_skill_that_a_training_rewrites_is_put_back(self):
        text = '---\nname: own\ndescription: fictional\n---\n# Own\n\n- Keep the fictional text number {}.\n'
        real = venture.run

        def run(ws, slug, **options):
            two_skills(self)
            skill_acquisition.author(self.project, 'own', text.format(1), 'craft-designer')
            return real(ws, slug, **options)
        with patch.object(venture, 'run', run):
            self.approved(MANUAL, versions={'manual.md': versions()})
        pinned = project_skills.load(self.project)['skills']['own']['sha256']

        class Trainer(Coach):
            def train(coach, employee_id, need):
                skill_acquisition.author(self.project, 'own', text.format(2), employee_id)
                return []
        out = self.judged(('Draft 3.', True, 4), ('Draft', False, 3), coach=Trainer(self, 'skill-gap'))
        self.assertEqual((out['status'], project_skills.load(self.project)['skills']['own']['sha256']), ('static-valid', pinned), out)
        venture.require_build_approval(self.ws, self.slug, f'b-{self.slug}')

    def test_a_finished_build_is_followed_as_it_was_sent_after_a_new_approval(self):
        self.approved_with_two_skills()
        self.judged(('Draft', True, 4))
        sent = (self.folder / 'plan.json').read_text()
        reorder(self, 'test/second')
        digest = venture.collect(self.ws, self.slug, simulated=True)['deliverables_sha256']
        venture.approve(self.ws, self.slug, f'APPROVE MVP {self.slug} {digest[:12]}')
        self.assertEqual(venture.build(self.ws, self.slug, **self.options)['status'], 'static-valid')
        self.assertEqual((self.folder / 'plan.json').read_text(), sent)

    def test_a_plan_made_when_skill_texts_were_not_shared_is_still_recognised(self):
        real = venture.run

        def run(ws, slug, **options):
            for n in (1, 2):
                teach(self.project, ['craft-designer'], f'test/long{n}', f'---\nname: long{n}\ndescription: long\n---\n# L{n}\n\n' + f'- Fictional rule {n}.\n' * 2_000)
            return real(ws, slug, **options)
        with patch.object(venture, 'run', run):
            self.approved(MANUAL, versions={'manual.md': versions()})
        org = organization.load(self.ws, self.slug)
        with patch.object(organization, '_shared', lambda parts, room: parts):
            old = product_build._build_plan(self.ws, self.slug, org, True)
        self.assertNotEqual(old, product_build._build_plan(self.ws, self.slug, org, True))
        venture._write(self.folder / 'plan.json', _encode(old))
        self.assertEqual(product_build.prepare(self.ws, self.slug, simulated=True), old)

    def test_a_correction_that_cannot_be_written_says_which_file_and_why(self):
        with patch.object(product_build, '_repair_plan', return_value=None):
            self.judged(('Draft', False, 3))
        done = self.results()['improvement']
        self.assertEqual((done['stopped'], done['not_written']), ('a correction could not be made', [
            {'file': 'manual.md', 'why': 'its correction does not fit what one plan can carry'}]))
        self.assertIn('manual.md', self.report())


class ReadSkillsTests(unittest.TestCase):
    def test_a_receipt_lists_only_the_skills_whose_text_was_read_and_says_what_was_cut(self):
        whole = '\n\n'.join(f'Method reference from skill {n} 1, not evidence:\n' + n * 40 for n in ('a', 'b', 'c'))
        rows = [[n, '1', 'sha'] for n in ('a', 'b', 'c')]
        self.assertEqual(organization.read_by(rows, whole[:whole.index('bbbb') + 4], whole), [['a', '1', 'sha'], ['b', '1', 'sha', 'cut']])
        self.assertEqual(organization.read_by(rows, whole, whole), rows)
        self.assertEqual(organization.read_by(rows, 'nothing', whole), [])


class FounderDecisionTests(LoopCase):
    """The quality department accepts, rejects or leaves a prototype; only the founder decides about a prototype."""
    def prototype(self, **options):
        with patch.object(settings, 'QUALITY_ITERATIONS', 0):
            return self.judged(('Draft', True, 3), texts=versions(30), **options)

    def state(self):
        return venture.load(self.ws, self.slug)

    def test_a_prototype_is_said_to_wait_for_the_founder_with_what_is_below_the_target(self):
        out = self.prototype()
        self.assertEqual((out['status'], out['decision']['ready']), ('below-target', 'prototype'))
        self.assertEqual(out['decision']['below_target'], [{'dimension': 'deliverables', 'score': 3, 'target': 4, 'why': 'fictional'}])
        self.assertIn('prototype ready for your decision', out['summary']); self.assertIn('Quality of deliverables', out['summary'])
        for command in (' accept ', ' improve '):
            self.assertIn(command, out['next']); self.assertIn(command, self.report())
        self.assertIn('Prototype ready for your decision', self.report()); self.assertNotIn('accepted', self.state()['build'])

    def test_the_founder_accepts_a_prototype_and_the_verdict_stays(self):
        self.prototype()
        printed = io.StringIO()
        with patch.object(venture, 'cli_workspace', return_value=self.ws), patch('aifactory.projects.require_terminal') as terminal, \
                contextlib.redirect_stdout(printed):
            self.assertEqual(venture.main(['accept', self.slug, '--note', 'Good enough to show.']), 0)
        terminal.assert_called_once()
        record = self.state()['founder_acceptance']
        self.assertEqual((record['as'], record['note'], list(record['open'])), ('prototype', 'Good enough to show.', ['deliverables']))
        self.assertEqual(record['artifact'], self.results()['artifact']); self.assertTrue(record['at'])
        self.assertEqual(json.loads(printed.getvalue())['founder_acceptance'], record)
        self.assertEqual(venture.anchored(self.ws, self.slug)['acceptance'], record)
        results = self.results()
        self.assertEqual((results['quality']['status'], results['status'], results['improvement']['founder_acceptance']), ('below-target', 'below-target', record))
        for text in ('professional target not reached', 'You accepted this version as a prototype', 'Good enough to show.'):
            self.assertIn(text, self.report())
        venture.build(self.ws, self.slug, **self.options)  # the same files: the decision stands
        self.assertNotIn('ended', self.results()['improvement']['founder_acceptance'])

    def refused(self, said, **options):
        with self.assertRaisesRegex(ValueError, said):
            venture.accept(self.ws, self.slug, **options)
        self.assertNotIn('founder_acceptance', self.state())

    def last_section(self):
        return self.report().rpartition('<section id=')[2]

    def three_options(self, out):
        for text in ('accept it as it is', 'improve it once more', 'or stop'):
            self.assertIn(text, out['next']); self.assertIn(text, self.last_section())
        for command in (' accept ', ' improve '):
            self.assertIn(command, out['next']); self.assertIn(command, self.last_section())

    def test_every_judged_build_ends_with_the_same_three_options(self):
        for marker in ((True, 4), (True, 3), (False, 2)):
            with self.subTest(marker=marker):
                if hasattr(self, 'chat'):
                    self.doCleanups(); self.__dict__.pop('chat'); self.setUp()
                self.three_options(self.judged(('Draft', *marker)))

    def test_a_spanish_report_of_the_founders_decision_has_no_english_of_the_program(self):
        self.judged(('Draft', False, 2))
        venture.accept(self.ws, self.slug, note='Lo quiero enseñar así.')
        state = venture.load(self.ws, self.slug)
        with patch.object(organization, 'load', lambda ws, slug, real=organization.load: {**real(ws, slug), 'language': 'Spanish'}):
            venture._write_report(self.ws, self.slug, state)
            prototype = self.report()
        self.assertIn('Tu decisión', prototype); self.assertIn('La conservas aunque', prototype)
        self.assertEqual(quality.report_problems(prototype, 'es'), [])

    def test_the_founder_may_also_accept_what_the_department_accepted(self):
        self.judged(('Draft', True, 4))
        record = venture.accept(self.ws, self.slug)['founder_acceptance']
        self.assertEqual((record['as'], record['verdict'], record['open']), ('accepted', 'sample-passed', {}))
        self.assertIn('the quality department had accepted it too', self.report())

    def test_a_build_that_is_not_ready_is_kept_only_with_a_note_and_never_reads_as_accepted(self):
        self.judged(('Draft', False, 2))
        results = self.results()
        results['status'] = results['quality']['status'] = 'sample-passed'  # what a session writes there changes nothing
        (self.folder / 'results.json').write_text(json.dumps(results))
        self.refused('--note')
        record = venture.accept(self.ws, self.slug, note='I want to show it as it is.')['founder_acceptance']
        self.assertEqual((record['as'], record['verdict'], record['unmet'], record['below_floor']), ('kept', 'revise', [NEED], ['deliverables']))
        state = self.state()
        self.assertIn('kept by the founder although the quality department did not consider it ready', state['build']['summary'])
        self.assertNotIn('accepted', state['build']); self.assertEqual(state['stage'], 'build-failed')
        for text in ('Kept by the founder although the quality department did not consider it ready', NEED, 'I want to show it as it is.'):
            self.assertIn(text, self.report())

    def test_a_build_that_nobody_judged_or_whose_files_fail_their_checks_cannot_be_accepted(self):
        self.approved(MANUAL, versions={'manual.md': ['Too short.'] * 4})
        venture.build(self.ws, self.slug, runner=isolated, simulated=True)
        self.refused('cannot be accepted', note='anyway')
        self.assertNotIn('accept it as it is', venture.next_step(self.ws, self.state()))

    def test_a_session_judgement_has_to_be_confirmed_before_it_can_be_accepted(self):
        with session():
            self.judged(('Draft', True, 3))
        self.refused('confirm', note='x')

    def test_an_accepted_product_without_suggestions_has_nothing_to_improve(self):
        self.judged(('Draft', True, 4))
        with self.assertRaisesRegex(venture.VentureError, 'nothing to improve'):
            venture.improve(self.ws, self.slug, **self.options)

    def test_the_reviewers_suggestions_are_the_next_iteration_of_an_accepted_product(self):
        self.approved(MANUAL, versions={'manual.md': versions()})
        def judge(*_, **__):
            return {**verdict(True, 4), 'problems': [{'file': 'manual.md', 'fix': 'Add an index.'}]}
        self.looks, self.options = [], {'runner': isolated, 'simulated': True, 'judge': judge, 'coach': Coach(self)}
        venture.build(self.ws, self.slug, **self.options)
        venture.improve(self.ws, self.slug, **self.options)
        self.assertEqual(self.results()['improvement']['iterations'], 1)
        self.assertIn('Add an index.', self.fixes()[0])

    def test_only_the_founder_and_only_the_delivered_files_are_accepted(self):
        self.prototype()
        with session():
            self.refused('founder only')
        product = self.folder / 'product' / 'manual.md'
        product.chmod(0o644); product.write_text('Something else\n')
        self.refused('not the ones that were judged')

    def test_improving_has_no_lifetime_limit_and_each_call_runs_one_more_iteration(self):
        self.prototype()
        venture.accept(self.ws, self.slug)
        for call in range(1, 7):
            out = venture.improve(self.ws, self.slug, **self.options)
            self.assertEqual((out['status'], self.results()['improvement']['iterations']), ('below-target', call))
        done = self.results()['improvement']
        self.assertEqual(len(self.results()['rounds']), 7)
        self.assertIn('ended', done['founder_acceptance']); self.assertIn('founder_acceptance', self.state())
        self.assertNotIn('founder_accepted', self.state()['build']); self.assertIn('no longer applies', self.report())
        with patch.object(settings, 'QUALITY_PER_IMPROVE', 2):
            venture.improve(self.ws, self.slug, **self.options)
        self.assertEqual(self.results()['improvement']['iterations'], 8)

    def test_improving_also_works_when_the_build_is_not_ready(self):
        with patch.object(settings, 'QUALITY_ITERATIONS', 0):
            self.judged(('Draft', False, 3))
        self.assertEqual(venture.improve(self.ws, self.slug, **self.options)['status'], 'quality-rejected')

    def test_the_name_of_a_repair_stays_valid_after_many_of_them(self):
        for n in (1, 2, 9, 10, 250):
            name = venture.repair_workflow('f-' + 'a' * 20 + '-abc123', n)
            self.assertTrue(local_workflow._id(name), name)
        self.assertEqual((venture.repair_workflow('f-kit', 1), venture.repair_workflow('f-kit', 3)), ('f-kit', 'f-kit-r3'))


THREE = [*TWO, ('extra', 'doc/markdown', 'extra.md', 'craft-writer', ['needs'])]


def scored(met, **scores):
    """A verdict with one score per (dimension, file, score)."""
    out = verdict(met, 4)
    out['status'] = 'revise' if not met else 'below-target'
    out['scores'] = {name: {'score': score, 'why': 'fictional', 'fix': f'Raise {name}.', 'file': file, 'reviewer': 'x', 'evidence': []}
                     for name, (file, score) in scores.items()}
    return out


class ConvergenceTests(LoopCase):
    def build(self, answer, files=TWO, coach=None, **texts):
        if not hasattr(self, 'chat'):
            self.approved(files, versions={**{f'{row[0]}.md': versions() for row in files}, **texts})
        self.looks, self.coach = [], coach or Coach(self)

        def judge(ws, org, files_, delivered, reports, **_):
            self.looks.append(files_['manual'])
            return json.loads(json.dumps(answer(files_)))
        self.options = {'runner': isolated, 'simulated': True, 'judge': judge, 'coach': self.coach}
        return venture.build(self.ws, self.slug, **self.options)

    def rounds(self):
        return self.results()['rounds']

    def asked(self, name):
        return [prompt for file, prompt in self.answer.prompts if file == name and 'Problems found in the previous' in prompt]

    def test_what_is_obligatory_comes_first_and_only_its_files_are_written_again(self):
        with patch.object(settings, 'QUALITY_ITERATIONS', 1):
            self.build(lambda f: scored(False, coherence=('notes.md', 2), deliverables=('manual.md', 3)))
        self.assertEqual(self.rounds()[1]['corrected'], ['manual'])
        self.assertIn('Raise deliverables.', self.asked('manual.md')[0])  # a wish about a file that is written anyway
        self.assertEqual(self.asked('notes.md'), [])

    def test_then_the_lowest_dimensions_first_and_no_more_files_than_the_limit(self):
        answer = lambda f: scored(True, coherence=('notes.md', 2), deliverables=('manual.md', 3), technology=('extra.md', 3))
        with patch.object(settings, 'QUALITY_ITERATIONS', 1), patch.object(settings, 'QUALITY_FILES', 2):
            self.build(answer, files=THREE)
        self.assertEqual(self.rounds()[1]['corrected'], ['manual', 'notes'])
        self.assertEqual(settings._quality({}, 'files_per_iteration', 2, 1, 12), 2)

    def test_a_second_try_says_what_was_tried_and_a_colleague_keeps_the_current_file(self):
        self.build(lambda f: verdict(False, 4))
        self.assertEqual([r['strategy'] for r in self.rounds()], ['first build', 'correct', 'correct again', 'takeover'])
        first, again, takeover = self.asked('manual.md')
        self.assertIn('was asked before', again); self.assertNotIn('was asked before', first)
        self.assertIn('Current manual.md', takeover); self.assertIn('keep what works', takeover)

    def test_a_file_is_written_from_scratch_only_at_the_end_and_when_its_structure_is_wrong(self):
        with patch.object(settings, 'QUALITY_ITERATIONS', 9):
            self.build(lambda f: {**verdict(False, 4), 'structural': ['manual.md']})
        self.assertEqual([r['strategy'] for r in self.rounds()], ['first build', 'correct', 'correct again', 'takeover', 'rewrite'])
        self.assertNotIn('Current manual.md', self.asked('manual.md')[-1])

    def test_a_request_names_what_passes_now_and_says_to_keep_it(self):
        def answer(f):
            out = verdict(False, 4)
            out['requirements'].append({**out['requirements'][0], 'id': 'r2', 'text': 'The manual has a title.', 'verdict': 'met'})
            return out
        with patch.object(settings, 'QUALITY_ITERATIONS', 1):
            self.build(answer)
        self.assertIn('Keep what passes now: The manual has a title.', self.asked('manual.md')[0])

    def build_pages(self, answer, pages, files=None, **texts):
        """A fictional page whose tool reports an error when its text says so: what the writer's own check does not see."""
        files = files or [('kit', 'web/html-app', 'kit.html', 'craft-coder', ['needs'])]
        self.approved(files, versions={'kit.html': [PAGE.replace('</body>', f'<!-- {mark} --></body>') for mark in pages], **texts})
        self.coach = Coach(self)
        self.looks = []

        def examine(tool, supplied, plays, out, **_):
            broken = 'BROKEN' in supplied.get('kit.html', '')
            return {**toolchains._report('completed'), 'tool': tool, 'version': '1', 'errors': {'kit.html': ['boom']} if broken else {}}

        def judge(ws, org, files_, delivered, reports, **_):
            self.looks.append(files_['kit'])
            return json.loads(json.dumps(answer(files_)))
        self.options = {'runner': isolated, 'simulated': True, 'judge': judge, 'coach': self.coach, 'examine': examine}
        return venture.build(self.ws, self.slug, **self.options)

    def test_a_correction_that_breaks_a_file_is_repaired_once_before_it_is_judged(self):
        def answer(f):
            out = verdict('Draft 2.' in f['kit'], 4)
            out['requirements'][0]['file'] = 'kit.html'
            return out
        out = self.build_pages(answer, ['Draft 0.', 'Draft 1. BROKEN', 'Draft 2.', 'Draft 3.'])
        first, second = self.rounds()
        self.assertEqual((second['repaired'], second['verdict'], second['kept'], out['status']), (['kit.html'], 'sample-passed', True, 'static-valid'), out)
        self.assertEqual((len(self.looks), first['repaired']), (2, []))  # the broken one is never judged
        self.assertIn('broke', self.asked('kit.html')[1]); self.assertIn('boom', self.asked('kit.html')[1])
        self.assertIn('Repaired after the correction', self.report())
        before = self.chat.call_count
        venture.build(self.ws, self.slug, **self.options)
        self.assertEqual(self.chat.call_count, before)

    def test_when_one_file_of_several_gets_worse_the_others_are_kept_if_the_checks_allow_it(self):
        files = [('kit', 'web/html-app', 'kit.html', 'craft-coder', ['needs']), *MANUAL]

        def answer(f):
            out = verdict('Draft 1.' in f['manual'], 4)
            out['requirements'].append({**out['requirements'][0], 'id': 'r2', 'text': 'The kit is dated.', 'verdict': 'not-met', 'file': 'kit.html'})
            out['status'] = 'revise'
            return out
        with patch.object(settings, 'QUALITY_ITERATIONS', 1):
            self.build_pages(answer, ['Draft 0.', 'Draft 1. BROKEN', 'Draft 2. BROKEN'], files=files, **{'manual.md': versions()})
        results = self.results()
        self.assertEqual([(r['stage'], r['kept']) for r in results['rounds']], [('first-pass', True), ('after-repair', False), ('after-repair-mixed', True)])
        self.assertIn('Draft 1.', self.manual()); self.assertIn('Draft 0.', (self.folder / 'product' / 'kit.html').read_text())

    def test_what_passed_before_and_failed_after_is_recorded_and_shown(self):
        def answer(f):
            out = verdict('Draft 1.' not in f['manual'], 4)
            out['requirements'].append({**out['requirements'][0], 'id': 'r2', 'text': 'The manual keeps its promise.', 'verdict': 'not-met'})
            out['status'] = 'revise'
            return out
        with patch.object(settings, 'QUALITY_ITERATIONS', 1):
            self.build(answer)
        self.assertEqual(self.rounds()[1]['regressions'], [NEED]); self.assertIn('Passed before and failed after', self.report())

class CoachTests(ProductCase):
    """The real hooks with a fake model: what they accept, and that the real worker would take their questions."""

    def ask(self, reply):
        def ask(ws, employee, purpose, prompt, **more):
            ClaudeWorker()._check(self.ws, prompt, more['budget'], more['role'])
            self.asked = (employee, prompt)
            return reply, {'metrics': {'prompt_tokens': 4, 'completion_tokens': 2}}
        return ask

    def test_a_cause_is_accepted_only_when_it_is_known_and_names_a_real_employee(self):
        rows = [{'key': key, 'text': NEED, 'file': 'manual', 'employee': 'craft-designer'} for key in ('a', 'b', 'c')]
        people = {'craft-designer': 'Designer', 'craft-writer': 'Writer'}
        reply = json.dumps({'causes': [{'deficiency': 'a', 'cause': 'plan-gap', 'employee': 'craft-writer', 'why': 'never asked'},
                                       {'deficiency': 'b', 'cause': 'bad-luck', 'employee': 'craft-writer'},
                                       {'deficiency': 'c', 'cause': 'skill-gap', 'employee': 'nobody'}]})
        causes, spent = quality.Coach(self.ws, ask=self.ask(reply)).classify({'product': 'x'}, rows, people, 'slug')
        self.assertEqual([(causes[k]['cause'], causes[k]['employee']) for k in 'abc'],
                         [('plan-gap', 'craft-writer'), ('author-error', 'craft-designer'), ('author-error', 'craft-designer')])
        self.assertEqual((self.asked[0], spent), ('quality-head', {'input': 4, 'output': 2}))
        causes, _ = quality.Coach(self.ws, ask=self.ask('not json')).classify({'product': 'x'}, rows, people, 'slug')
        self.assertEqual(causes['a']['cause'], 'author-error')

    def test_new_steps_are_kept_only_when_the_plan_validator_accepts_them(self):
        row = {'id': 'page', 'type': 'web/html-app', 'path': 'kit.html', 'play': [{'id': 'start', 'click': '#go', 'expect': 'changes'}]}
        for steps, kept in (([{'id': 'pause', 'click': '#p', 'expect': 'changes'}], ['pause']), ([{'id': 'start', 'expect': 'same'}], []),
                            ([{'id': 'x', 'expect': 'explodes'}], [])):
            coach = quality.Coach(self.ws, ask=self.ask(json.dumps({'steps': steps})))
            self.assertEqual([s['id'] for s in coach.steps({'product': 'x'}, row, NEED)], kept)

    def test_corrected_steps_follow_the_same_rules_and_the_writer_sees_what_happened(self):
        row = {'id': 'page', 'type': 'web/html-app', 'path': 'kit.html', 'play': [{'id': 'start', 'click': '#go', 'expect': 'changes'}], 'seen': ['start: passed: one seat']}
        new = [{'id': 'two', 'click': '#p', 'expect': 'changes'}]
        for steps, kept in (([{'id': 'one', 'click': '#p', 'expect': 'changes'}], ['one']), ([{'id': 'start', 'expect': 'same'}], None), ([], None)):
            coach = quality.Coach(self.ws, ask=self.ask(json.dumps({'steps': steps})))
            got = coach.mend({'product': 'x'}, row, new, [NEED], ['two: failed: one seat only'])
            self.assertEqual(got and [s['id'] for s in got], kept)
        prompts = []

        def ask(ws, employee, purpose, prompt, **_):
            prompts.append(prompt)
            return json.dumps({'steps': new}), {'metrics': {}}
        coach = quality.Coach(self.ws, ask=ask)
        coach.mend({'product': 'x'}, row, new, [NEED], ['two: failed: one seat only']); coach.steps({'product': 'x'}, row, NEED)
        self.assertIn('two: failed: one seat only', prompts[0]); self.assertIn('never weaken it', prompts[0]); self.assertIn('start: passed: one seat', prompts[1])

    def test_human_resources_is_asked_to_train_for_the_missing_competency(self):
        self.propose(proposal(employees=[employee('craft-designer')], deliverables=[deliverable('manual', 'doc/markdown', 'manual.md', 'craft-designer', ['mechanism'])]))
        teach(self.project, ['craft-designer'])

        def train(project, who, *, capabilities=None, **_):
            self.assertEqual((who, capabilities[0]['name']), ('craft-designer', NEED[:80].rstrip('.')))
            teach(project, [who], 'test/parts', METHOD)
        from aifactory import hr
        with patch.object(hr, 'train', train):
            self.assertEqual(quality.Coach(self.ws).train('craft-designer', NEED), ['test/parts'])
        with patch.object(hr, 'train', side_effect=hr.HrError('nothing fits')):
            self.assertEqual(quality.Coach(self.ws).train('craft-designer', NEED), [])


if __name__ == '__main__':
    unittest.main()
