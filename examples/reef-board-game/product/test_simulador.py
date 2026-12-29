"""Pruebas del simulador del juego cooperativo del arrecife de coral.

Los valores esperados salen de los datos del juego y del plan de equilibrio,
no de la salida del programa. Las semillas son fijas: 2025 y siguientes.
Cada prueba nombra el requisito que comprueba y el tipo de caso.
"""

import random
import unittest

import simulador

SIN_ESCUDOS = [0, 0, 0, 0, 0]
ESCUDO_EN_1 = [1, 0, 0, 0, 0]
INICIO = [2, 2, 2, 2, 2]
JUGADORES = (2, 3, 4)
SEMILLA = 2025
PARTIDAS = 1000


class PruebasSimulador(unittest.TestCase):
    """Reglas, final de partida y equilibrio del simulador."""

    # --- Ayudas ---

    def comprobar(self, tablero, vidas, escudos):
        """Compara las vidas y los escudos con los valores esperados."""
        self.assertEqual(tablero["vidas"], vidas)
        self.assertEqual(tablero["escudos"], escudos)

    def partida_guiada(self, guion, jugadores=2):
        """Juega una partida en la que cada amenaza deja las vidas del guion.

        Sustituye la función de amenaza y la restaura siempre al terminar.
        Devuelve el resultado y la lista de amenazas reveladas.
        """
        reveladas = []

        def amenaza_guiada(vidas, escudos, carta):
            if len(reveladas) >= len(guion):
                self.fail("La partida siguió después de su final previsto.")
            reveladas.append(carta)
            return {
                "vidas": list(guion[len(reveladas) - 1]),
                "escudos": list(SIN_ESCUDOS),
            }

        original = simulador.aplicar_amenaza
        simulador.aplicar_amenaza = amenaza_guiada
        try:
            resultado = simulador.jugar_partida(
                jugadores, "cuidadosa", SEMILLA
            )
        finally:
            simulador.aplicar_amenaza = original
        return resultado, reveladas

    # --- Requisito: escudo ---

    def test_escudo_normal_anula_un_dano_y_se_retira(self):
        """Escudo, normal: Pesca 1-2 solo baja la zona 2."""
        tablero = simulador.aplicar_amenaza(INICIO, ESCUDO_EN_1, "T4")
        self.comprobar(tablero, [2, 1, 2, 2, 2], SIN_ESCUDOS)

    def test_escudo_limite_maximo_uno_por_zona(self):
        """Escudo, límite: Proteger coloca 1 y el segundo no se añade."""
        for escudos in (SIN_ESCUDOS, ESCUDO_EN_1):
            with self.subTest(escudos=escudos):
                tablero = simulador.aplicar_accion(
                    INICIO, escudos, "proteger", [1]
                )
                self.comprobar(tablero, INICIO, ESCUDO_EN_1)

    def test_escudo_limite_en_zona_a_cero_no_se_gasta(self):
        """Escudo, límite: con la zona a 0 no hay daño que anular."""
        vidas = [0, 2, 2, 2, 2]
        tablero = simulador.aplicar_amenaza(vidas, ESCUDO_EN_1, "T1")
        self.comprobar(tablero, [0, 2, 2, 2, 2], ESCUDO_EN_1)

    def test_escudo_fallo_dos_en_una_zona(self):
        """Escudo, fallo: se rechaza un tablero con 2 en una zona."""
        with self.assertRaises(ValueError):
            simulador.aplicar_amenaza(INICIO, [2, 0, 0, 0, 0], "T1")

    # --- Requisito: vida máxima y mínima ---

    def test_vida_maxima_normal_y_limite_plantar(self):
        """Vida máxima: Plantar sube la zona 3 de 2 a 3, y en 3 se queda."""
        for vidas in (INICIO, [2, 2, 3, 2, 2]):
            with self.subTest(vidas=vidas):
                tablero = simulador.aplicar_accion(
                    vidas, SIN_ESCUDOS, "plantar", [3]
                )
                self.comprobar(tablero, [2, 2, 3, 2, 2], SIN_ESCUDOS)

    def test_vida_maxima_limite_equipo(self):
        """Vida máxima, límite: Equipo respeta el tope en cada zona."""
        tablero = simulador.aplicar_accion(
            [3, 2, 2, 2, 2], SIN_ESCUDOS, "equipo", [1, 2]
        )
        self.comprobar(tablero, [3, 3, 2, 2, 2], SIN_ESCUDOS)

    def test_vida_maxima_fallo_tablero_con_cuatro(self):
        """Vida máxima, fallo: se rechaza una zona con 4 de vida."""
        with self.assertRaises(ValueError):
            simulador.aplicar_accion(
                [4, 2, 2, 2, 2], SIN_ESCUDOS, "plantar", [1]
            )

    def test_vida_minima_limite_no_baja_de_cero(self):
        """Vida mínima, límite: Pesca 4-5 con la 4 a 0 solo baja la 5."""
        tablero = simulador.aplicar_amenaza(
            [2, 2, 2, 0, 2], SIN_ESCUDOS, "T6"
        )
        self.comprobar(tablero, [2, 2, 2, 0, 1], SIN_ESCUDOS)

    # --- Requisito: empate del calor ---

    def test_calor_normal_empate_elige_numero_menor(self):
        """Empate del calor, normal: 2-1-2-2-3 pasa a 1-0-2-2-3."""
        for carta in ("T7", "T8", "T9"):
            with self.subTest(carta=carta):
                tablero = simulador.aplicar_amenaza(
                    [2, 1, 2, 2, 3], SIN_ESCUDOS, carta
                )
                self.comprobar(tablero, [1, 0, 2, 2, 3], SIN_ESCUDOS)

    def test_calor_limites(self):
        """Empate del calor, límites: empate total, zona a 0 y escudo."""
        casos = (
            ("empate total", INICIO, SIN_ESCUDOS, [1, 1, 2, 2, 2]),
            ("zona a 0", [2, 2, 2, 2, 0], SIN_ESCUDOS, [1, 2, 2, 2, 0]),
            ("escudo", INICIO, ESCUDO_EN_1, [2, 1, 2, 2, 2]),
        )
        for nombre, vidas, escudos, esperadas in casos:
            with self.subTest(caso=nombre):
                tablero = simulador.aplicar_amenaza(vidas, escudos, "T7")
                self.comprobar(tablero, esperadas, SIN_ESCUDOS)

    def test_calor_fallo_carta_inexistente(self):
        """Calor, fallo: solo hay amenazas de T1 a T9."""
        with self.assertRaises(ValueError):
            simulador.aplicar_amenaza(INICIO, SIN_ESCUDOS, "T10")

    # --- Requisito: derrota con 2 zonas ---

    def test_derrota_normal_y_limites(self):
        """Derrota: con 1 zona a 0 se sigue; con 2 o 3 se pierde."""
        self.assertIs(simulador.hay_derrota([2, 0, 2, 0, 2]), True)
        self.assertIs(simulador.hay_derrota([2, 0, 2, 2, 2]), False)
        self.assertIs(simulador.hay_derrota([0, 0, 2, 0, 2]), True)

    def test_derrota_limite_zona_recuperada_no_cuenta(self):
        """Derrota, límite: una zona que vuelve a 1 ya no cuenta."""
        tablero = simulador.aplicar_accion(
            [2, 0, 2, 1, 2], SIN_ESCUDOS, "plantar", [2]
        )
        self.assertEqual(tablero["vidas"], [2, 1, 2, 1, 2])
        tablero = simulador.aplicar_amenaza(
            tablero["vidas"], tablero["escudos"], "T6"
        )
        self.assertEqual(tablero["vidas"], [2, 1, 2, 0, 1])
        self.assertIs(simulador.hay_derrota(tablero["vidas"]), False)

    def test_derrota_normal_termina_la_partida_en_el_acto(self):
        """Derrota, normal: 2 zonas a 0 en el turno 5 acaban la partida."""
        resultado, reveladas = self.partida_guiada(
            [INICIO] * 4 + [[2, 0, 2, 0, 2]]
        )
        self.assertEqual(resultado["resultado"], "derrota")
        self.assertIs(resultado["victoria"], False)
        self.assertEqual(resultado["turnos"], 5)
        self.assertEqual(len(reveladas), 5)

    def test_derrota_fallo_falta_una_zona(self):
        """Derrota, fallo: se rechaza un tablero con 4 zonas."""
        with self.assertRaises(ValueError):
            simulador.hay_derrota([2, 2, 2, 2])

    # --- Requisito: final a los 18 turnos ---

    def test_final_normal_victoria_tras_la_amenaza_18(self):
        """Final, normal: 18 turnos y el mazo de 9 amenazas usado 2 veces."""
        mazo = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9"]
        for jugadores in JUGADORES:
            with self.subTest(jugadores=jugadores):
                resultado, reveladas = self.partida_guiada(
                    [INICIO] * 18, jugadores
                )
                self.assertEqual(resultado["resultado"], "victoria")
                self.assertIs(resultado["victoria"], True)
                self.assertEqual(resultado["turnos"], 18)
                self.assertEqual(sorted(reveladas[:9]), mazo)
                self.assertEqual(sorted(reveladas[9:]), mazo)

    def test_final_limite_zonas_a_cero_en_el_turno_18(self):
        """Final, límite: con 1 zona a 0 se gana; con 2, se pierde."""
        casos = (([2, 0, 2, 2, 2], "victoria"), ([2, 0, 2, 0, 2], "derrota"))
        for vidas, esperado in casos:
            with self.subTest(vidas=vidas):
                resultado, _ = self.partida_guiada([INICIO] * 17 + [vidas])
                self.assertEqual(resultado["resultado"], esperado)
                self.assertEqual(resultado["turnos"], 18)

    def test_final_fallo_numero_de_jugadores(self):
        """Final, fallo: no hay partida con 1 ni con 5 jugadores."""
        for jugadores in (1, 5):
            with self.subTest(jugadores=jugadores):
                with self.assertRaises(ValueError):
                    simulador.jugar_partida(jugadores, "cuidadosa", SEMILLA)

    # --- Requisito: jugadas de cada estrategia ---

    def test_cuidadosa_normal_y_sin_descarte(self):
        """Cuidadosa: prefiere Equipo; si nadie descarta, usa Plantar."""
        vidas = [2, 1, 2, 2, 2]
        casos = ((True, "equipo", [3, 2, 2, 2, 2]),
                 (False, "plantar", [2, 2, 2, 2, 2]))
        for hay_descarte, tipo, esperadas in casos:
            with self.subTest(hay_descarte=hay_descarte):
                jugada = simulador.elegir_cuidadosa(
                    ["equipo", "plantar"], vidas, SIN_ESCUDOS, hay_descarte
                )
                self.assertEqual(jugada["tipo"], tipo)
                tablero = simulador.aplicar_accion(
                    vidas, SIN_ESCUDOS, tipo, jugada["zonas"], hay_descarte
                )
                self.assertEqual(tablero["vidas"], esperadas)

    def test_azar_limite_sin_jugada_legal(self):
        """Al azar, límite: solo con Equipo y sin descarte, no hay jugada."""
        azar = random.Random(SEMILLA)
        self.assertIsNone(simulador.elegir_azar(["equipo"], azar, False))

    def test_equipo_fallo_sin_descarte_o_zona_repetida(self):
        """Equipo, fallo: exige un descarte ajeno y 2 zonas distintas."""
        for zonas, hay_descarte in (([1, 2], False), ([1, 1], True)):
            with self.subTest(zonas=zonas):
                with self.assertRaises(ValueError):
                    simulador.aplicar_accion(
                        INICIO, SIN_ESCUDOS, "equipo", zonas, hay_descarte
                    )

    # --- Requisito: equilibrio con 2, 3 y 4 jugadores ---

    def test_semilla_normal_repite_las_partidas(self):
        """Semilla fija, normal: repetir da resultados idénticos."""
        for jugadores in JUGADORES:
            for estrategia in ("cuidadosa", "azar"):
                with self.subTest(jugadores=jugadores, estrategia=estrategia):
                    for semilla in range(SEMILLA, SEMILLA + 20):
                        self.assertEqual(
                            simulador.jugar_partida(
                                jugadores, estrategia, semilla
                            ),
                            simulador.jugar_partida(
                                jugadores, estrategia, semilla
                            ),
                        )

    def test_equilibrio_cuidadosa_entre_60_y_95_por_ciento(self):
        """Equilibrio, cuidadosa: de 600 a 950 victorias de 1.000."""
        for jugadores in JUGADORES:
            with self.subTest(jugadores=jugadores):
                tasa = simulador.tasa_victorias(
                    jugadores, "cuidadosa", PARTIDAS, SEMILLA
                )
                self.assertGreaterEqual(tasa, 0.60)
                self.assertLessEqual(tasa, 0.95)

    def test_equilibrio_azar_menos_del_20_por_ciento(self):
        """Equilibrio, al azar: menos de 200 victorias de 1.000."""
        for jugadores in JUGADORES:
            with self.subTest(jugadores=jugadores):
                tasa = simulador.tasa_victorias(
                    jugadores, "azar", PARTIDAS, SEMILLA
                )
                self.assertLess(tasa, 0.20)

    def test_equilibrio_fallo_argumentos_no_validos(self):
        """Equilibrio, fallo: se rechazan series que no se pueden medir."""
        casos = ((1, "cuidadosa", 10), (5, "azar", 10),
                 (2, "desconocida", 10), (2, "azar", 0))
        for caso in casos:
            with self.subTest(caso=caso):
                with self.assertRaises(ValueError):
                    simulador.tasa_victorias(*caso, SEMILLA)


if __name__ == "__main__":
    unittest.main()