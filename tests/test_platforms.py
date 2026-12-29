"""Technology decisions for three different products. Nothing is installed here."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from aifactory import platforms as P, projects, toolchains, venture

GAME = {'product': 'A fictional 2D space game to sell on PC', 'destination': 'Windows program for a PC with gamepad', 'weights': {'destination': 5, 'fidelity': 4, 'machine': 2},
        'options': [
            {'id': 'godot', 'name': 'Godot 4', 'tool': 'godot', 'language': 'GDScript', 'types': ['godot/project', 'godot/scene', 'godot/script'],
             'scores': {'destination': 5, 'fidelity': 4, 'machine': 5}, 'proof': 'Exports a native Windows program; tested on this machine.', 'risks': ['Smaller asset store']},
            {'id': 'unity', 'name': 'Unity 6', 'tool': 'unity', 'language': 'C#', 'types': [], 'scores': {'destination': 5, 'fidelity': 5, 'machine': 1}, 'proof': 'Common in the industry.'},
            {'id': 'web', 'name': 'Web page', 'tool': 'chromium', 'language': 'JavaScript', 'types': ['web/html-app'],
             'scores': {'destination': 1, 'fidelity': 2, 'machine': 5}, 'proof': 'It opens in a browser, not as a program.'}]}


def installed(state):
    real = toolchains.status
    return patch.object(toolchains, 'status', lambda tool: {**real(tool), 'state': state} if tool in ('godot', 'openscad', 'chromium') else real(tool))


class PlatformTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.master = Path(scratch.name).resolve() / 'ai-venture-factory'; self.master.mkdir()
        self.project = projects.create(self.master, label='A', profile='opus')
        ready = installed(toolchains.READY); ready.start(); self.addCleanup(ready.stop)

    def test_a_blocked_option_is_never_recommended_even_with_the_best_score(self):
        out = P.rank({'fit': 3, 'cost': 1}, [{'id': 'a', 'scores': {'fit': 5, 'cost': 5}, 'blockers': ['no export'], 'proof': 'x'},
                                             {'id': 'b', 'scores': {'fit': 4, 'cost': 4}, 'blockers': [], 'proof': 'y'}])
        self.assertEqual((out['recommended'], out['ranked'][0]['id']), ('b', 'a'))
        for bad in ({'scores': {'fit': 6, 'cost': 1}}, {'scores': {'fit': 1}}, {'proof': ''}):
            with self.assertRaises(P.PlatformError):
                P.rank({'fit': 3, 'cost': 1}, [{'id': 'a', 'scores': {'fit': 5, 'cost': 5}, 'blockers': [], 'proof': 'x', **bad}])

    def test_a_game_gets_an_engine_and_the_missing_editor_is_explained(self):
        record = P.decide(self.project, 'space-game', GAME)
        self.assertEqual(record['chosen'], 'godot')
        unity = next(o for o in record['ranked'] if o['id'] == 'unity')
        self.assertTrue(any('Unity' in b for b in unity['blockers'])); self.assertEqual(unity['detected']['state'] in ('blocked', 'absent'), True)
        self.assertEqual(P.load(self.project, 'space-game'), record)

    def test_architecture_and_a_physical_shop_reach_other_technology(self):
        house = P.decide(self.project, 'small-house', {
            'product': 'A conceptual model of a fictional small house', 'destination': 'editable model with real dimensions', 'weights': {'destination': 3, 'fidelity': 1}, 'options': [
                {'id': 'cad', 'name': 'Parametric model', 'tool': 'openscad', 'types': ['cad/openscad'], 'scores': {'destination': 4, 'fidelity': 3}, 'proof': 'Editable and measured here.'},
                {'id': 'bim', 'name': 'FreeCAD BIM', 'tool': 'freecad', 'types': [], 'scores': {'destination': 5, 'fidelity': 5}, 'proof': 'Usual in small studios.'}]})
        shop = P.decide(self.project, 'lamp-shop', {
            'product': 'A shop for fictional printed lamps', 'destination': 'phones of the customers', 'weights': {'destination': 1}, 'why_nothing_native': 'Customers buy once '
            'from a link; an installed program would lose them.', 'options': [
                {'id': 'web', 'name': 'Web shop', 'tool': 'chromium', 'types': ['web/html-app'], 'scores': {'destination': 5}, 'proof': 'It opens from a link.'},
                {'id': 'doc', 'name': 'Printed catalogue', 'types': ['doc/markdown'], 'scores': {'destination': 1}, 'proof': 'No basket.'}]})
        self.assertEqual((house['chosen'], shop['chosen']), ('cad', 'web'))

    def test_convenience_and_a_single_option_need_a_reason(self):
        web = [GAME['options'][2], {**GAME['options'][2], 'id': 'script', 'name': 'Script', 'types': ['code/python-module'], 'tool': 'python'}]
        with self.assertRaisesRegex(P.PlatformError, 'why_nothing_native'): P.decide(self.project, 'x-game', {**GAME, 'options': web})
        with self.assertRaisesRegex(P.PlatformError, 'why_only_one'): P.decide(self.project, 'x-game', {**GAME, 'options': GAME['options'][:1]})
        self.assertEqual(P.decide(self.project, 'x-game', {**GAME, 'options': GAME['options'][:1], 'why_only_one': 'The founder already owns a Godot project.'})['chosen'], 'godot')

    def test_the_winner_is_installed_when_it_is_free_and_a_failure_is_recorded(self):
        with installed(toolchains.INSTALLABLE), patch.object(toolchains, 'ensure', return_value=[{'tool': 'godot', 'state': 'ready', 'installed': True}]) as ensure:
            self.assertTrue(P.decide(self.project, 'x-game', GAME)['installed'][0]['installed']); ensure.assert_called_once_with('godot')
            ensure.side_effect = toolchains.ToolError('no space')
            self.assertEqual(P.decide(self.project, 'x-game', GAME)['installed'][0]['state'], 'failed')

    def test_the_organisation_has_to_make_what_was_chosen(self):
        with self.assertRaisesRegex(venture.VentureError, 'choose the technology first'): P.require(self.project, 'space-game', {})
        P.decide(self.project, 'space-game', GAME)
        with self.assertRaisesRegex(venture.VentureError, 'Godot 4'): P.require(self.project, 'space-game', {'deliverables': [{'type': 'web/html-app'}]})
        P.require(self.project, 'space-game', {'deliverables': [{'type': 'godot/project'}, {'type': 'doc/markdown'}]})
        blocked = {**GAME, 'options': [{**o, 'blockers': ['The founder refused it']} for o in GAME['options']]}
        P.decide(self.project, 'space-game', blocked)
        with self.assertRaisesRegex(venture.VentureError, 'blocked'): P.require(self.project, 'space-game', {})

    def test_decisions_belong_to_one_project(self):
        P.decide(self.project, 'space-game', GAME)
        other = projects.create(self.master, label='B', profile='opus')
        self.assertIsNone(P.load(other, 'space-game')); self.assertEqual(P.listing(other), [])


if __name__ == '__main__':
    unittest.main()
