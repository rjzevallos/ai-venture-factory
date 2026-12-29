"""Venture v1 flow with mocked Swift transport; no attempt here is live inference or acceptance."""
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from aifactory import local_workflow, venture
from aifactory.adapters.strata import StrataAdapter, StrataResult
from aifactory.authorization import authorize
from aifactory.broker.isolation import ProbeResult

IDEA = 'Una app ficticia que ayuda a talleres de bicicletas a reservar revisiones por WhatsApp.'
SOURCES = {'query': 'bike repair booking software market', 'provider': 'exa', 'sources': [
    {'url': 'https://example.org/report-a', 'title': 'Fictional bike service survey',
     'excerpt': 'A fictional survey reports that small bicycle repair shops schedule most service visits by phone and messaging apps.'},
    {'url': 'https://example.com/tool-b', 'title': 'Fictional booking tool overview',
     'excerpt': 'A fictional overview lists generic appointment tools used by repair shops and notes limited messaging integration.'},
    {'url': 'https://example.net/c', 'title': 'Fictional cycling trends note',
     'excerpt': 'A fictional note describes growth of urban cycling and more frequent maintenance needs for commuter bicycles.'},
]}


def reply(_self, _ws, prompt, _budget):
    ids = json.loads(re.search(r'"citation_ids":(\[[^\]]*\])', prompt).group(1))
    cited = [i for i in ids if i != 'idea'][:1] or ['idea']
    body = {'items': [{'claim': f'Draft statement {n} <script>x</script>', 'evidence_ids': cited} for n in range(3)]}
    return StrataResult('proposed', json.dumps(body), 60,
                        metrics={'prompt_tokens': 900, 'completion_tokens': 60, 'finish_reason': 'stop'})


class VentureTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.ws = authorize(self.root, self.root, scope='prototype', origin='direct', synthetic=True)
        guard = patch('aifactory.adapters.strata._SHARED_ROOT', self.root / 'shared')
        guard.start(); self.addCleanup(guard.stop)
        self.engram = patch.object(venture, '_remember', return_value='saved')
        self.saved = self.engram.start(); self.addCleanup(self.engram.stop)

    def started(self):
        state = venture.create(self.ws, IDEA)
        venture.add_evidence(self.ws, state['slug'], SOURCES)
        return state['slug']

    def test_idea_creates_slug_and_rejects_unsafe_sources(self):
        state = venture.create(self.ws, IDEA)
        self.assertRegex(state['slug'], r'^app-ficticia-ayuda-[0-9a-f]{6}$')
        self.assertEqual(venture.create(self.ws, IDEA)['created_at'], state['created_at'])
        for bad in ({'url': 'http://example.org', 'title': 'Plain', 'excerpt': 'x' * 80},
                    {'url': 'https://user:pw@example.org', 'title': 'Creds', 'excerpt': 'x' * 80},
                    {'url': 'https://example.org', 'title': 'Short', 'excerpt': 'too short'}):
            with self.assertRaises(venture.VentureError):
                venture.add_evidence(self.ws, state['slug'], {'query': 'q test', 'sources': [bad]})
        with self.assertRaisesRegex(venture.VentureError, 'two real research sources'):
            venture.add_evidence(self.ws, state['slug'], {'query': 'q test', 'sources': SOURCES['sources'][:1]})  # recorded; one is not enough to plan
            venture.plan(self.ws, state['slug'])

    def test_template_plan_is_accepted_by_existing_validator_and_freezes_research(self):
        slug = self.started()
        plan = venture.plan(self.ws, slug)
        self.assertEqual(len(plan['tasks']), 8)
        self.assertEqual({t['harness'] for t in plan['tasks']}, {'startup', 'software', 'marketing'})
        self.assertEqual(set(local_workflow._parse(self.ws, plan)), {t[0] for t in venture.TEMPLATE})
        self.assertNotIn('https://', json.dumps(plan['artifacts']))  # URLs stay in the evidence book
        self.assertEqual(venture.plan(self.ws, slug), plan)
        with self.assertRaisesRegex(venture.VentureError, 'frozen'):
            venture.add_evidence(self.ws, slug, SOURCES)

    @patch.object(StrataAdapter, '_chat', autospec=True, side_effect=reply)
    def test_full_flow_verifies_traceability_report_and_usage(self, chat):
        slug = self.started()
        view = venture.run(self.ws, slug, simulated=True)
        self.assertEqual(view['state'], 'proposal-only')
        self.assertEqual(chat.call_count, 8)
        out = venture.collect(self.ws, slug, simulated=True)
        self.assertEqual(out['verification'], 'passed', out['checks'])
        folder = self.root / 'ventures' / slug
        report = (folder / 'report.html').read_text()
        self.assertNotIn('<script>', report)
        self.assertIn('&lt;script&gt;', report)
        self.assertEqual(venture.validate_venture_report(folder / 'report.html', SOURCES['sources'] and
                                                         json.loads((folder / 'evidence.json').read_text())['sources']), [])
        trace = json.loads((folder / 'traceability.json').read_text())
        self.assertIn('https://example.org/report-a', {e['url'] for row in trace for e in row['evidence']})
        usage = json.loads((folder / 'usage.json').read_text())
        self.assertEqual(usage['totals']['completion_tokens'], 480)
        self.assertEqual(usage['evidence'], 'simulated')
        for name in ('business.md', 'requirements.md', 'technical-proposal.md', 'marketing.md', 'research.md'):
            self.assertIn('Draft statement', (folder / name).read_text() + ('Draft statement' if name == 'research.md' else ''))
        self.saved.assert_called_once()
        self.assertEqual(venture.status(self.ws, slug)['stage'], 'collected')

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_idea_only_citations_fail_verification_and_block_approval(self, chat):
        chat.return_value = StrataResult('proposed', json.dumps({'items': [
            {'claim': 'Restated idea', 'evidence_ids': ['idea']}] * 1 + [{'claim': 'Second', 'evidence_ids': ['idea']}]}),
            20, metrics={'completion_tokens': 20, 'finish_reason': 'stop'})
        slug = self.started()
        venture.run(self.ws, slug, simulated=True)
        out = venture.collect(self.ws, slug, simulated=True)
        self.assertEqual(out['verification'], 'failed')
        self.assertFalse(next(c for c in out['checks'] if c['check'] == 'research-backed')['passed'])
        with self.assertRaisesRegex(venture.VentureError, 'passing verification'):
            venture.approve(self.ws, slug, 'APPROVE MVP x')

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_truncated_task_blocks_and_revision_keeps_the_old_workflow(self, chat):
        chat.side_effect = [reply(None, None, '"citation_ids":["idea","e1"]', 0),
                            StrataResult('blocked', None, 0, metrics={'completion_tokens': 2048, 'finish_reason': 'length'})]
        slug = self.started()
        with self.assertRaisesRegex(venture.VentureError, 'not terminally blocked'):
            venture.plan(self.ws, slug)
            venture.plan(self.ws, slug, revise=True, simulated=True)
        view = venture.run(self.ws, slug, simulated=True)
        self.assertEqual(view['state'], 'blocked')
        self.assertEqual(chat.call_count, 2)  # the truncated task is never replayed
        first = venture.status(self.ws, slug)['workflow_id']
        chat.side_effect = reply
        venture.plan(self.ws, slug, revise=True, simulated=True)
        state = venture.status(self.ws, slug)
        self.assertEqual(state['workflow_id'], f'{first}-r2')
        self.assertEqual(state['superseded_workflows'], [first])
        self.assertTrue((self.root / 'ventures' / slug / f'plan-{first}.json').is_file())
        self.assertTrue((venture.workflow_dir(self.ws, first, True) / 'checkpoint.json').is_file())
        venture.run(self.ws, slug, simulated=True)
        self.assertEqual(venture.collect(self.ws, slug, simulated=True)['verification'], 'passed')

    @patch.object(StrataAdapter, '_chat', autospec=True, side_effect=reply)
    def test_collect_refuses_a_plan_that_differs_from_the_executed_workflow(self, _chat):
        slug = self.started()
        venture.run(self.ws, slug, simulated=True)
        path = self.root / 'ventures' / slug / 'plan.json'
        plan = json.loads(path.read_text()); plan['tasks'][0]['objective'] = 'Tampered objective.'
        path.write_text(json.dumps(plan))
        with self.assertRaises(venture.VentureError):
            venture.collect(self.ws, slug, simulated=True)

    @patch.object(StrataAdapter, '_chat', autospec=True, side_effect=reply)
    def test_build_requires_bound_founder_phrase_and_isolation(self, _chat):
        slug = self.started()
        venture.run(self.ws, slug, simulated=True)
        out = venture.collect(self.ws, slug, simulated=True)
        with self.assertRaisesRegex(venture.VentureError, 'approval phrase first'):
            venture.build(self.ws, slug, probe=lambda: ProbeResult('observed', 'offline-probe-passed'))
        with self.assertRaisesRegex(venture.VentureError, 'exactly'):
            venture.approve(self.ws, slug, f'APPROVE MVP {slug}')
        phrase = f'APPROVE MVP {slug} {out["deliverables_sha256"][:12]}'
        venture.approve(self.ws, slug, phrase)
        blocked = venture.build(self.ws, slug, probe=lambda: ProbeResult('blocked', 'isolation-checks-failed', ('restricted_mounts',)))
        self.assertEqual(venture.status(self.ws, slug)['stage'], 'build-blocked')
        self.assertEqual(blocked['failed_checks'], ['restricted_mounts'])
        self.assertIn('never executed', blocked['next'])
        deliverables = self.root / 'ventures' / slug / 'deliverables.json'
        data = json.loads(deliverables.read_text()); data['sha256'] = '0' * 64
        deliverables.write_text(json.dumps(data))
        with self.assertRaisesRegex(venture.VentureError, 'does not match'):
            venture.build(self.ws, slug, probe=lambda: ProbeResult('observed', 'offline-probe-passed'))
        # The digest is recomputed, so changed drafts under an unchanged digest do not pass either.
        data['sha256'] = out['deliverables_sha256']; data['proposals']['st-market'] = 'f' * 64
        deliverables.write_text(json.dumps(data))
        with self.assertRaisesRegex(venture.VentureError, 'does not match'):
            venture.require_build_approval(self.ws, slug, f'b-{slug}')

    # --- recovery, attribution and wording found by the first review and the trial Directors ---------------------

    def collected(self, chat):
        chat.side_effect = reply
        slug = self.started()
        venture.run(self.ws, slug, simulated=True)
        return slug, venture.collect(self.ws, slug, simulated=True)

    def approved(self, chat):
        slug, out = self.collected(chat)
        phrase = f'APPROVE MVP {slug} {out["deliverables_sha256"][:12]}'
        venture.approve(self.ws, slug, phrase)
        return slug, phrase

    def report(self, slug):
        return (self.root / 'ventures' / slug / 'report.html').read_text()

    def refusing(self, chat, reason):
        """The worker refuses before generating anything, as the subscription CLI does."""
        chat.side_effect = lambda *_: StrataResult(reason, None, 0, metrics={})
        return patch.object(local_workflow.core, 'REFUSALS', frozenset({reason}))

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_a_blocked_venture_can_still_be_revised_after_collecting_it(self, chat):
        def last_fails(_self, ws, prompt, budget):
            if chat.call_count == 8:
                raise local_workflow.LocalFailure('local-output-truncated')  # a known, finished result
            return reply(_self, ws, prompt, budget)
        chat.side_effect = last_fails
        slug = self.started()
        self.assertEqual(venture.run(self.ws, slug, simulated=True)['state'], 'blocked')
        self.assertEqual(venture.collect(self.ws, slug, simulated=True)['verification'], 'failed')
        self.assertIn('--revise', venture.next_step(self.ws, venture.load(self.ws, slug), simulated=True))
        self.assertNotIn('APPROVE MVP', self.report(slug))
        chat.side_effect = reply
        venture.plan(self.ws, slug, revise=True, simulated=True)
        self.assertEqual(venture.load(self.ws, slug)['workflow_id'], f'v-{slug}-r2')
        venture.run(self.ws, slug, simulated=True)
        self.assertEqual(venture.collect(self.ws, slug, simulated=True)['verification'], 'passed')
        with self.assertRaisesRegex(venture.VentureError, 'can be revised'):  # accepted work is never thrown away
            venture.plan(self.ws, slug, revise=True, simulated=True)

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_a_generation_that_was_sent_and_lost_is_never_sent_again_by_a_revision(self, chat):
        for reason in sorted(venture.UNCERTAIN):
            with self.subTest(reason=reason):
                chat.side_effect = local_workflow.LocalFailure(reason)
                slug = venture.create(self.ws, f'{IDEA} {reason}')['slug']
                venture.add_evidence(self.ws, slug, SOURCES)
                self.assertEqual(venture.run(self.ws, slug, simulated=True)['state'], 'blocked')
                calls = chat.call_count
                with self.assertRaisesRegex(venture.VentureError, 'unknown result'):
                    venture.plan(self.ws, slug, revise=True, simulated=True)
                self.assertEqual(chat.call_count, calls)
                venture.plan(self.ws, slug, revise=True, discard_unknown=True, simulated=True)

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_an_approval_without_a_valid_founder_record_can_be_given_again(self, chat):
        slug, phrase = self.approved(chat)
        with self.assertRaisesRegex(venture.VentureError, 'already approved'):
            venture.approve(self.ws, slug, phrase)
        record = self.root / 'ventures' / slug / 'approval.json'
        stale = {'slug': slug, 'scope': 'mvp-build', 'deliverables_sha256': 'f' * 64}
        for damage in (record.unlink, *(lambda text=text: record.write_text(text) for text in ('{}', '[]', 'not json', json.dumps(stale)))):
            damage()
            with self.assertRaises(venture.VentureError):
                venture.require_build_approval(self.ws, slug, f'b-{slug}')
            with self.assertRaisesRegex(venture.VentureError, 'exactly'):
                venture.approve(self.ws, slug, phrase + 'x')
            venture.approve(self.ws, slug, phrase)
            self.assertEqual(venture.require_build_approval(self.ws, slug, f'b-{slug}')['phrase'], phrase)

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_the_approval_covers_the_idea_and_every_practice(self, chat):
        from aifactory import company
        slug, _ = self.approved(chat)
        refused = lambda: self.assertRaisesRegex(venture.VentureError, 'does not match')
        path = self.root / 'ventures' / slug / 'venture.json'
        state = json.loads(path.read_text())
        path.write_text(json.dumps({**state, 'idea': 'Another fictional idea that nobody reviewed or approved.'}))
        with refused():
            venture.require_build_approval(self.ws, slug, f'b-{slug}')
        path.write_text(json.dumps(state))
        for eid in ('startup-market-analyst', 'software-backend-developer'):  # one writes drafts, one writes the build
            forged = company.load()
            next(e for e in forged['employees'] if e['id'] == eid)['practice'] = 'Forged practice.'
            with patch.object(company, 'load_for', return_value=forged), refused():
                venture.require_build_approval(self.ws, slug, f'b-{slug}')
        venture.require_build_approval(self.ws, slug, f'b-{slug}')
        deliverables = path.with_name('deliverables.json')  # a record of the previous format did not cover them
        old = {k: v for k, v in json.loads(deliverables.read_text()).items() if k not in ('idea_sha256', 'staff')}
        deliverables.write_text(json.dumps(old))
        with refused():
            venture.require_build_approval(self.ws, slug, f'b-{slug}')

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_a_paused_build_keeps_the_approval_and_says_why(self, chat):
        slug, _ = self.approved(chat)
        with self.refusing(chat, 'quota-exhausted'):
            out = venture.build(self.ws, slug, probe=lambda: ProbeResult('observed', 'offline-probe-passed'),
                                runner=lambda *a, **k: self.fail('nothing to run'), simulated=True)
        self.assertEqual((out['stage'], out['status']), ('approved', 'generation-paused'))
        self.assertEqual(out['stopped'], {'task_id': 'mvp-spec', 'state': 'paused', 'reason': 'quota-exhausted', 'profile': 'local'})
        self.assertIn('quota', out['next'])
        results = json.loads((self.root / 'ventures' / slug / 'build/results.json').read_text())
        self.assertEqual((results['status'], results['stopped']['reason']), ('generation-paused', 'quota-exhausted'))
        self.assertIn('el modelo no tiene cuota ahora', self.report(slug))
        self.assertNotIn('did not pass', venture.next_step(self.ws, venture.load(self.ws, slug)))

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_an_unknown_build_result_is_named_instead_of_failed_checks(self, chat):
        slug, _ = self.approved(chat)
        chat.side_effect = local_workflow.LocalFailure('timeout')
        out = venture.build(self.ws, slug, probe=lambda: ProbeResult('observed', 'offline-probe-passed'), simulated=True)
        self.assertEqual((out['stage'], out['status'], out['stopped']['reason']), ('build-failed', 'generation-incomplete', 'timeout'))
        self.assertIn('mvp-spec', out['next']); self.assertIn('timeout', out['next'])
        self.assertNotIn('did not pass', out['next'])

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_unfinished_ventures_are_refused_with_their_reason(self, chat):
        slug = self.started()
        venture.plan(self.ws, slug)
        with self.assertRaisesRegex(venture.VentureError, 'has not run'):
            venture.collect(self.ws, slug, simulated=True)
        with self.refusing(chat, 'login-required'):
            self.assertEqual(venture.run(self.ws, slug, simulated=True)['state'], 'paused')
        with self.assertRaisesRegex(venture.VentureError, 'paused at st-market.*login-required') as caught:
            venture.collect(self.ws, slug, simulated=True)
        self.assertNotIn('validation', str(caught.exception))
        shown = venture.status(self.ws, slug, simulated=True)
        self.assertEqual((shown['stage'], shown['workflow']['state'], shown['workflow']['stopped']['reason']),
                         ('planned', 'paused', 'login-required'))
        chat.side_effect = local_workflow.LocalFailure('timeout')
        venture.run(self.ws, slug, simulated=True)
        with self.assertRaisesRegex(venture.VentureError, 'blocked at st-market.*timeout.*--revise'):
            venture.collect(self.ws, slug, simulated=True)

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_an_uncertain_attempt_is_not_told_to_resume(self, chat):
        chat.side_effect = KeyboardInterrupt
        slug = self.started()
        with self.assertRaises(KeyboardInterrupt):
            venture.run(self.ws, slug, simulated=True)
        with self.assertRaisesRegex(venture.VentureError, 'st-market.*unknown result.*never repeated') as caught:
            venture.plan(self.ws, slug, revise=True, simulated=True)
        self.assertNotIn('resume it', str(caught.exception))
        self.assertIn(f' plan {slug} --revise --discard-unknown', str(caught.exception))  # a command that can be copied
        # Only the founder gives it up, outside a session; the old workflow and its unknown attempt stay recorded.
        with patch.dict('os.environ', {'FACTORY_SESSION': 'p-1'}), self.assertRaisesRegex(ValueError, 'founder only'):
            venture.plan(self.ws, slug, revise=True, discard_unknown=True, simulated=True)
        old = venture.load(self.ws, slug)['workflow_id']
        kept = (venture.workflow_dir(self.ws, old, True) / 'checkpoint.json').read_bytes()
        built = venture.plan(self.ws, slug, revise=True, discard_unknown=True, simulated=True)
        self.assertNotEqual(built['workflow_id'], old)
        self.assertEqual((venture.workflow_dir(self.ws, old, True) / 'checkpoint.json').read_bytes(), kept)

    def test_two_excerpts_of_one_page_are_kept_and_count_as_one_page(self):
        slug = venture.create(self.ws, IDEA)['slug']
        page = SOURCES['sources'][0]
        second = {**page, 'excerpt': 'A second fictional passage of the same page: owners lose about one visit a week to missed calls.'}
        book = venture.add_evidence(self.ws, slug, {**SOURCES, 'sources': [page, second, page]})
        self.assertEqual([s['id'] for s in book['sources']], ['e1', 'e2'])
        self.assertEqual(book['skipped'], [{'url': page['url'], 'reason': 'this excerpt is already recorded'}])
        self.assertNotIn('skipped', json.loads((self.root / 'ventures' / slug / 'evidence.json').read_text()))
        with self.assertRaisesRegex(venture.VentureError, 'two real research sources'):  # still two different pages
            venture.plan(self.ws, slug)
        venture.add_evidence(self.ws, slug, SOURCES)
        self.assertEqual(len(venture.plan(self.ws, slug)['tasks']), 8)

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_the_report_follows_the_stage_and_shows_the_repository_commands(self, chat):
        slug, out = self.collected(chat)
        phrase = f'APPROVE MVP {slug} {out["deliverables_sha256"][:12]}'
        command = f'python3 -B -m aifactory.venture --legacy-repo approve {slug} --phrase "{phrase}"'
        self.assertEqual(out['approval'], {'phrase': phrase, 'command': command})
        self.assertIn(f'<code>{command}</code>', self.report(slug))
        self.assertIn('Listo para que lo revises', self.report(slug))  # the fictional idea is written in Spanish
        done = venture.approve(self.ws, slug, phrase)
        self.assertIn('build', done['next'])
        self.assertIn('Aprobado; todavía sin construir', self.report(slug))
        self.assertNotIn('Listo para que lo revises', self.report(slug)); self.assertNotIn('APPROVE MVP', self.report(slug))
        self.assertNotIn('approval', venture.collect(self.ws, slug, simulated=True))
        venture.build(self.ws, slug, probe=lambda: ProbeResult('blocked', 'isolation-checks-failed', ()))
        self.assertIn('no hay aislamiento', self.report(slug))

    def test_the_title_never_cuts_a_sentence_in_two(self):
        for product, title in (('Tesela (working name): modular trays that join with a hidden key and are sold online', 'Tesela'),
                               ('A booking service that creates, moves and cancels appointments', 'A booking service that creates, moves and cancels appointments'),
                               ('Kit. It teaches tides', 'Kit. It teaches tides'), ('word ' * 60, 'word ' * 21 + 'word...')):
            self.assertEqual(venture._name(product), title)

    def test_usage_names_the_model_of_each_attempt_not_the_active_one(self):
        def attempt(model, tokens, kind='initial', profile=None, outcome='accepted'):
            return {'kind': kind, 'outcome': outcome, 'model': model, 'profile': profile,
                    'metrics': {'prompt_tokens': 10, 'completion_tokens': tokens, 'latency_seconds': 1.0}}

        def row(name, *attempts, **extra):
            return {'task_id': name, 'harness': 'startup', 'state': 'proposed', 'attempts': list(attempts), **extra}
        refused = {'kind': 'repair', 'outcome': 'blocked', 'model': 'model-three', 'metrics': {}}
        usage = venture._usage({
            'configured_model': 'active-model', 'evidence': 'local-ledger', 'usage': {},
            'tasks': [row('a', attempt('model-one', 5)), row('c', attempt(None, 3, profile='local')), row('d', attempt(None, 2)),
                      row('b', attempt('model-two', 7, outcome='rejected'), attempt('model-two', 8, 'repair'), repair_attempts=1),
                      {'task_id': 'e', 'harness': 'startup', 'state': 'pending'}],
            'pauses': [{'task_id': 'a', 'attempts': [attempt('model-two', 4, outcome='rejected'), refused]}]})
        self.assertNotIn('active-model', json.dumps(usage))
        self.assertEqual({m: (r['attempts'], r['completion_tokens']) for m, r in usage['models'].items()}, {
            'model-two': (3, 19), 'model-one': (1, 5), 'qwen4-35b-a3b-swift-gsq-rco-iq3_s': (1, 3), 'not recorded': (1, 2)})
        rows = {r['task_id']: r for r in usage['per_task']}
        self.assertEqual(sorted(rows['a']['models']), ['model-one', 'model-two'])
        self.assertEqual((rows['a']['completion_tokens'], rows['b']['models']['model-two']['repairs'], rows['e']['models']), (9, 1, {}))


if __name__ == '__main__':
    unittest.main()
