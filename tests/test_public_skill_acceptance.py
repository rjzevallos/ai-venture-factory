"""Deterministic skill selection, method construction and containment in the public runtime."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from aifactory import company, local_workflow, organization, projects, quality, venture


class PublicSkillAcceptanceTests(unittest.TestCase):
    def test_quality_fallback_uses_the_exported_method_for_an_older_project(self):
        with TemporaryDirectory() as d:
            project = projects.create(Path(d))
            data = company.load_for(project.workspace())
            data['employees'] = [person for person in data['employees'] if person['id'] != 'quality-visual']
            text, rows = quality._method(project.workspace(), data, 'quality-visual')
            [row] = rows
            self.assertEqual(row[0], 'factory/quality-visual')
            self.assertEqual(row[2], company.load()['skills'][row[0]]['sha256'])
            self.assertTrue(text)

    def test_catalog_assignment_builds_only_verified_project_local_methods(self):
        with TemporaryDirectory() as d:
            a, b = [projects.create(Path(d)) for _ in range(2)]
            catalog = company.load_for(a.workspace())
            self.assertEqual(len(catalog['skills']), 30)
            self.assertEqual({value['status'] for value in company.verify_skills(catalog, a.root).values()}, {'verified'})
            people = company.staff(catalog)
            effective = {sid for person in people for sid in company.effective_skills(catalog, person)}
            self.assertEqual(effective, set(catalog['skills']))
            texts = organization.method_texts(a.workspace(), catalog, [row['id'] for row in people])
            directly_assigned = {sid for person in people for sid in person['skills']}
            self.assertEqual(len(directly_assigned), 25)
            for person in people:
                for sid in person['skills']:
                    with self.subTest(role=person['id'], method=sid):
                        self.assertIn(f'Method reference from skill {sid} ', texts[person['id']][1])
            sid = 'factory/quality-visual'
            before = json.dumps(company.load_for(b.workspace()), sort_keys=True)
            a_file = a.root / catalog['skills'][sid]['path']
            a_file.write_text('The isolated A project has changed this method.\n')
            self.assertNotEqual(company.verify_skills(catalog, a.root)[sid]['status'], 'verified')
            with self.assertRaisesRegex(ValueError, 'no verified skill'):
                organization.method_texts(a.workspace(), catalog, ['quality-visual'])
            self.assertEqual(json.dumps(company.load_for(b.workspace()), sort_keys=True), before)
            good = company.load_for(b.workspace())
            self.assertIn(f'Method reference from skill {sid}', organization.method_texts(b.workspace(), good, ['quality-visual'])['quality-visual'][1])

    def test_default_project_plan_delivers_the_selected_method_without_making_it_evidence(self):
        with TemporaryDirectory() as d:
            project = projects.create(Path(d))
            ws = project.workspace()
            slug = venture.create(ws, 'A fictional index for paper notebooks')['slug']
            venture.add_evidence(ws, slug, {'query': 'synthetic project evidence', 'provider': 'manual', 'sources': [
                {'title': f'Fixture {name}', 'url': f'https://example.org/{name}',
                 'excerpt': f'Synthetic fixture {name} describes finding notebooks by subject and return date in the local index.'}
                for name in ('one', 'two')]})
            plan = venture.plan(ws, slug)
            self.assertEqual(len(plan['tasks']), 8)
            for task in plan['tasks']:
                with self.subTest(task=task['task_id']):
                    only_input = set(task['input_artifacts']) - set(task['evidence_references'])
                    self.assertEqual(len(only_input), 1)
                    method, = only_input
                    self.assertIn('Method reference from skill factory/', plan['artifacts'][method]['text'])
                    prompt = local_workflow._draft_context(task, plan, [])
                    self.assertIn(plan['artifacts'][method]['text'].split(':', 1)[0], prompt)
                    self.assertNotIn(method, task['evidence_references'])
            self.assertEqual(venture.plan(ws, slug), plan)

    def test_default_project_with_maximum_sources_still_fits_when_seo_is_requested(self):
        with TemporaryDirectory() as d:
            ws = projects.create(Path(d)).workspace()
            slug = venture.create(ws, 'A fictional index for paper notebooks')['slug']
            venture.add_evidence(ws, slug, {'query': 'synthetic project evidence', 'provider': 'manual', 'sources': [
                {'title': f'Fixture {x}', 'url': f'https://example.org/{x}',
                 'excerpt': f'Synthetic exhibit {x}. ' + ('citation detail for a safe local fixture. ' * 14)[:485]}
                for x in range(venture.MAX_SOURCES)]})
            venture.staff(ws, slug, ['seo'])
            plan = venture.plan(ws, slug)
            self.assertEqual(len(plan['tasks']), 9)
            self.assertLessEqual(local_workflow.plan_size(plan), local_workflow.PLAN_LIMIT)
            [seo] = [row for row in plan['tasks'] if row['task_id'] == 'mk-seo']
            method, = set(seo['input_artifacts']) - set(seo['evidence_references'])
            self.assertIn('factory/search-optimisation', plan['artifacts'][method]['text'])

    def test_existing_project_can_plan_without_using_a_drifted_method(self):
        with TemporaryDirectory() as d:
            project = projects.create(Path(d))
            ws = project.workspace()
            catalog = company.load_for(ws)
            (project.root / catalog['skills']['factory/market-research']['path']).write_text('Unverified edit.\n')
            slug = venture.create(ws, 'A fictional index for paper notebooks')['slug']
            venture.add_evidence(ws, slug, {'query': 'synthetic project evidence', 'provider': 'manual', 'sources': [
                {'title': f'Fixture {x}', 'url': f'https://example.org/{x}',
                 'excerpt': f'Synthetic exhibit {x} describes the local catalog of a fictional public notebook collection.'}
                for x in ('one', 'two')]})
            plan = venture.plan(ws, slug)
            [market] = [row for row in plan['tasks'] if row['task_id'] == 'st-market']
            self.assertEqual(market['input_artifacts'], market['evidence_references'])
            self.assertNotIn('Unverified edit', json.dumps(plan))
            [competitor] = [row for row in plan['tasks'] if row['task_id'] == 'st-competition']
            self.assertEqual(len(set(competitor['input_artifacts']) - set(competitor['evidence_references'])), 1)
