from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from aifactory import cli, projects


class QualityBriefTests(unittest.TestCase):
    def test_quality_prepares_a_bounded_fresh_review_without_review_or_approval(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            with patch.object(cli.settings, 'HOME', root), patch.object(projects, 'MASTER', root), patch.dict('os.environ', {'FACTORY_SESSION': ''}):
                project = projects.create(root, profile='codex', idea='not review evidence')
                (project.root / 'spec.md').write_text('Check the synthetic flow.\n')
                (project.root / 'criteria.md').write_text('The checkpoint is preserved.\n')
                out = StringIO()
                with redirect_stdout(out):
                    result = cli.main(['quality', project.id, '--review-brief', 'architecture',
                                       '--spec', 'spec.md', '--criteria', 'criteria.md'])
                self.assertEqual(result, 0)
                packet = json.loads(out.getvalue())
                self.assertEqual(packet['status'], 'ready-for-fresh-review')
                self.assertEqual(packet['limits']['rounds'], 1)
                self.assertEqual(packet['criteria']['text'], 'The checkpoint is preserved.\n')
                self.assertNotIn('not review evidence', out.getvalue())
                self.assertIsNone(packet['verdict'])
                self.assertFalse(packet['founder_approval'])
                self.assertFalse((project.root / 'quality.html').exists())
                (project.root / 'big.md').write_text('x' * 9_000)
                for spec, kind, said in (('missing.md', 'plan', 'missing.md'), ('big.md', 'plan', '20 KB with --critical'), ('spec.md', 'design', 'architecture')):
                    with self.subTest(spec=spec, kind=kind), redirect_stderr(StringIO()) as err:
                        self.assertEqual(cli.main(['quality', project.id, '--review-brief', kind, '--spec', spec, '--criteria', 'criteria.md']), 2)
                        self.assertIn(said, err.getvalue())
                with redirect_stderr(StringIO()):
                    self.assertEqual(cli.main(['quality', project.id, '--review-brief', 'architecture',
                                               '--spec', '../outside.md', '--criteria', 'criteria.md']), 2)
