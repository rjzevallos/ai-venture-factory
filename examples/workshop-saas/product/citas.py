"""Servicio de citas por taller: reserva, mueve y anula sin solapes, con recordatorios.

La conexión, la cuenta del taller y el guardado de la transacción los aporta quien
llama a handle(). Aquí se valida todo antes de escribir la primera fila.
"""

import re
from datetime import date, timedelta

SCHEMA = """
CREATE TABLE IF NOT EXISTS citas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account TEXT NOT NULL,
    matricula TEXT NOT NULL,
    cliente TEXT NOT NULL,
    telefono TEXT NOT NULL,
    servicio TEXT NOT NULL CHECK (servicio IN ('aceite', 'frenos', 'distribucion')),
    fecha TEXT NOT NULL,
    hora TEXT NOT NULL,
    elevador INTEGER NOT NULL CHECK (elevador IN (1, 2)),
    UNIQUE (account, id)
);
CREATE INDEX IF NOT EXISTS citas_por_dia ON citas (account, fecha);
CREATE TABLE IF NOT EXISTS recordatorios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account TEXT NOT NULL,
    cita_id INTEGER NOT NULL,
    fecha TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'pendiente',
    UNIQUE (account, cita_id),
    FOREIGN KEY (account, cita_id) REFERENCES citas (account, id)
);
"""

DURACIONES = {"aceite": 60, "frenos": 120, "distribucion": 240}
ELEVADORES = (1, 2)
APERTURA = 8 * 60
CIERRE = 18 * 60
# El 20 % de la jornada de los elevadores se reserva para urgencias.
MINUTOS_PLANIFICABLES = len(ELEVADORES) * (CIERRE - APERTURA) * 80 // 100

CAMPOS_HUECO = ("elevador", "fecha", "hora")
CAMPOS_CITA = ("cliente", "matricula", "telefono", "servicio") + CAMPOS_HUECO


class Rechazo(Exception):
    """Petición que no se puede atender; el mensaje indica qué corregir."""

    def __init__(self, status, mensaje):
        super().__init__(mensaje)
        self.status = status
        self.mensaje = mensaje


# --- Reglas de la agenda (sin base de datos) ---

def a_minutos(hora):
    return int(hora[:2]) * 60 + int(hora[3:])


def a_hora(minutos):
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def tramo(cita):
    inicio = a_minutos(cita["hora"])
    return inicio, inicio + DURACIONES[cita["servicio"]]


def dia_anterior(fecha):
    return (date.fromisoformat(fecha) - timedelta(days=1)).isoformat()


def mismo_coche(una, otra):
    return una["matricula"].replace("-", "") == otra["matricula"].replace("-", "")


def comprobar_jornada(cita):
    inicio, fin = tramo(cita)
    if inicio < APERTURA or fin > CIERRE:
        raise Rechazo(400, (
            f"La cita iría de {a_hora(inicio)} a {a_hora(fin)} y el taller atiende "
            f"de {a_hora(APERTURA)} a {a_hora(CIERRE)}. Elige otra hora."
        ))


def comprobar_solape(cita, otras):
    """Rechaza si pisa otra cita del elevador o del coche; las contiguas no chocan."""
    inicio, fin = tramo(cita)
    for otra in otras:
        otro_inicio, otro_fin = tramo(otra)
        if inicio >= otro_fin or otro_inicio >= fin:
            continue
        horario = f"de {a_hora(otro_inicio)} a {a_hora(otro_fin)}"
        if otra["elevador"] == cita["elevador"]:
            raise Rechazo(409, (
                f"El elevador {cita['elevador']} está ocupado {horario}. "
                "Elige otra hora u otro elevador."
            ))
        if mismo_coche(otra, cita):
            raise Rechazo(409, (
                f"Horario ocupado: el coche {cita['matricula']} ya tiene cita "
                f"{horario}. Elige otra hora."
            ))


def aviso_urgencias(cita, otras):
    """Avisa, sin impedir la reserva, si se consume el margen para urgencias."""
    total = sum(DURACIONES[c["servicio"]] for c in [cita, *otras])
    if total <= MINUTOS_PLANIFICABLES:
        return {}
    return {"aviso": (
        "Cita guardada, pero ese día ya se usa parte del 20 % de la jornada "
        "reservado para urgencias."
    )}


# --- Validación de entradas ---

def exigir_campos(data, campos):
    if not isinstance(data, dict):
        raise Rechazo(400, "Envía los datos de la cita como un objeto JSON.")
    faltan = [
        campo for campo in campos
        if data.get(campo) is None
        or (isinstance(data[campo], str) and not data[campo].strip())
    ]
    if faltan:
        raise Rechazo(400, "Faltan datos de la cita: " + ", ".join(faltan) + ".")


def leer_texto(data, campo):
    valor = data[campo]
    if not isinstance(valor, str):
        raise Rechazo(400, f"El campo {campo} debe ser un texto.")
    return valor.strip()


def leer_hueco(data):
    elevador = data["elevador"]
    if isinstance(elevador, str) and elevador.strip() in ("1", "2"):
        elevador = int(elevador)
    if type(elevador) is not int or elevador not in ELEVADORES:
        raise Rechazo(400, "El elevador debe ser 1 o 2.")

    fecha = leer_texto(data, "fecha")
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", fecha):
            raise ValueError
        dia_anterior(fecha)
    except (ValueError, OverflowError):
        raise Rechazo(
            400, "La fecha debe existir y tener el formato AAAA-MM-DD."
        ) from None

    hora = leer_texto(data, "hora")
    if not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", hora):
        raise Rechazo(400, "La hora debe tener el formato HH:MM, entre 00:00 y 23:59.")

    return {"elevador": elevador, "fecha": fecha, "hora": hora}


def leer_cita(data):
    exigir_campos(data, CAMPOS_CITA)

    cliente = leer_texto(data, "cliente")
    if len(cliente) > 80 or not cliente.isprintable():
        raise Rechazo(400, "El cliente debe tener 80 caracteres como máximo, en una línea.")

    matricula = re.sub(r"\s+", "", leer_texto(data, "matricula")).upper()
    if not re.fullmatch(r"[A-Z0-9-]{4,12}", matricula):
        raise Rechazo(
            400, "La matrícula debe tener entre 4 y 12 letras, números o guiones."
        )

    telefono = leer_texto(data, "telefono")
    if (not re.fullmatch(r"\+?[0-9 .-]+", telefono)
            or not 6 <= len(re.sub(r"[^0-9]", "", telefono)) <= 15
            or len(telefono) > 25):
        raise Rechazo(400, "El teléfono debe tener entre 6 y 15 cifras.")

    servicio = leer_texto(data, "servicio")
    if servicio not in DURACIONES:
        raise Rechazo(400, "El servicio debe ser aceite, frenos o distribucion.")

    return {
        "matricula": matricula,
        "cliente": cliente,
        "telefono": telefono,
        "servicio": servicio,
        **leer_hueco(data),
    }


# --- Operaciones sobre la agenda del taller ---

def presentar(cita):
    """Cita en JSON, con la hora de fin calculada a partir del servicio."""
    return {**cita, "hora_fin": a_hora(tramo(cita)[1])}


def buscar_cita(db, account, cita_id):
    fila = db.execute(
        "SELECT id, matricula, cliente, telefono, servicio, fecha, hora, elevador "
        "FROM citas WHERE account = ? AND id = ?",
        (account, cita_id),
    ).fetchone()
    if fila is None:
        raise Rechazo(404, "Cita no encontrada. Actualiza la agenda y vuelve a intentarlo.")
    return dict(fila)


def otras_del_dia(db, account, fecha, cita_id=0):
    """Citas del taller ese día, sin contar la propia cita cuando se mueve."""
    return db.execute(
        "SELECT matricula, servicio, hora, elevador FROM citas "
        "WHERE account = ? AND fecha = ? AND id <> ? ORDER BY hora, elevador",
        (account, fecha, cita_id),
    ).fetchall()


def listar_citas(db, account):
    filas = db.execute(
        "SELECT id, matricula, cliente, telefono, servicio, fecha, hora, elevador "
        "FROM citas WHERE account = ? ORDER BY fecha, hora, elevador",
        (account,),
    ).fetchall()
    return 200, {"citas": [presentar(dict(fila)) for fila in filas]}


def crear_cita(db, account, data):
    cita = leer_cita(data)
    comprobar_jornada(cita)
    otras = otras_del_dia(db, account, cita["fecha"])
    comprobar_solape(cita, otras)

    cita_id = db.execute(
        "INSERT INTO citas "
        "(account, matricula, cliente, telefono, servicio, fecha, hora, elevador) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (account, cita["matricula"], cita["cliente"], cita["telefono"],
         cita["servicio"], cita["fecha"], cita["hora"], cita["elevador"]),
    ).lastrowid
    db.execute(
        "INSERT INTO recordatorios (account, cita_id, fecha, estado) "
        "VALUES (?, ?, ?, 'pendiente')",
        (account, cita_id, dia_anterior(cita["fecha"])),
    )
    return 201, {"id": cita_id, **presentar(cita), **aviso_urgencias(cita, otras)}


def mover_cita(db, account, cita_id, data):
    actual = buscar_cita(db, account, cita_id)
    exigir_campos(data, CAMPOS_HUECO)
    cita = {**actual, **leer_hueco(data)}
    comprobar_jornada(cita)
    otras = otras_del_dia(db, account, cita["fecha"], cita_id)
    comprobar_solape(cita, otras)

    db.execute(
        "UPDATE citas SET fecha = ?, hora = ?, elevador = ? WHERE account = ? AND id = ?",
        (cita["fecha"], cita["hora"], cita["elevador"], account, cita_id),
    )
    db.execute(
        "UPDATE recordatorios SET fecha = ?, estado = 'pendiente' "
        "WHERE account = ? AND cita_id = ?",
        (dia_anterior(cita["fecha"]), account, cita_id),
    )
    return 200, {**presentar(cita), **aviso_urgencias(cita, otras)}


def anular_cita(db, account, cita_id):
    buscar_cita(db, account, cita_id)
    db.execute(
        "DELETE FROM recordatorios WHERE account = ? AND cita_id = ?",
        (account, cita_id),
    )
    db.execute("DELETE FROM citas WHERE account = ? AND id = ?", (account, cita_id))
    return 200, {"id": cita_id, "mensaje": "Cita anulada. El hueco queda libre."}


def listar_recordatorios(db, account):
    """'fecha' es el día del recordatorio; 'fecha_cita' y 'hora_cita', los de la cita."""
    filas = db.execute(
        "SELECT r.id, r.cita_id, r.fecha, r.estado, c.cliente, c.telefono, "
        "c.matricula, c.servicio, c.fecha AS fecha_cita, c.hora AS hora_cita "
        "FROM recordatorios AS r "
        "JOIN citas AS c ON c.id = r.cita_id AND c.account = r.account "
        "WHERE r.account = ? AND c.account = ? "
        "ORDER BY c.fecha, c.hora, c.elevador",
        (account, account),
    ).fetchall()
    return 200, {"recordatorios": [dict(fila) for fila in filas]}


# --- Entrada del servicio ---

def handle(db, account, method, path, data):
    """Atiende una petición del taller 'account' y devuelve (status, dict)."""
    try:
        if path == "/api/citas":
            if method == "GET":
                return listar_citas(db, account)
            if method == "POST":
                return crear_cita(db, account, data)
        if path == "/api/recordatorios" and method == "GET":
            return listar_recordatorios(db, account)
        ruta = re.fullmatch(r"/api/citas/([0-9]{1,18})", path)
        if ruta and method == "PUT":
            return mover_cita(db, account, int(ruta[1]), data)
        if ruta and method == "DELETE":
            return anular_cita(db, account, int(ruta[1]))
        raise Rechazo(404, "Esa operación no existe. Revisa la ruta y el método.")
    except Rechazo as rechazo:
        return rechazo.status, {"error": rechazo.mensaje}


def seed(db, account):
    """Crea la cita ficticia de muestra si el taller aún no tiene ninguna."""
    if db.execute(
        "SELECT 1 FROM citas WHERE account = ? LIMIT 1", (account,)
    ).fetchone():
        return
    crear_cita(db, account, {
        "cliente": "Cliente Ficticio",
        "matricula": "0000AAA",
        "telefono": "600 000 000",
        "servicio": "aceite",
        "fecha": "2027-03-15",
        "hora": "09:00",
        "elevador": 1,
    })