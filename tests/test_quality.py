"""The quality department: obligatory requirements, evidence that Python checks, nine dimensions without averages and the check of
the program's own reports. Every model is a fake and every product is invented."""
import contextlib
import copy
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from aifactory.adapters.claude_cli import ClaudeWorker
from aifactory import assessment, consult, organization, product_build, project_skills, quality, settings, toolchains, venture

from tests.test_assessment import PNG, ProjectCase
from tests.test_organization import OrganizationCase, proposal, teach
from tests.test_product_build import ProductCase, isolated

PAGE, GUIDE = '<!doctype html><button id="go">Start the timer</button>', '# Guide\n\nPress the start button to begin counting the seconds.\n'
ORG = {'product': 'A fictional kitchen timer', 'idea': 'A fictional kitchen timer that rings and can be paused', 'disciplines': ['product design'],
       'language': 'English', 'deliverables': [
           {'id': 'page', 'type': 'web/html-app', 'path': 'timer.html', 'employee': 'studio-maker', 'acceptance': ['The start control is visible.'], 'depends_on': [],
            'play': [{'id': 'start'}]},
           {'id': 'guide', 'type': 'doc/markdown', 'path': 'guide.md', 'employee': 'studio-writer', 'acceptance': [], 'depends_on': ['page']}],
       'obligatory': [{'id': 'r1', 'text': 'The timer can be paused.', 'source': 'can be paused', 'origin': 'founder', 'check': 'step'},
                      {'id': 'r2', 'text': 'The guide says how to start.', 'source': 'timer', 'origin': 'founder', 'check': 'read'}]}
STEP = {'kind': 'step', 'ref': 'pause'}
QUOTE = {'kind': 'quote', 'ref': 'Press the start button', 'file': 'guide.md'}
SHOT = {'kind': 'picture', 'ref': '01-start.png'}


class Staff:
    """What each quality employee answers: everything proven and scored 4, until a test changes it."""
    def __init__(self):
        self.sent, self.changes = {}, {}
        criteria = [{'id': f'c{n}', 'verdict': 'pass', 'proof': 'seen', 'evidence': QUOTE} for n in (1, 2)]
        score = lambda evidence: {'score': 4, 'why': 'clear', 'fix': 'more', 'evidence': [evidence]}
        self.replies = {
            'quality-acceptance': {'criteria': criteria, 'requirements': [
                {'id': 'r1', 'verdict': 'met', 'proof': 'the pause step', 'evidence': STEP},
                {'id': 'r2', 'verdict': 'met', 'proof': 'the guide', 'evidence': QUOTE}], 'scores': {'deliverables': score(QUOTE)}},
            'quality-functional': {'scores': {'function': score(STEP)}},
            'quality-visual': {'scores': {'visual': score(SHOT), 'originality': score(SHOT)}},
            'quality-ux': {'scores': {'experience': score(STEP)}},
            'quality-technical': {'scores': {name: score(QUOTE) for name in ('maintainability', 'technology')}},
            'quality-domain': {'scores': {'coherence': score(QUOTE)}}}

    def __call__(self, ws, employee, purpose, prompt, **more):
        self.sent[employee] = {'prompt': prompt, **more}
        reply = {**self.replies[employee], **self.changes.get(employee, {})}
        return json.dumps(reply), {'id': f'receipt-{employee}', 'model': 'claude-opus-5-6', 'metrics': {'prompt_tokens': 10, 'completion_tokens': 5, 'latency_seconds': 1}}


class JudgeTests(ProjectCase):
    def setUp(self):
        super().setUp()
        picture = self.scratch / '01-start.png'; picture.write_bytes(PNG)
        self.reports = {'chromium': {**toolchains._report('completed'), 'tool': 'chromium', 'version': '1', 'pictures': [str(picture)],
                                     'steps': [{'id': 'start', 'passed': True, 'detail': 'counting'}, {'id': 'pause', 'passed': True, 'detail': 'stopped'}]}}
        self.staff, self.org = Staff(), copy.deepcopy(ORG)

    def judge(self, **options):
        return quality.judge(self.ws, self.org, {'page': PAGE, 'guide': GUIDE}, {'page': PAGE, 'guide': GUIDE}, self.reports, ask=self.staff, **options)

    def test_nine_dimensions_each_have_a_rubric_and_python_decides_which_apply(self):
        self.assertEqual(set(quality.DIMENSIONS), {'function', 'visual', 'experience', 'originality', 'performance', 'maintainability', 'technology',
                                                   'coherence', 'deliverables'})
        for row in quality.DIMENSIONS.values():
            self.assertEqual(sorted(row['anchors']), [1, 2, 3, 4, 5])
        self.assertEqual((quality.FLOOR, quality.TARGET), (3, 4))
        out = self.judge()
        self.assertEqual(out['status'], 'sample-passed', out)
        self.assertEqual(set(out['not_applicable']), {'performance'}); self.assertIn('no tool', out['not_applicable']['performance'])
        self.assertEqual(out['level1'], {'met': 2, 'not_met': 0, 'pending': 0, 'total': 2})
        applies, left = quality.dimensions(self.org, {'guide': GUIDE}, {})
        self.assertEqual(set(applies), {'function', 'coherence', 'deliverables'}); self.assertEqual(len(left), 6)

    def test_reviewers_are_activated_by_the_product_and_each_gets_only_its_evidence(self):
        roles = quality.activate(self.org, {'page': PAGE, 'guide': GUIDE}, self.reports)
        self.assertEqual(set(roles), {'acceptance', 'functional-qa', 'visual-r', 'ux', 'technical', 'domain'})
        self.assertNotIn('visual-r', quality.activate(self.org, {'guide': GUIDE}, {}))
        self.assertIn('regression', quality.activate({**self.org, 'previous': {'steps': []}}, {'guide': GUIDE}, {}))
        self.judge()
        visual = self.staff.sent['quality-visual']
        self.assertEqual(visual['images'], [PNG]); self.assertNotIn('Start the timer', visual['prompt'])
        self.assertIn('Start the timer', self.staff.sent['quality-technical']['prompt'])
        self.assertEqual(self.staff.sent['quality-technical']['images'], [])
        self.assertEqual(visual['skills'][0][0], 'factory/quality-visual')

    def test_the_same_files_with_more_steps_are_judged_only_by_who_judges_steps(self):
        self.staff.changes['quality-acceptance'] = {**self.staff.replies['quality-acceptance'], 'requirements': [
            {'id': 'r1', 'verdict': 'pending', 'proof': 'no step pauses it'}, {'id': 'r2', 'verdict': 'met', 'proof': 'the guide', 'evidence': QUOTE}]}
        before = self.judge()
        self.assertEqual((before['level1']['pending'], before['status']), (1, 'evidence-missing'))
        self.staff.sent, self.org['settled'], self.org['previous'] = {}, json.loads(json.dumps(before)), {'steps': ['start', 'pause'], 'met': ['r2']}
        self.staff.changes['quality-functional'] = {**self.staff.replies['quality-functional'], 'requirements': [{'id': 'r1', 'verdict': 'met', 'proof': 'the pause step', 'evidence': STEP}]}
        after = self.judge()
        self.assertEqual((set(self.staff.sent), after['status'], after['level1']['met']), ({'quality-functional'}, 'sample-passed', 2), after)
        self.assertEqual({n: r['score'] for n, r in after['scores'].items()}, {n: r['score'] for n, r in before['scores'].items()})
        self.assertEqual((after['reviewer'], sum(r['tokens']['input'] for r in after['reviews'])), ('quality-acceptance', 10))
        self.assertEqual({r['role'] for r in after['reviews'] if r.get('kept')}, {'acceptance', 'visual-r', 'ux', 'technical', 'domain'})
        self.org['settled'] = {**self.org['settled'], 'artifact': 'f' * 64}  # another version of the files: everybody looks at it
        self.judge(); self.assertEqual(len(self.staff.sent), 6)

    def test_what_a_step_proved_is_open_again_when_that_step_fails_now(self):
        before = json.loads(json.dumps(self.judge()))
        self.assertEqual(self.requirement(before)['verdict'], 'met')
        self.org['settled'] = before
        self.reports['chromium']['steps'][1]['passed'] = False
        self.staff.changes['quality-functional'] = {'scores': {'function': {'score': 4, 'why': 'clear', 'fix': '', 'evidence': [{'kind': 'step', 'ref': 'start'}]}}}
        after = self.judge()
        self.assertEqual((self.requirement(after)['verdict'], self.requirement(after, 'r2')['verdict']), ('pending', 'met'))

    def test_a_reviewer_is_never_an_author(self):
        self.org['deliverables'][1]['employee'] = 'quality-acceptance'
        with self.assertRaisesRegex(assessment.AssessmentError, 'authors'):
            self.judge()

    def test_a_project_made_before_the_department_uses_the_master_text(self):
        data = project_skills.load(self.project)
        data['departments'].pop('quality'); data['capabilities'] = [c for c in data['capabilities'] if not c['id'].startswith('quality/')]
        data['employees'] = [e for e in data['employees'] if e['department'] != 'quality']
        data['skills'] = {k: v for k, v in data['skills'].items() if 'quality-' not in k}
        project_skills._commit(self.project, data, 'as it was before')
        self.assertEqual(self.judge()['status'], 'sample-passed')
        self.assertIn('Without a picture there is no visual score', self.staff.sent['quality-visual']['prompt'])

    def requirement(self, verdict, ident='r1'):
        return next(r for r in verdict['requirements'] if r['id'] == ident)

    def test_a_proof_that_does_not_exist_or_cannot_prove_is_pending(self):
        for evidence in ({'kind': 'step', 'ref': 'resume'}, {'kind': 'quote', 'ref': 'Press the start button', 'file': 'guide.md'}, None):
            self.staff.changes['quality-acceptance'] = {**self.staff.replies['quality-acceptance'],
                                                        'requirements': [{'id': 'r1', 'verdict': 'met', 'proof': 'trust me', 'evidence': evidence}]}
            out = self.judge()
            self.assertEqual((self.requirement(out)['verdict'], out['status']), ('pending', 'evidence-missing'), evidence)
        for evidence in ({'kind': 'quote', 'ref': 'a sentence that is nowhere', 'file': 'guide.md'}, {'kind': 'quote', 'ref': 'Guide', 'file': 'guide.md'},
                         {'kind': 'picture', 'ref': '02-other.png'}, {'kind': 'measure', 'ref': '60 fps'}):
            self.staff.changes['quality-acceptance'] = {**self.staff.replies['quality-acceptance'],
                                                        'requirements': [{'id': 'r2', 'verdict': 'met', 'proof': 'trust me', 'evidence': evidence}]}
            self.assertEqual(self.requirement(self.judge(), 'r2')['verdict'], 'pending', evidence)

    def only(self, check, evidence, employee='quality-acceptance'):
        self.org['obligatory'] = [{**self.org['obligatory'][0], 'check': check}]
        row = {'requirements': [{'id': 'r1', 'verdict': 'met', 'proof': 'so', 'evidence': evidence}]}
        self.staff.changes = {'quality-acceptance': row if employee == 'quality-acceptance' else {'requirements': []}}
        if employee != 'quality-acceptance':
            self.staff.changes[employee] = row
        return self.requirement(self.judge())['verdict']

    def test_a_measure_needs_the_number_and_unit_that_a_tool_reported(self):
        self.reports['chromium']['notes'] = ['load 1200 ms']
        for evidence in ({'kind': 'step', 'ref': 'pause'}, {'kind': 'measure', 'ref': '1'}, {'kind': 'measure', 'ref': '200 ms'},
                         {'kind': 'measure', 'ref': '1200'}, {'kind': 'measure', 'ref': 'load 1200 ms'}):
            self.assertEqual(self.only('measure', evidence), 'pending', evidence)
        self.assertEqual(self.only('measure', {'kind': 'measure', 'ref': '1200 ms'}), 'met')

    def test_a_step_that_failed_in_one_report_did_not_pass(self):
        self.reports['other'] = {**toolchains._report('completed'), 'steps': [{'id': 'pause', 'passed': False, 'detail': ''}]}
        self.assertEqual(self.only('step', STEP), 'pending')

    def test_a_picture_counts_only_for_a_reviewer_that_was_sent_it(self):
        self.assertEqual(self.only('picture', SHOT), 'met')
        self.assertEqual(self.only('picture', SHOT, 'quality-technical'), 'pending')

    def test_the_stricter_of_two_reviewers_stands(self):
        self.staff.changes['quality-functional'] = {'requirements': [{'id': 'r1', 'verdict': 'not-met', 'proof': 'pause does nothing', 'fix': 'Stop it.'}]}
        out = self.judge()
        self.assertEqual((self.requirement(out)['verdict'], out['status']), ('not-met', 'revise'))
        self.assertIn('Stop it.', quality.fixes(self.org, out)['page'][0])

    def test_a_problem_that_breaks_something_fails_it_and_another_one_does_not_block(self):
        self.staff.changes['quality-technical'] = {'problems': [{'file': 'guide.md', 'fix': 'A nicer title.'}]}
        out = self.judge()
        self.assertEqual((out['status'], out['problems']), ('sample-passed', [{'file': 'guide.md', 'fix': 'A nicer title.'}]))
        self.staff.changes['quality-technical'] = {'problems': [{'file': 'guide.md', 'fix': 'It says start; the page says go.', 'breaks': 'c2'},
                                                                {'file': 'timer.html', 'fix': 'It cannot pause.', 'breaks': 'r1'}]}
        out = self.judge()
        self.assertEqual((out['status'], out['failed']), ('revise', ['c2', 'r1']))

    def test_nothing_is_averaged_and_the_status_names_the_worst(self):
        def with_score(score, evidence=QUOTE):
            self.staff.changes['quality-technical'] = {'scores': {'maintainability': {'score': score, 'why': 'so', 'fix': 'Split it.', 'file': 'timer.html',
                                                                                     'evidence': [evidence]},
                                                                  'technology': {'score': 5, 'why': 'so', 'evidence': [QUOTE]}}}
            return self.judge()
        self.assertEqual(with_score(2)['status'], 'revise')
        out = with_score(3)
        self.assertEqual(out['status'], 'below-target'); self.assertIn('Split it.', quality.fixes(self.org, out)['page'][0])
        out = with_score(5, {'kind': 'quote', 'ref': 'nowhere at all in the files', 'file': 'guide.md'})
        self.assertEqual((out['status'], list(out['pending_dimensions'])), ('evidence-missing', ['maintainability']))
        self.assertEqual(with_score(4)['status'], 'sample-passed')

    def test_visual_and_performance_are_never_scored_from_text(self):
        self.reports['chromium']['pictures'] = []
        out = self.judge()
        self.assertEqual(sorted(out['pending_dimensions']), ['originality', 'visual']); self.assertNotIn('visual', out['scores'])
        self.assertEqual(out['status'], 'evidence-missing')
        game = {**self.org, 'deliverables': [{'id': 'page', 'type': 'godot/project', 'path': 'project.godot', 'employee': 'studio-maker', 'acceptance': [], 'depends_on': []}]}
        out = quality.judge(self.ws, game, {'page': 'x'}, {'page': 'x'}, {}, ask=Staff())
        self.assertIn('performance', out['pending_dimensions']); self.assertIn('function', out['pending_dimensions'])

    def test_a_source_that_is_not_recorded_fails_the_file(self):
        self.org['sources'] = [{'id': 'e1', 'title': 'Fictional timer survey', 'url': 'https://example.org/survey'}]
        for line, status in (('Source: Fictional timer survey', 'sample-passed'), ('Source: [e1]', 'sample-passed'), ('Source: our own assumption', 'sample-passed'),
                             ('Source: Invented Brand, product sheet', 'revise'), ('As said [e7].', 'revise'), ('## Sources\n\n- Some magazine', 'revise')):
            text = f'{GUIDE}\n{line}\n'
            out = quality.judge(self.ws, self.org, {'page': PAGE, 'guide': text}, {'page': PAGE, 'guide': text}, self.reports, ask=self.staff)
            self.assertEqual(out['status'], status, (line, out['criteria']))
        self.assertEqual(out['criteria'][-1]['text'], quality.CITED); self.assertEqual(out['criteria'][-1]['file'], 'guide.md')

    def test_what_passed_before_and_stopped_passing_is_a_regression(self):
        self.org['previous'] = {'steps': ['start', 'ring'], 'met': []}
        out = self.judge()
        self.assertEqual((out['status'], out['criteria'][-1]['text']), ('revise', quality.STILL.format('ring')))
        self.assertEqual([r['role'] for r in out['reviews']][-1], 'regression')
        self.assertNotIn('quality-regression', self.staff.sent)  # no model call

    def test_the_verdict_keeps_who_reviewed_and_what_it_cost(self):
        out = self.judge()
        self.assertEqual((out['reviewer'], out['receipt'], out['authors']), ('quality-acceptance', 'receipt-quality-acceptance', ['studio-maker', 'studio-writer']))
        self.assertEqual(out['reviews'][0]['tokens'], {'input': 10, 'output': 5})
        self.assertEqual(out['artifact'], assessment.artifact_hash({'timer.html': PAGE, 'guide.md': GUIDE}))

        def refused(*_, **__):
            raise consult.ConsultError('quota-exhausted', False)
        self.staff = refused
        out = self.judge()
        self.assertEqual(out['status'], 'evidence-missing'); self.assertIn('subscription', out['reason'])

    def test_an_unusable_answer_is_asked_once_more_and_said(self):
        asked = []

        def ask(ws, employee, purpose, prompt, **more):
            asked.append((employee, more.get('again', False)))
            if employee == 'quality-ux' and not more.get('again'):
                return 'I think it is fine', {}
            return self.staff(ws, employee, purpose, prompt, **more)
        out = quality.judge(self.ws, self.org, {'page': PAGE, 'guide': GUIDE}, {'page': PAGE, 'guide': GUIDE}, self.reports, ask=ask)
        self.assertEqual((out['status'], asked.count(('quality-ux', True))), ('sample-passed', 1), out)
        self.assertEqual([r.get('asked_again', False) for r in out['reviews'] if r['role'] == 'ux'], [True])

    def test_without_requirements_nothing_is_accepted(self):
        self.org.pop('obligatory')
        out = self.judge()
        self.assertEqual((out['status'], out['reason']), ('evidence-missing', quality.NO_REQUIREMENTS))

    def test_the_target_is_a_setting_that_never_goes_under_the_floor(self):
        self.assertEqual(settings._quality_target({}), 4)
        self.assertEqual(settings._quality_target({'quality': {'target': 5}}), 5)
        for wrong in (2, '4'):
            with self.assertRaises(settings.SettingsError):
                settings._quality_target({'quality': {'target': wrong}})


class RealWorkerLimitTests(ProjectCase):
    """The exact prompt, budget and role that the department sends pass the checks of the real worker. Nothing is sent."""
    def checked(self, ws, employee, purpose, prompt, **more):
        ClaudeWorker()._check(self.ws, prompt, more.get('budget', 2_048), more['role'])
        self.sent.append(prompt)
        return Staff()(ws, employee, purpose, prompt, **more)

    def test_every_reviewer_stays_within_the_limits_also_for_a_large_product(self):
        picture = self.scratch / '01-start.png'; picture.write_bytes(PNG)
        reports = {'chromium': {**toolchains._report('completed'), 'tool': 'chromium', 'version': '1', 'pictures': [str(picture)],
                                'steps': [{'id': 'start', 'passed': True, 'detail': 'on'}]}}
        for text, cut in ((PAGE, False), (PAGE + 'á€ canción\n' * 40_000, True)):
            self.sent = []
            quality.judge(self.ws, ORG, {'page': text, 'guide': GUIDE}, {'page': text, 'guide': GUIDE}, reports, ask=self.checked)
            self.assertEqual(len(self.sent), 6)
            self.assertEqual(any('[cut]' in prompt for prompt in self.sent), cut)

    def test_the_requirement_writer_stays_within_the_limits(self):
        slug = venture.create(self.ws, 'A fictional kitchen timer that rings and can be paused')['slug']
        reply = {'requirements': [{'text': 'It can be paused.', 'source': 'can be paused', 'origin': 'founder', 'check': 'read'}]}

        def ask(ws, employee, purpose, prompt, **more):
            ClaudeWorker()._check(self.ws, prompt, more['budget'], more['role'])
            return json.dumps(reply), {}
        self.assertEqual(len(quality.derive(self.ws, slug, ask=ask)), 1)


class ReportCheckTests(unittest.TestCase):
    def test_sentences_in_the_other_language_and_raw_codes_on_the_first_screen_are_found(self):
        page = ('<header><p><strong>Estado:</strong> {status}</p></header><section id="summary"><p>{summary}</p></section>'
                '<section id="x"><p translate="no">The words of the founder are kept as they are</p><code>run the build for this</code></section>')
        self.assertEqual(quality.report_problems(page.format(status='Aceptado', summary='El plan se apoya en la investigación'), 'es'), [])
        found = quality.report_problems(page.format(status='parado en datos: file-contract', summary='The founder approved the build of this plan'), 'es')
        self.assertEqual(len(found), 2, found)
        self.assertEqual(quality.report_problems('<p>El fundador aprobó la construcción de este plan</p>', 'en')[0][:14], 'other language')


class DeriveTests(OrganizationCase):
    REPLY = {'requirements': [
        {'text': 'The kit shows how tides work.', 'source': 'how tides work', 'origin': 'founder', 'check': 'read'},
        {'text': 'It flies.', 'source': 'it flies to the moon', 'origin': 'founder', 'check': 'step'},
        {'text': 'Small parts are said to be a hazard.', 'origin': 'practice', 'check': 'read', 'why': 'children use it'}],
        'criteria_checks': {'1': 'step'}}

    def ask(self, ws, employee, purpose, prompt, **more):
        self.asked = (employee, prompt)
        return json.dumps(self.REPLY), {'id': 'receipt', 'model': 'claude-opus-5-6'}

    def test_requirements_are_written_once_from_the_sentence_the_criteria_and_the_craft(self):
        folder = venture._dir(self.ws, self.slug)
        (folder / 'criteria.md').write_text('# Criteria\n\n- The crank turns both ways.\n')
        rows = quality.derive(self.ws, self.slug, ask=self.ask)
        self.assertEqual([(r['id'], r['origin'], r['check']) for r in rows],
                         [('r1', 'founder', 'read'), ('r2', 'criteria', 'step'), ('r3', 'practice', 'read')])
        self.assertEqual(rows[1]['text'], 'The crank turns both ways.'); self.assertEqual(self.asked[0], 'quality-acceptance')
        stored = json.loads((folder / 'quality' / 'requirements.json').read_text())
        self.assertEqual((stored['requirements'], stored['reviewer'], len(stored['digest'])), (rows, 'quality-acceptance', 64))
        self.assertEqual(quality.derive(self.ws, self.slug, ask=lambda *_, **__: self.fail('asked twice')), rows)
        stored['requirements'][0]['text'] = 'Weakened'
        (folder / 'quality' / 'requirements.json').write_text(json.dumps(stored))
        with self.assertRaisesRegex(venture.VentureError, 'changed by hand'):
            quality.requirements(self.ws, self.slug)

    def test_the_writer_is_told_what_can_be_run_or_measured_for_these_files(self):
        quality.derive(self.ws, self.slug, ask=self.ask, types=['doc/markdown'])
        self.assertIn('nothing here runs or measures', self.asked[1])
        stored = json.loads((venture._dir(self.ws, self.slug) / 'quality' / 'requirements.json').read_text())
        self.assertEqual(stored['tools'], [])
        (venture._dir(self.ws, self.slug) / 'quality' / 'requirements.json').unlink()
        quality.derive(self.ws, self.slug, ask=self.ask, types=['code/python-module', 'code/python-tests', 'doc/markdown'])
        stored = json.loads((venture._dir(self.ws, self.slug) / 'quality' / 'requirements.json').read_text())
        self.assertTrue(stored['tools']); self.assertIn(stored['tools'][0], self.asked[1])

    def test_a_criterion_without_a_check_is_asked_again_and_then_gets_the_strictest_one(self):
        (venture._dir(self.ws, self.slug) / 'criteria.md').write_text('- It folds flat.\n')
        asked = []

        def ask(ws, employee, purpose, prompt, **more):
            asked.append(more.get('again', False))
            return json.dumps({'requirements': [{'text': 'It shows tides.', 'source': 'how tides work', 'origin': 'founder'}]}), {}
        for types, check in ((['code/python-module', 'code/python-tests'], 'test'), (['doc/markdown'], 'read'), (['cad/openscad'], None)):
            asked.clear()
            rows = quality.derive(self.ws, self.slug, ask=ask, types=types, force=True)
            self.assertEqual(asked, [False, True])
            self.assertIn(rows[-1]['check'], (check,) if check else ('step', 'picture'), types)

    def test_the_team_must_say_who_meets_each_requirement_and_authors_see_it(self):
        self.assertNotIn('requirements', self.propose()['organization'])  # without requirements, as before
        quality.derive(self.ws, self.slug, ask=self.ask)
        self.refuse(proposal(), 'r1: The kit shows how tides work.', 'r2: Small parts')
        self.refuse(proposal(requirements={'r1': ['needs'], 'r2': ['manual']}), 'requirements.r1')
        org = self.propose(proposal(requirements={'r1': ['manual'], 'r2': ['manual', 'needs']}))['organization']
        manual = next(d for d in org['deliverables'] if d['id'] == 'manual')
        self.assertEqual(organization.criteria(org, manual)[-2:], ['The kit shows how tides work.', 'Small parts are said to be a hazard.'])
        self.assertEqual(organization.load(self.ws, self.slug), org)

    def test_criteria_added_after_planning_are_said_to_be_ignored_until_the_venture_is_reopened(self):
        quality.derive(self.ws, self.slug, ask=self.ask)
        self.propose(proposal(requirements={'r1': ['manual'], 'r2': ['manual']}))
        teach(self.project, ['craft-designer', 'craft-modeller'])
        venture.plan(self.ws, self.slug)
        own = venture._dir(self.ws, self.slug) / 'criteria.md'; own.write_text('- It folds flat.\n')
        out = io.StringIO()
        with patch.object(venture, 'cli_workspace', return_value=self.ws), contextlib.redirect_stdout(out):
            self.assertEqual(venture.main(['status', self.slug]), 0)
        self.assertIn('criteria.md is ignored', json.loads(out.getvalue())['criteria_note']); self.assertIn('reopen', out.getvalue())
        venture.reopen(self.ws, self.slug, 'the founder added their own criteria')
        self.assertIn('It folds flat.', [r['text'] for r in quality.derive(self.ws, self.slug, ask=self.ask)])

    def test_judges_cannot_be_reused_to_make_the_work(self):
        self.refuse(proposal(reuse=['startup-market-analyst', 'quality-ux']), 'quality-ux evaluates and hires')

    def test_the_command_line_takes_the_criteria_of_the_founder_and_writes_the_requirements(self):
        own = self.master / 'mine.md'; own.write_text('- It folds flat.\n')
        out = io.StringIO()
        with patch.object(venture, 'cli_workspace', return_value=self.ws), patch.object(consult, 'ask', self.ask), contextlib.redirect_stdout(out):
            self.assertEqual(venture.main(['new', '--idea', 'Fictional folding kit that shows how tides work.', '--criteria', str(own)]), 0)
            slug = json.loads(out.getvalue())['slug']
            out.seek(0); out.truncate()
            self.assertEqual(venture.main(['requirements', slug]), 0)
        self.assertEqual([r['text'] for r in json.loads(out.getvalue())['requirements'] if r['origin'] == 'criteria'], ['It folds flat.'])

    def test_criteria_left_in_the_project_reach_its_first_venture(self):
        (self.ws.root / 'criteria.md').write_text('It fits in a pocket.\n')
        out = io.StringIO()
        with patch.object(venture, 'cli_workspace', return_value=self.ws), patch.object(consult, 'ask', self.ask), contextlib.redirect_stdout(out):
            self.assertEqual(venture.main(['new', '--idea', 'Fictional pocket star chart for children.']), 0)
            slug = json.loads(out.getvalue())['slug']
        self.assertEqual((venture._dir(self.ws, slug) / 'criteria.md').read_text(), 'It fits in a pocket.\n')


class BuildTests(ProductCase):
    """The default judge inside a real build of fictional files."""
    FILES = [('manual', 'doc/markdown', 'manual.md', 'craft-designer', ['needs'])]

    def build_with(self, verdict):
        def judge(ws, org, files, texts, reports, **_):
            self.given = org
            return verdict
        return venture.build(self.ws, self.slug, runner=isolated, simulated=True, judge=judge)

    def verdict(self, status, score):
        return {'status': status, 'artifact': 'a' * 64, 'reviewer': 'quality-acceptance', 'authors': [], 'criteria': [], 'problems': [], 'applied': [], 'failed': [],
                'missing': [], 'floor': 3, 'target': 4, 'level1': {'met': 1, 'not_met': 0, 'pending': 0, 'total': 1}, 'pending_dimensions': {},
                'requirements': [{'id': 'r1', 'text': 'It explains the kit.', 'source': 'how tides work', 'origin': 'founder', 'check': 'read', 'verdict': 'met',
                                  'proof': 'the manual', 'evidence': None, 'fix': '', 'file': 'manual.md'}],
                'scores': {'deliverables': {'score': score, 'why': 'fictional', 'fix': 'Add a picture.', 'file': 'manual.md', 'reviewer': 'quality-acceptance', 'evidence': []}},
                'not_applicable': {'visual': 'nothing in this product can be photographed'},
                'reviews': [{'role': 'acceptance', 'employee': 'quality-acceptance', 'model': 'm', 'receipt': 'r', 'seconds': 1, 'tokens': {'input': 1, 'output': 1}, 'status': 'answered'}]}

    def test_below_the_target_is_not_accepted_and_has_its_own_stage_and_words(self):
        self.approved(self.FILES)
        out = self.build_with(self.verdict('below-target', 3))
        self.assertEqual((out['status'], out['stage']), ('below-target', 'build-below-target'))
        self.assertIn('professional target was not reached', out['summary']); self.assertNotIn('accepted by', out['summary'])
        self.assertIn('not accepted', out['next'])
        state = venture.load(self.ws, self.slug)
        self.assertNotIn('accepted', state['build'])
        self.assertEqual(self.given['idea'], state['idea']); self.assertTrue(self.given['sources'])
        results = json.loads((venture._dir(self.ws, self.slug) / 'build' / 'results.json').read_text())
        self.assertEqual(results['rounds'][-1]['level1']['met'], 1)
        self.assertEqual(results['report_check']['problems'], [])
        report = (venture._dir(self.ws, self.slug) / 'report.html').read_text()
        for text in ('Obligatory requirements', 'It explains the kit.', 'Quality by dimension', 'below the target', 'Product Acceptance Reviewer'):
            self.assertIn(text, report)

    def test_a_claim_reaches_its_author_with_the_name_and_address_of_its_source(self):
        self.approved(self.FILES)
        product_build.prepare(self.ws, self.slug, simulated=True)
        plan = json.loads((venture._dir(self.ws, self.slug) / 'build' / 'plan.json').read_text())
        self.assertIn('Fictional bike service survey', json.dumps(plan['artifacts'])); self.assertIn('https://example.org/report-a', json.dumps(plan['artifacts']))

    def test_a_plan_sent_before_claims_named_their_sources_stays_as_it_was(self):
        self.approved(self.FILES)
        org = organization.load(self.ws, self.slug)
        old = product_build._build_plan(self.ws, self.slug, org, True, sourced=False)
        venture._write(product_build._folder(self.ws, self.slug, 'plan.json'), product_build._encode(old))
        self.assertEqual(product_build.prepare(self.ws, self.slug, simulated=True), old)

    def test_a_real_build_writes_the_requirements_first_and_one_that_nobody_judged_is_not_accepted(self):
        self.approved(self.FILES)
        asked = []
        with patch.object(quality, 'derive', lambda ws, slug, **_: asked.append(slug)), \
                patch.object(product_build, 'prepare', return_value={}), patch.object(product_build, 'produce', return_value={}), \
                patch.object(organization, 'tool_gaps', return_value=[]):
            product_build.run(self.ws, self.slug, runner=isolated)
        self.assertEqual(asked, [self.slug])
        made = {'kind': 'organization', 'views': {}, 'status': 'static-valid', 'repair': None, 'deliverables': [], 'tool_gaps': [], 'quality': None}
        for simulated, accepted in ((False, False), (True, True)):
            with patch.object(product_build, 'run', return_value=copy.deepcopy(made)), patch.object(venture, 'collect'), \
                    patch('aifactory.floor.work_accepted'):
                out = venture._build_organization(self.ws, self.slug, venture.load(self.ws, self.slug), isolated, simulated)
            self.assertEqual('nobody judged it' not in out['summary'], accepted, out['summary'])

    def test_a_spanish_report_has_no_sentence_of_the_program_in_english_and_no_raw_code(self):
        self.approved(self.FILES)
        verdict = self.verdict('revise', 2)
        verdict['criteria'] = [{'id': 's1', 'file': 'manual.md', 'text': quality.CITED, 'verdict': 'fail', 'proof': 'Una ficha que no consta', 'fix': '', 'fix_in': 'manual.md', 'by': 'python'},
                               {'id': 'g1', 'file': 'manual.md', 'text': quality.STILL.format('start'), 'verdict': 'fail', 'proof': 'start', 'fix': '', 'fix_in': 'manual.md', 'by': 'python'}]
        verdict['pending_dimensions'] = {'function': quality._NOT_RUN}
        verdict['reason'] = quality.NO_REQUIREMENTS
        out = self.build_with(verdict)
        state = venture.load(self.ws, self.slug)
        state['idea'] = 'Quiero un kit para que los niños entiendan las mareas con una manivela.'
        venture._save(self.ws, state)
        with patch.object(organization, 'load', lambda ws, slug, real=organization.load: {**real(ws, slug), 'language': 'Spanish'}):
            venture._write_report(self.ws, self.slug, state)
        report = (venture._dir(self.ws, self.slug) / 'report.html').read_text()
        self.assertIn('<html lang="es">', report); self.assertIn('Requisitos obligatorios', report)
        self.assertEqual(quality.report_problems(report, 'es'), [], out['status'])


if __name__ == '__main__':
    unittest.main()
