"""Four different ideas through the whole factory. The research, organisation, methods, drafts and files in
tests/fixtures/ideas were produced by four independent Opus Directors in rehearsal; here they are replayed, so the
employees' model is simulated while planning, checkpoints, profile switch, validation, approval, isolated build and
office events are the real ones."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from aifactory import organization, profiles, project_memory, project_skills, projects, skill_acquisition, toolchains, venture
from aifactory.adapters.claude_cli import ClaudeWorker
from aifactory.adapters.strata import StrataAdapter, StrataResult
from tests.test_organization import covers

FIXTURES = Path(__file__).parent / 'fixtures' / 'ideas'
IDEAS = ('videogame', 'architecture', 'physical-shop', 'undefined')
METRICS = {'latency_seconds': 1.0, 'finish_reason': 'stop', 'prompt_tokens': 10, 'completion_tokens': 10}


class Employees:
    """Answers each prompt with what that employee wrote in rehearsal; can refuse one task once for lack of quota."""
    def __init__(self, data):
        rows = [(r['id'], r['objective'], json.dumps(data['drafts'][r['id']], ensure_ascii=False)) for r in data['proposal']['tasks']]
        rows += [(r['id'], r['objective'], f"```\n{data['files'][r['id']]}\n```") for r in data['proposal']['deliverables']]
        self.rows, self.calls, self.refuse = rows, [], None

    def __call__(self, who, prompt):
        name, _, text = next(row for row in self.rows if any(json.dumps(row[1], ensure_ascii=a)[1:-1] in prompt.replace('\\\\', '\\')
                                                            or row[1] in prompt for a in (True, False)))
        self.calls.append((who, name))
        if name == self.refuse:
            self.refuse = None
            return StrataResult('quota-exhausted')
        return StrataResult('proposed', text, 10, metrics=METRICS)


class FourIdeasTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.master = Path(os.path.realpath(scratch.name)) / 'ai-venture-factory'
        self.master.mkdir()
        self.staff = {}
        for target in (patch('aifactory.adapters.strata._SHARED_ROOT', self.master / 'shared-infra'),
                       patch.object(ClaudeWorker, 'chat', lambda _, ws, prompt, budget, system=None, images=(): self.staff[ws.root]('opus', prompt)),
                       patch.object(StrataAdapter, '_chat', lambda _, ws, prompt, budget: self.staff[ws.root]('local', prompt))):
            target.start(); self.addCleanup(target.stop)

    def prepare(self, key):
        data = json.loads((FIXTURES / f'{key}.json').read_text())
        project = projects.create(self.master, label=key, profile='opus')
        ws = project.workspace()
        self.staff[ws.root] = Employees(data)
        slug = venture.create(ws, data['idea'])['slug']
        venture.add_evidence(ws, slug, {'query': 'rehearsal', 'provider': 'exa', 'sources': data['evidence']})
        out = organization.propose(ws, slug, {**data['proposal'], 'covers': covers(data['proposal'])})  # recorded before topics existed
        for skill in data['skills']:
            for person in skill['employee']:
                self.assertEqual(skill_acquisition.author(project, skill['skill'], skill['content'], person)['status'], 'installed', skill['skill'])
        return data, project, ws, slug, out

    # OpenSCAD opens these models for real: the walls of this one touch without closing the solid, so it cannot be printed.
    # Without OpenSCAD on this machine nobody finds it, and the model stays at the level that its structure proves.
    DEFECTS = {'architecture': ('model-parametric',)} if toolchains.status('openscad')['state'] == toolchains.READY else {}

    @staticmethod
    def accept(ws, org, files, texts, reports, **_):
        """Stands for the evaluator, who is tested on its own: this rehearsal is about the four companies."""
        return {'status': 'sample-passed', 'reviewer': 'hr-talent-evaluator', 'criteria': [], 'scores': {}, 'problems': [], 'failed': [], 'missing': [], 'artifact': 'a' * 64}

    @staticmethod
    def oversized(data):
        return [ident for ident, text in data['files'].items() if len(text.encode()) > 6_000]

    def finish(self, key):
        data, project, ws, slug, out = self.prepare(key)
        staff, tasks = self.staff[ws.root], [r['id'] for r in data['proposal']['tasks']]
        staff.refuse = tasks[len(tasks) // 2]
        self.assertEqual(venture.run(ws, slug)['state'], 'paused')
        done = [name for _, name in staff.calls[:-1]]
        profiles.switch(ws, 'local', 'the subscription ran out')
        venture.run(ws, slug)
        # Every task was generated once; only the refused one was asked again, by the other profile.
        self.assertEqual(sorted(name for _, name in staff.calls), sorted([*tasks, tasks[len(tasks) // 2]]))
        self.assertEqual({who for who, name in staff.calls if name in done}, {'opus'})
        collected = venture.collect(ws, slug)
        self.assertEqual(venture.load(ws, slug)['verification'], 'passed', collected)
        with self.assertRaises(ValueError):
            venture.build(ws, slug)  # nothing is built without the founder
        venture.approve(ws, slug, f'APPROVE MVP {slug} {collected["deliverables_sha256"][:12]}')
        built = venture.build(ws, slug, judge=self.accept)  # still under the small profile
        if built['status'] == 'generation-paused':  # only what the small worker cannot take waits for the other profile
            self.assertEqual(built['stopped']['reason'], 'profile-context-exceeded', built)
            self.paused.append(key)
            before = len(staff.calls)
            self.assertEqual(venture.build(ws, slug, judge=self.accept)['status'], 'generation-paused')
            self.assertEqual(len(staff.calls), before)  # asking again under the same profile sends nothing
            profiles.switch(ws, 'opus', 'quota is back')
            built = venture.build(ws, slug, judge=self.accept)
            again = {name for _, name in staff.calls[before:]} & {name for _, name in staff.calls[:before]}
            # Written again: files refused for their size, and the one the real tool found broken (the fixture answers the same).
            self.assertLessEqual(again, {*self.oversized(data), *self.DEFECTS.get(key, ())})
        return data, project, ws, slug, built

    def test_each_idea_gets_its_own_company_and_reaches_only_the_level_it_proved(self):
        teams, kinds, projects_seen, self.paused = {}, {}, {}, []
        with ThreadPoolExecutor(len(IDEAS)) as pool:  # four separate projects, so nothing is shared
            finished = dict(zip(IDEAS, pool.map(self.finish, IDEAS)))
        for key in IDEAS:
            with self.subTest(idea=key):
                data, project, ws, slug, built = finished[key]
                levels = {row['id']: row['level'] for row in built['deliverables']}
                self.assertEqual(set(levels), {r['id'] for r in data['proposal']['deliverables']})
                tested = {r['id'] for r in data['proposal']['deliverables'] if r['type'].startswith('code/')}
                for ident, level in levels.items():
                    if ident in self.DEFECTS.get(key, ()):
                        self.assertEqual(level, 'generated')  # found by its tool, never called valid
                        continue
                    if level == 'functionally-verified':
                        self.assertIn(ident, tested)
                    self.assertIn(level, ('static-valid', 'functionally-verified'), f'{key} {ident}: {built}')
                if tested and built['status'] != 'build-blocked':  # Bubblewrap is missing in some agent sandboxes
                    self.assertTrue(all(levels[i] == 'functionally-verified' for i in tested), levels)
                teams[key] = {d['id'] for d in data['proposal']['departments']}
                kinds[key] = {r['type'] for r in data['proposal']['deliverables']}
                projects_seen[key] = project
                spool = (project.root / 'floor' / 'events.jsonl').read_text()
                self.assertNotIn(data['idea'][:30], spool)
                self.assertFalse(any(e['excerpt'][:40] in spool for e in data['evidence']))
                project_memory.save(project, f'decision {key}', f'only {key} knows this')
        self.assertEqual(sorted(self.paused), ['architecture', 'videogame'])
        self.assertEqual(len({frozenset(t) for t in teams.values()}), 4, teams)
        self.assertFalse(set.intersection(*teams.values()))
        self.assertGreaterEqual(len({frozenset(k) for k in kinds.values()}), 3, kinds)
        for key, project in projects_seen.items():  # nothing of one project is in another
            others = [k for k in IDEAS if k != key]
            self.assertTrue(project_memory.search(project, key.split('-')[0]))
            self.assertFalse([k for k in others if project_memory.search(project, k.split('-')[0])])
            self.assertFalse(teams[others[0]] & set(project_skills.load(project)['departments']) - teams[key])
            self.assertEqual(len(list((project.root / 'ventures').iterdir())), 1)


if __name__ == '__main__':
    unittest.main()
