"""Simulador del juego cooperativo del arrecife de coral.

Juega partidas completas de 2 a 4 jugadores con semilla fija y dos
estrategias: «cuidadosa» y «azar». Los números están copiados de los datos
del juego («datos-juego.json»); este módulo no lee archivos.

Uso previsto:
    jugar_partida(jugadores, estrategia, semilla)  -> resultado de una partida
    tasa_victorias(jugadores, estrategia, partidas, semilla)  -> de 0.0 a 1.0

Decisiones de simulación que los datos no fijan:
    - Empieza siempre el primer jugador.
    - La cuidadosa pide el descarte al siguiente jugador, sin mirar su mano.
    - La partida i de una serie usa la semilla inicial más i.

La simulación no mide la diversión ni la claridad de las reglas.
"""

import random

# --- Valores copiados de los datos del juego ---

JUGADORES_MIN = 2
JUGADORES_MAX = 4
ZONAS = 5
VIDA_INICIAL = 2
VIDA_MINIMA = 0
VIDA_MAXIMA = 3
ESCUDOS_INICIALES = 0
ESCUDOS_MAX = 1
CARTAS_EN_MANO = 2
TURNOS_TOTALES = 18
ZONAS_A_CERO_PARA_DERROTA = 2
ZONAS_CALOR = 2

# Efecto de cada tipo de acción. El orden es el de preferencia de la cuidadosa.
TIPOS_ACCION = {
    "equipo": {"zonas": 2, "vida": 1, "escudos": 0},
    "plantar": {"zonas": 1, "vida": 1, "escudos": 0},
    "proteger": {"zonas": 1, "vida": 0, "escudos": 1},
}

CARTAS_ACCION = {
    "A1": "plantar",
    "A2": "plantar",
    "A3": "plantar",
    "A4": "proteger",
    "A5": "proteger",
    "A6": "proteger",
    "A7": "equipo",
    "A8": "equipo",
    "A9": "equipo",
}

# Zonas impresas en cada amenaza. Calor no lleva: se eligen según la vida.
CARTAS_AMENAZA = {
    "T1": {"tipo": "contaminacion", "zonas": (1,)},
    "T2": {"tipo": "contaminacion", "zonas": (3,)},
    "T3": {"tipo": "contaminacion", "zonas": (5,)},
    "T4": {"tipo": "pesca", "zonas": (1, 2)},
    "T5": {"tipo": "pesca", "zonas": (2, 3)},
    "T6": {"tipo": "pesca", "zonas": (4, 5)},
    "T7": {"tipo": "calor", "zonas": ()},
    "T8": {"tipo": "calor", "zonas": ()},
    "T9": {"tipo": "calor", "zonas": ()},
}

# --- Valores de la simulación ---

ESTRATEGIAS = ("cuidadosa", "azar")
PARTIDAS_POR_DEFECTO = 1000
SEMILLA_POR_DEFECTO = 2025


# --- Validación ---

def _validar_entero(nombre, valor, minimo, maximo=None):
    """Comprueba que el valor es un entero dentro del rango."""
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise TypeError(f"«{nombre}» debe ser un número entero.")
    if valor < minimo or (maximo is not None and valor > maximo):
        rango = (
            f"{minimo} o más" if maximo is None else f"de {minimo} a {maximo}"
        )
        raise ValueError(f"«{nombre}» debe ser {rango}; se recibió {valor}.")


def _validar_estrategia(estrategia):
    """Comprueba que la estrategia existe."""
    if not isinstance(estrategia, str):
        raise TypeError("«estrategia» debe ser un texto.")
    if estrategia not in ESTRATEGIAS:
        raise ValueError(
            f"Estrategia desconocida. Usa una de estas: {', '.join(ESTRATEGIAS)}."
        )


def _validar_lista(nombre, valores, minimo, maximo):
    """Comprueba que hay un entero válido por cada zona."""
    if not isinstance(valores, (list, tuple)):
        raise TypeError(f"«{nombre}» debe ser una lista.")
    if len(valores) != ZONAS:
        raise ValueError(f"«{nombre}» debe tener {ZONAS} valores, uno por zona.")
    for valor in valores:
        _validar_entero(nombre, valor, minimo, maximo)


def _validar_tablero(vidas, escudos):
    """Comprueba las vidas y los escudos de todas las zonas."""
    _validar_lista("vidas", vidas, VIDA_MINIMA, VIDA_MAXIMA)
    _validar_lista("escudos", escudos, 0, ESCUDOS_MAX)


def _validar_tipo_accion(tipo):
    """Comprueba que el tipo de carta de acción existe."""
    if not isinstance(tipo, str) or tipo not in TIPOS_ACCION:
        raise ValueError(
            f"Acción desconocida. Usa una de estas: {', '.join(TIPOS_ACCION)}."
        )


# --- Reglas ---

def aplicar_accion(vidas, escudos, tipo, zonas, hay_descarte=True):
    """Aplica una carta de acción y devuelve el tablero resultante.

    «zonas» contiene números del 1 al 5, distintos entre sí: dos para equipo
    y una para plantar o proteger. «hay_descarte» indica si otro jugador puede
    descartar; sin ello, equipo se rechaza con ValueError.
    Devuelve {"vidas": [...], "escudos": [...]} sin modificar las entradas.
    """
    _validar_tablero(vidas, escudos)
    _validar_tipo_accion(tipo)
    if not isinstance(zonas, (list, tuple)):
        raise TypeError("«zonas» debe ser una lista.")
    for zona in zonas:
        _validar_entero("zona", zona, 1, ZONAS)
    efecto = TIPOS_ACCION[tipo]
    if len(zonas) != efecto["zonas"] or len(set(zonas)) != len(zonas):
        raise ValueError(
            f"Para «{tipo}» elige {efecto['zonas']} zona(s), sin repetir."
        )
    if tipo == "equipo" and not hay_descarte:
        raise ValueError(
            "No se puede jugar Equipo: ningún otro jugador puede descartar."
        )
    nuevas_vidas = list(vidas)
    nuevos_escudos = list(escudos)
    for zona in zonas:
        i = zona - 1
        nuevas_vidas[i] = min(VIDA_MAXIMA, nuevas_vidas[i] + efecto["vida"])
        nuevos_escudos[i] = min(
            ESCUDOS_MAX, nuevos_escudos[i] + efecto["escudos"]
        )
    return {"vidas": nuevas_vidas, "escudos": nuevos_escudos}


def aplicar_amenaza(vidas, escudos, carta):
    """Aplica una carta de amenaza («T1» a «T9») y devuelve el tablero.

    Calor elige primero las dos zonas con menos vida (empate: número menor),
    sin mirar los escudos, y después daña ambas. Un escudo anula el daño y se
    retira; en una zona a 0 no hay daño que anular y el escudo se queda.
    Devuelve {"vidas": [...], "escudos": [...]} sin modificar las entradas.
    """
    _validar_tablero(vidas, escudos)
    if not isinstance(carta, str) or carta not in CARTAS_AMENAZA:
        raise ValueError("Amenaza desconocida. Usa un código de T1 a T9.")
    zonas = CARTAS_AMENAZA[carta]["zonas"]
    if CARTAS_AMENAZA[carta]["tipo"] == "calor":
        orden = sorted(range(1, ZONAS + 1), key=lambda z: (vidas[z - 1], z))
        zonas = orden[:ZONAS_CALOR]
    nuevas_vidas = list(vidas)
    nuevos_escudos = list(escudos)
    for zona in zonas:
        i = zona - 1
        if nuevas_vidas[i] == VIDA_MINIMA:
            continue
        if nuevos_escudos[i] > 0:
            nuevos_escudos[i] -= 1
        else:
            nuevas_vidas[i] -= 1
    return {"vidas": nuevas_vidas, "escudos": nuevos_escudos}


def hay_derrota(vidas):
    """Indica si hay dos o más zonas a 0 a la vez."""
    _validar_lista("vidas", vidas, VIDA_MINIMA, VIDA_MAXIMA)
    return list(vidas).count(VIDA_MINIMA) >= ZONAS_A_CERO_PARA_DERROTA


# --- Estrategias ---

def _zonas_cuidadosas(vidas, escudos, tipo):
    """Elige zonas para la cuidadosa e indica si la carta sirve.

    Van primero las zonas que la carta puede mejorar y, entre ellas, las de
    menos vida más escudo; en empate, el número menor.
    """
    if TIPOS_ACCION[tipo]["vida"]:
        mejorables = [vida < VIDA_MAXIMA for vida in vidas]
    else:
        mejorables = [escudo < ESCUDOS_MAX for escudo in escudos]
    orden = sorted(
        range(1, ZONAS + 1),
        key=lambda z: (
            not mejorables[z - 1], vidas[z - 1] + escudos[z - 1], z
        ),
    )
    return orden[:TIPOS_ACCION[tipo]["zonas"]], any(mejorables)


def elegir_cuidadosa(mano, vidas, escudos, hay_descarte=True):
    """Elige la jugada cuidadosa para una mano de tipos de acción.

    Prueba equipo, plantar y proteger, en ese orden, y juega la primera carta
    que mejora alguna zona. Si ninguna sirve, juega igualmente la primera
    legal, porque no se puede pasar. Devuelve {"tipo": ..., "zonas": [...]},
    o None si no hay ninguna jugada legal.
    """
    _validar_tablero(vidas, escudos)
    legales = _cartas_legales(mano, hay_descarte)
    reserva = None
    for tipo in TIPOS_ACCION:
        if tipo not in legales:
            continue
        zonas, sirve = _zonas_cuidadosas(vidas, escudos, tipo)
        jugada = {"tipo": tipo, "zonas": zonas}
        if sirve:
            return jugada
        if reserva is None:
            reserva = jugada
    return reserva


def elegir_azar(mano, azar, hay_descarte=True):
    """Sortea una carta legal y sus zonas con el generador «azar».

    «azar» es un random.Random. Devuelve {"tipo": ..., "zonas": [...]}, o None
    si no hay ninguna jugada legal.
    """
    if not isinstance(azar, random.Random):
        raise TypeError("«azar» debe ser un generador random.Random.")
    legales = _cartas_legales(mano, hay_descarte)
    if not legales:
        return None
    tipo = azar.choice(legales)
    zonas = azar.sample(range(1, ZONAS + 1), TIPOS_ACCION[tipo]["zonas"])
    return {"tipo": tipo, "zonas": zonas}


def descarte_cuidadoso(mano):
    """Elige qué descarta el compañero: proteger si puede.

    Si no tiene proteger, descarta plantar y, en último lugar, equipo.
    """
    _cartas_legales(mano, True)
    for tipo in reversed(list(TIPOS_ACCION)):
        if tipo in mano:
            return tipo
    raise ValueError("La mano está vacía: no hay ninguna carta que descartar.")


def _cartas_legales(mano, hay_descarte):
    """Valida la mano y devuelve las cartas que se pueden jugar."""
    if not isinstance(mano, (list, tuple)):
        raise TypeError("«mano» debe ser una lista de tipos de acción.")
    for tipo in mano:
        _validar_tipo_accion(tipo)
    return [tipo for tipo in mano if tipo != "equipo" or hay_descarte]


# --- Partida ---

def _robar(manos, activo, mazo, descartes, azar):
    """Completa las manos en orden de juego, desde el jugador activo.

    Si el mazo se vacía y falta robar, baraja los descartes en un mazo nuevo.
    """
    for paso in range(len(manos)):
        mano = manos[(activo + paso) % len(manos)]
        while len(mano) < CARTAS_EN_MANO:
            if not mazo:
                mazo.extend(descartes)
                descartes.clear()
                azar.shuffle(mazo)
            mano.append(mazo.pop())


def _actuar(manos, activo, vidas, escudos, descartes, estrategia, azar):
    """Resuelve el paso de acción y devuelve el tablero resultante."""
    mano = manos[activo]
    otros = [
        (activo + paso) % len(manos)
        for paso in range(1, len(manos))
        if manos[(activo + paso) % len(manos)]
    ]
    if estrategia == "cuidadosa":
        jugada = elegir_cuidadosa(mano, vidas, escudos, bool(otros))
    else:
        jugada = elegir_azar(mano, azar, bool(otros))
    if jugada is None:
        return {"vidas": vidas, "escudos": escudos}

    tipo = jugada["tipo"]
    tablero = aplicar_accion(
        vidas, escudos, tipo, jugada["zonas"], bool(otros)
    )
    mano.remove(tipo)
    descartes.append(tipo)
    if tipo == "equipo":
        if estrategia == "cuidadosa":
            mano_companero = manos[otros[0]]
            descartada = descarte_cuidadoso(mano_companero)
        else:
            mano_companero = manos[azar.choice(otros)]
            descartada = azar.choice(mano_companero)
        mano_companero.remove(descartada)
        descartes.append(descartada)
    return tablero


def jugar_partida(jugadores, estrategia, semilla=SEMILLA_POR_DEFECTO):
    """Juega una partida completa hasta la victoria o la derrota.

    Parámetros:
        jugadores: entero de 2 a 4.
        estrategia: «cuidadosa» o «azar»; la usan todos los jugadores.
        semilla: entero de 0 o más. La misma semilla repite la partida.

    Devuelve un diccionario apto para JSON con las claves jugadores,
    estrategia, semilla, victoria, resultado, turnos (amenazas resueltas),
    vidas y escudos finales.
    """
    _validar_entero("jugadores", jugadores, JUGADORES_MIN, JUGADORES_MAX)
    _validar_estrategia(estrategia)
    _validar_entero("semilla", semilla, 0)

    azar = random.Random(semilla)
    vidas = [VIDA_INICIAL] * ZONAS
    escudos = [ESCUDOS_INICIALES] * ZONAS
    mazo = list(CARTAS_ACCION.values())
    azar.shuffle(mazo)
    descartes = []
    manos = [[] for _ in range(jugadores)]
    _robar(manos, 0, mazo, descartes, azar)
    amenazas = []
    derrota = False
    turno = 0

    while turno < TURNOS_TOTALES and not derrota:
        activo = turno % jugadores
        turno += 1

        tablero = _actuar(
            manos, activo, vidas, escudos, descartes, estrategia, azar
        )

        # El mazo de amenaza se baraja al empezar y tras la novena carta.
        if not amenazas:
            amenazas = list(CARTAS_AMENAZA)
            azar.shuffle(amenazas)
        tablero = aplicar_amenaza(
            tablero["vidas"], tablero["escudos"], amenazas.pop()
        )
        vidas = tablero["vidas"]
        escudos = tablero["escudos"]

        # La derrota se comprueba antes que la victoria, también en el turno 18.
        derrota = hay_derrota(vidas)
        if not derrota and turno < TURNOS_TOTALES:
            _robar(manos, activo, mazo, descartes, azar)

    return {
        "jugadores": jugadores,
        "estrategia": estrategia,
        "semilla": semilla,
        "victoria": not derrota,
        "resultado": "derrota" if derrota else "victoria",
        "turnos": turno,
        "vidas": vidas,
        "escudos": escudos,
    }


def tasa_victorias(
    jugadores,
    estrategia,
    partidas=PARTIDAS_POR_DEFECTO,
    semilla=SEMILLA_POR_DEFECTO,
):
    """Juega varias partidas y devuelve la tasa de victorias, de 0.0 a 1.0.

    La partida i (desde 0) usa la semilla «semilla + i», de modo que cualquiera
    puede repetirse por separado con jugar_partida. Los mismos argumentos dan
    siempre la misma tasa.
    """
    _validar_entero("jugadores", jugadores, JUGADORES_MIN, JUGADORES_MAX)
    _validar_estrategia(estrategia)
    _validar_entero("partidas", partidas, 1)
    _validar_entero("semilla", semilla, 0)
    victorias = sum(
        jugar_partida(jugadores, estrategia, semilla + i)["victoria"]
        for i in range(partidas)
    )
    return victorias / partidas