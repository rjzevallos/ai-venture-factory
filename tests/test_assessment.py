"""Independent evaluation: evidence rules, the judge's contract and the choice of what to correct. The model is a fake."""
import json
from pathlib import Path
import tempfile
import unittest

from aifactory import assessment as A, consult, projects

ORG = {'product': 'A fictional drift game', 'language': 'Spanish', 'deliverables': [
    {'id': 'ship', 'type': 'godot/script', 'path': 'ship.gd', 'employee': 'studio-pilot', 'acceptance': ['The exhaust is visible.'], 'depends_on': []},
    {'id': 'main', 'type': 'godot/scene', 'path': 'main.tscn', 'employee': 'studio-pilot', 'acceptance': ['The ship stands out.'], 'depends_on': ['ship']},
    {'id': 'project', 'type': 'godot/project', 'path': 'project.godot', 'employee': 'studio-pilot', 'acceptance': [], 'depends_on': ['main'],
     'play': [{'id': 'go', 'press': ['thrust'], 'target': 'player', 'property': 'velocity', 'expect': 'increases'},
              {'id': 'stop', 'press': ['brake'], 'target': 'player', 'property': 'velocity', 'expect': 'decreases'}]}]}
FILES = {'ship': 'extends Node2D\n# thrust and drag\nvar drag := 0.8\nInput.is_action_pressed("thrust")', 'main': '[gd_scene format=3] groups=["player"]', 'project': 'thrust={}'}
METHOD = {'godot-flight': 'Cap the speed after adding drag every physics tick.\n\u2514\u2500\u2500 Speed: capping and drag node'}
PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 40


class QualifyTests(unittest.TestCase):
    base = {'author': 'artist', 'reviewer': 'qa', 'required': ['contrast'], 'artifact': 'a' * 64}
    item = {'id': 'contrast', 'reviewer': 'qa', 'artifact': 'a' * 64, 'proof': 'picture 2', 'passed': True}

    def status(self, results, **changes):
        return A.qualify(**{**self.base, **changes}, results=results)['status']

    def test_only_complete_evidence_about_these_bytes_from_somebody_else_passes(self):
        self.assertEqual(self.status([]), 'evidence-missing')
        for change, expected in (({}, 'sample-passed'), ({'passed': False}, 'revise'), ({'artifact': 'b' * 64}, 'evidence-missing'),
                                 ({'reviewer': 'artist'}, 'evidence-missing'), ({'proof': ' '}, 'evidence-missing'), ({'passed': 'yes'}, 'evidence-missing')):
            self.assertEqual(self.status([{**self.item, **change}]), expected, change)
        self.assertEqual(self.status([self.item, self.item]), 'evidence-missing')  # two answers are no answer
        for change in ({'reviewer': 'artist'}, {'artifact': 'short'}, {'required': []}, {'required': ['contrast', 'contrast']}, {'author': ['a', 'qa']}):
            with self.assertRaises(A.AssessmentError): self.status([self.item], **change)


class ProjectCase(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        master = Path(scratch.name).resolve() / 'ai-venture-factory'; master.mkdir()
        self.project = projects.create(master, label='A', profile='opus'); self.ws = self.project.workspace()
        self.scratch = Path(scratch.name)


class JudgeTests(ProjectCase):
    def setUp(self):
        super().setUp()
        picture = self.scratch / '01-go.png'; picture.write_bytes(PNG)
        self.reports = {'godot': {'tool': 'godot', 'version': '4.8', 'status': 'completed', 'reason': '', 'errors': {}, 'notes': [], 'artifacts': [],
                                  'steps': [{'id': 'go', 'passed': True, 'detail': 'faster'}, {'id': 'stop', 'passed': True, 'detail': 'slower'}], 'pictures': [str(picture)]}}
        self.reply = {'criteria': [{'id': 'c1', 'verdict': 'pass', 'proof': 'picture 01-go'}, {'id': 'c2', 'verdict': 'pass', 'proof': 'picture 01-go'},
                                   {'id': 'c3', 'verdict': 'pass', 'proof': 'the three files name the same ship'}],
                      'scores': {a: {'score': 4, 'why': 'clear'} for a in A.AXES}, 'problems': [],
                      'applied': [{'skill': 'Cap the speed after adding drag every', 'file': 'ship.gd', 'fragment': 'var drag := 0.8'}]}

    def judge(self, **options):
        def ask(ws, employee, purpose, prompt, **more):
            self.sent = {'employee': employee, 'prompt': prompt, **more}
            return json.dumps(self.reply), {'id': 'r', 'model': 'claude-opus-5-6'}
        texts = {i: FILES[i] for i in FILES}
        return A.judge(self.ws, ORG, FILES, texts, self.reports, methods=METHOD, ask=ask, **options)

    def test_the_verdict_is_bound_to_the_files_and_uses_the_pictures(self):
        out = self.judge()
        self.assertEqual((out['status'], out['reviewer'], out['authors']), ('sample-passed', A.EVALUATOR, ['studio-pilot']))
        self.assertEqual(out['artifact'], A.artifact_hash({'ship.gd': FILES['ship'], 'main.tscn': FILES['main'], 'project.godot': FILES['project']}))
        self.assertEqual(self.sent['images'], [PNG]); self.assertIn('faster', self.sent['prompt'])
        self.assertEqual(out['applied'][0]['skill'], 'godot-flight')
        with self.assertRaises(A.AssessmentError): self.judge(reviewer='studio-pilot')

    def test_an_application_that_is_not_in_both_texts_is_dropped(self):
        for change in ({'skill': 'A practice that the skill never teaches'}, {'fragment': 'var drag := 9.9'}, {'file': 'other.gd'}, {'skill': 'Cap'}, {'fragment': 'drag'},
                       {'skill': '\u2514\u2500\u2500 Speed: capping and drag node'}):
            self.reply['applied'] = [{'skill': 'Cap the speed after adding drag every', 'file': 'ship.gd', 'fragment': 'var drag := 0.8', **change}]
            self.assertEqual(self.judge()['applied'], [], change)

    def test_a_low_score_or_a_failed_criterion_asks_for_one_concrete_change(self):
        self.reply['criteria'][1] = {'id': 'c2', 'verdict': 'fail', 'proof': 'grey on grey', 'fix': 'Light the ship.', 'file': 'ship.gd'}
        out = self.judge()
        self.assertEqual((out['status'], out['failed']), ('revise', ['c2'])); self.assertIn('Light the ship.', A.fixes(ORG, out)['ship'][0])
        self.reply['criteria'][1] = {'id': 'c2', 'verdict': 'pass', 'proof': 'ok'}; self.reply['scores']['visual'] = {'score': 2, 'why': 'plain shapes'}
        out = self.judge()
        self.assertEqual(out['status'], 'revise'); self.assertEqual(list(A.fixes(ORG, out)), ['project'])

    def test_missing_answers_are_missing_evidence_not_a_pass(self):
        self.reply['criteria'].pop(1)
        self.assertEqual(self.judge()['missing'], ['c2'])
        self.reply['criteria'] = [{'id': 'c1', 'verdict': 'pass', 'proof': ''}]
        self.assertEqual(self.judge()['status'], 'evidence-missing')

        def refused(*_, **__):
            raise consult.ConsultError('quota-exhausted', False)
        out = A.judge(self.ws, ORG, FILES, FILES, self.reports, ask=refused)
        self.assertEqual(out['status'], 'evidence-missing'); self.assertIn('subscription', out['reason'])

    def test_files_that_contradict_each_other_are_not_accepted(self):
        self.assertEqual([(c['id'], c['text']) for c in A.criteria(ORG, FILES)][-1], ('c3', A.AGREE))
        self.assertNotIn(A.AGREE, [c['text'] for c in A.criteria(ORG, {'ship': FILES['ship']})])  # one file cannot contradict itself
        self.reply['criteria'][2] = {'id': 'c3', 'verdict': 'fail', 'proof': 'speed 300 in one, 400 in the other', 'fix': 'Use 300.', 'file': 'ship.gd'}
        out = self.judge()
        self.assertEqual((out['status'], list(A.fixes(ORG, out))), ('revise', ['ship']))

    def test_only_what_can_be_photographed_needs_a_picture(self):
        tests = {**self.reports['godot'], 'pictures': [], 'steps': [{'id': 'a.test.mjs', 'passed': True, 'detail': '9 tests ran in isolation'}]}
        self.reports = {'unit-tests': tests, 'python-service': tests}
        self.reply['scores'].pop('visual', None)
        out = self.judge()
        self.assertEqual((out['status'], sorted(out['scores'])), ('sample-passed', ['experience', 'function']), out)
        self.reports = {'godot': tests}
        self.assertEqual(self.judge()['missing'], ['score-visual'])

    def test_a_failed_step_goes_to_the_script_that_handles_it(self):
        def found(*steps, errors=None):
            return A.culprits(ORG, FILES, {**self.reports['godot'], 'errors': errors or {}, 'steps': list(steps)})
        self.assertEqual(list(found({'id': 'go', 'passed': False, 'detail': 'player.velocity: 0 -> 0'})), ['ship'])
        self.assertEqual(list(found({'id': 'stop', 'passed': False, 'detail': 'not in the project: brake'})), ['project'])
        self.assertEqual(list(found({'id': 'go', 'passed': False, 'detail': 'not in the project: node in group player with velocity'})), ['main'])
        self.assertEqual(list(found(errors={'ship.gd': ['Parse Error (line 3)']})), ['ship'])


class ConsultTests(ProjectCase):
    def worker(self, *answers):
        from aifactory.adapters.strata import StrataResult
        left = list(answers)

        class Worker:
            model, vision, calls = 'claude-opus-5-6', True, 0

            def chat(self, *_, **__):
                Worker.calls += 1
                status, text = left.pop(0)
                return StrataResult(status, text, 1, metrics={'prompt_tokens': 5, 'completion_tokens': 1})
        return Worker()

    def test_an_answer_is_asked_once_and_an_unknown_outcome_is_never_repeated_by_itself(self):
        worker = self.worker(('quota-exhausted', None), ('proposed', 'yes'), ('timeout', None), ('proposed', 'late'))
        ask = lambda prompt, **more: consult.ask(self.ws, 'hr-skills-scout', 'test', prompt, role='a tester', worker=worker, **more)
        with self.assertRaises(consult.ConsultError) as refused: ask('one')
        self.assertFalse(refused.exception.sent)
        self.assertEqual(ask('one')[0], 'yes'); self.assertEqual(ask('one')[0], 'yes'); self.assertEqual(worker.calls, 2)
        for _ in range(2):
            with self.assertRaises(consult.ConsultError) as unknown: ask('two')
            self.assertTrue(unknown.exception.sent)
        self.assertEqual(worker.calls, 3); self.assertEqual(ask('two', again=True)[0], 'late')
        receipts = consult.listing(self.ws)
        self.assertEqual({r['outcome'] for r in receipts}, {'answered'}); self.assertNotIn('one', json.dumps([r['purpose'] for r in receipts]))
        self.assertTrue(all(r['prompt_sha256'] and 'prompt' not in r for r in receipts))


class PictureTests(unittest.TestCase):
    def test_the_phone_never_falls_out_of_the_pictures(self):
        names = [f'/x/shop-{n:02}-step.png' for n in range(20)] + ['/x/shop-99-phone-end.png', '/x/shop-99-phone.png']
        seen = A._choose({'chromium': {'pictures': names}})
        self.assertEqual(len(seen), 8); self.assertEqual((seen[0], seen[-2:]), (names[0], names[-2:])); self.assertEqual(seen, sorted(seen))
        self.assertEqual(A._choose({'chromium': {'pictures': names[:5]}}), names[:5])
        self.assertEqual(len(A._choose({'godot': {'pictures': names[:20]}})), 8)


if __name__ == '__main__':
    unittest.main()
