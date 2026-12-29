"""The reports speak the founder's language and never change what was written by employees."""
import re
import unittest

from aifactory import assessment, deliverables, organization, venture, words

PAGE = ('<html lang="en"><style>.passed { color: red }</style><h2>Build and checks</h2><nav aria-label="Report sections"></nav>'
        '<td>functionally-verified · needs professional review</td><td>3 steps passed in Godot Engine 4 4.8; verified by a.test.mjs</td>'
        '<code>passed</code><p>Dice &quot;hola&quot; &amp; pregunta; sigue</p><strong>Status:</strong> Ready for founder review')


class LanguageTests(unittest.TestCase):
    def test_a_known_sentence_with_a_semicolon_after_a_colon_is_translated_whole(self):
        html = words.translate('<p>static-valid · needs professional review: nothing is measured in it; the evaluator looks at its picture</p>', 'es')
        self.assertNotIn('evaluator', html); self.assertIn('no se mide nada', html)

    def test_the_language_comes_from_the_plan_or_from_the_words_of_the_founder(self):
        for name, sample, expected in (('Spanish', '', 'es'), ('español', '', 'es'), ('English', 'quiero crear una tienda para ciclistas', 'en'), ('French', '', 'en'),
                                       (None, 'Quiero crear una tienda para ciclistas', 'es'), (None, 'A shop for cyclists in Madrid', 'en'), (None, '', 'en')):
            with self.subTest(name=name, sample=sample):
                self.assertEqual(words.code(name, sample), expected)

    def test_only_the_fixed_words_change(self):
        said = words.translate(PAGE, 'es')
        for text in ('<html lang="es">', 'Construcción y comprobaciones', 'aria-label="Secciones del informe"', 'funciona: comprobado en su herramienta · necesita revisión profesional',
                     '3 pasos superados en Godot Engine 4 4.8; comprobado por a.test.mjs', 'Listo para que lo revises'):
            self.assertIn(text, said)
        for text in ('.passed { color: red }', '<code>passed</code>', '<p>Dice &quot;hola&quot; &amp; pregunta; sigue</p>'):
            self.assertIn(text, said)  # styles, code and the text of an employee stay byte for byte
        self.assertEqual(words.translate(PAGE, 'en'), PAGE)

    def test_words_of_people_are_never_translated(self):
        table = venture._table(('File', 'Why'), [('passed', words.Said('We refund nothing; none')), ('none', words.Said('Head of the family decides'))])
        page = f'<title>Privacy policy: report</title>{table}<p>{words.said("Only profiles in <b>none</b>; passed")} · passed</p><ul><li translate="no">chosen <a href="#x">[e1]</a> passed</li><li>passed</li></ul>'
        said = words.finish(page, 'es')
        for text in ('We refund nothing; none', 'Head of the family decides', 'Only profiles in <b>none</b>; passed</span>', 'chosen <a href="#x">[e1]</a> passed</li><li>superado</li>',
                     '<title>Privacy policy: informe</title>', '<td data-label="Archivo">superado</td>', '<td translate="no" data-label="Por qué">We refund'):
            self.assertIn(text, said)

    def test_a_check_and_a_stopped_build_are_said_whole(self):
        for text, said in (('PASS — 3 claims cite external sources; 2/6 sources cited', 'correcto: 3 afirmaciones citan fuentes; 2 de 6 fuentes citadas'),
                           ('1 of 2 files generated: 1 verified in their real tool; tests failed (stopped at model: file-size)', '1 de 2 archivos hechos: 1 comprobados en su herramienta; las pruebas fallaron (parado en model: file-size)'),
                           ('needs professional review before any real use (stopped at page: the model took too long)', 'necesita revisión profesional antes de cualquier uso real (parado en page: el modelo tardó demasiado)')):
            self.assertEqual(words.translate(f'<p>{text}</p>', 'es'), f'<p>{said}</p>')

    def test_a_job_title_written_for_a_project_is_kept(self):
        self.assertEqual([type(words.title(t)) for t in ('Market Analyst', 'Head of Startup', 'Archivist of files in none')], [str, str, words.Said])

    def test_the_criteria_of_the_program_are_said_in_the_language_of_the_founder(self):
        self.assertLessEqual(set(organization.TOPICS.values()), set(words.CRITERIA['es']))  # a new topic needs its sentence
        page = '<p>' + words.said(f'guide.md: It states {organization.TOPICS["money"]}. The guide says 5') + '</p><p translate="no">' + assessment.AGREE + '</p>'
        said = words.finish(page, 'es')
        self.assertIn('guide.md: Dice una hipótesis de precio', said); self.assertIn('Los archivos coinciden entre sí', said); self.assertIn('The guide says 5', said)
        self.assertEqual(words.finish(page, 'en'), page)

    def test_every_limit_of_a_kind_of_file_has_its_words(self):
        for kind, spec in deliverables.TYPES.items():
            if spec.get('limitation'):
                self.assertIn(spec['limitation'], words.SPANISH, kind)

    def test_the_verdict_is_said_in_one_language(self):
        for more, said in ((' These exact files:', ' Estos archivos exactos:'), ('', ''), (' It cannot see pictures. These exact files:', ' It cannot see pictures. Estos archivos exactos:')):
            self.assertEqual(words.translate(f'<p>accepted by another employee, who did not make it (a-model-1).{more}</p>', 'es'),
                             f'<p>aceptado por otro empleado, que no lo hizo (a-model-1).{said}</p>')

    def test_a_text_with_markup_inside_stays_escaped(self):
        self.assertEqual(words.translate('<td>step &quot;&lt;b&gt;x&quot; failed: &lt;script&gt;</td>', 'es'), '<td>el paso «&lt;b&gt;x» falló: &lt;script&gt;</td>')

    def test_on_a_phone_every_cell_says_what_it_is(self):
        table = '<table><thead><tr><th>File</th><th>Why</th></tr></thead><tbody><tr><td>a.py</td><td><b>x</b> (y)</td></tr><tr><td>b.py</td><td>z</td></tr></tbody></table>'
        said = words.finish(f'<html lang="en">{table}<table><thead><tr><th>Step</th></tr></thead><tbody><tr><td>one</td></tr></tbody></table>', 'es')
        self.assertIn('<td data-label="Archivo">a.py</td><td data-label="Por qué"><b>x</b> (y)</td>', said)
        self.assertIn('<td data-label="Archivo">b.py</td><td data-label="Por qué">z</td>', said); self.assertIn('<td data-label="Paso">one</td>', said)
        self.assertIn('attr(data-label)', words.CARDS)

    def test_no_rule_is_slow_with_a_hostile_text(self):
        for text in ('PASS — ' * 3000, 'proposed. ' * 3000, 'none (stopped at ' * 2000, 'a; ' * 4000, 'step "' * 3000, ': ' * 5000, '1 of 2 files generated: ' * 900):
            words.translate(f'<p>{text}</p>', 'es')

    def test_every_rule_can_be_written(self):
        for pattern, put in words.SPANISH_RULES:
            if isinstance(put, str):
                self.assertLessEqual(max([0, *map(int, re.findall(r'\\(\d)', put))]), pattern.groups, pattern.pattern)
