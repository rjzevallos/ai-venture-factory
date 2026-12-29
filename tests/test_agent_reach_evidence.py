from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from aifactory import projects, settings, venture


class AgentReachEvidenceTests(unittest.TestCase):
    def test_import_requires_an_admitted_public_channel_and_preserves_provenance(self):
        with TemporaryDirectory() as d:
            project = projects.create(Path(d), profile='codex')
            ws = project.workspace()
            slug = venture.create(ws, 'Synthetic public project research example')['slug']
            source = {'url': 'https://github.com/example/project', 'title': 'A public project',
                      'excerpt': 'A public code example for verifying the provenance fields of research evidence.'}
            data = {'query': 'public example', 'provider': 'agent-reach', 'channel': 'github',
                    'revision': 'af15a76c4a1debb6246e5d99cef1af0535bd56e3', 'sources': [source]}
            with patch.object(settings, 'RESEARCH', {}):
                with self.assertRaisesRegex(ValueError, 'disabled'):
                    venture.add_evidence(ws, slug, data)
            with patch.object(settings, 'RESEARCH', {'agent_reach_channels': ['github']}):
                with self.assertRaisesRegex(ValueError, 'public GitHub'):
                    venture.add_evidence(ws, slug, {**data, 'sources': [{**source, 'url': 'https://example.org/project'}]})
                book = venture.add_evidence(ws, slug, data)
            [entry] = book['sources']
            self.assertEqual((entry['provider'], entry['channel'], entry['revision']), ('agent-reach', 'github', data['revision']))
            self.assertEqual(entry['excerpt'], source['excerpt'])
            self.assertEqual(entry['retrieval'], 'imported-unverified')
            self.assertTrue(entry['excerpt_sha256'])
