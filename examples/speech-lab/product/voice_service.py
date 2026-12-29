"""Servicio de lenguas, palabras y muestras de rasgos con consentimiento revocable.

Quien llama a handle() abre la conexión y confirma los cambios si status < 300.
Solo se guardan rasgos numéricos, nunca audio.
El texto debe llegar ya normalizado en NFC desde el navegador: aquí se conserva
la grafía recibida y solo se recortan los espacios de los extremos.
Cada creación responde 201 con el registro completo, igual que en su listado.
"""
import datetime
import json
import re

MAX_TEXT = 80
MAX_PURPOSE = 200
MAX_WORDS = 50
MAX_SAMPLES = 20
MIN_FRAMES = 10
MAX_FRAMES = 300
FRAME_SIZE = 12
MAX_COEFFICIENT = 1e6

SPEAKER_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,40}")
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
WORDS_PATH = re.compile(r"/api/languages/([0-9]{1,15})/words")
SAMPLES_PATH = re.compile(r"/api/words/([0-9]{1,15})/samples")
SPEAKER_PATH = re.compile(r"/api/speakers/([^/]*)")

SCHEMA = """
CREATE TABLE IF NOT EXISTS languages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account TEXT NOT NULL,
    name TEXT NOT NULL,
    variety TEXT NOT NULL,
    place TEXT NOT NULL,
    UNIQUE (account, name, variety, place)
);
CREATE TABLE IF NOT EXISTS words (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account TEXT NOT NULL,
    language_id INTEGER NOT NULL REFERENCES languages (id),
    text TEXT NOT NULL,
    meaning TEXT NOT NULL,
    UNIQUE (account, language_id, text)
);
CREATE TABLE IF NOT EXISTS samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account TEXT NOT NULL,
    word_id INTEGER NOT NULL REFERENCES words (id),
    speaker TEXT NOT NULL,
    consent INTEGER NOT NULL CHECK (consent = 1),
    consent_date TEXT NOT NULL,
    purpose TEXT NOT NULL,
    features TEXT NOT NULL
);
"""


class Refusal(Exception):
    """Petición rechazada, con el estado HTTP y lo que se debe corregir."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


# --- Validación (funciones puras) ---

def is_unsafe_char(char):
    code = ord(char)
    return code < 32 or code == 127 or 0xD800 <= code <= 0xDFFF


def read_text(data, key, label, limit=MAX_TEXT):
    value = data.get(key)
    if value is None:
        raise Refusal(400, f"Falta {label} ({key}).")
    if not isinstance(value, str):
        raise Refusal(400, f"Escribe {label} ({key}) como texto.")
    value = value.strip()
    if not 1 <= len(value) <= limit:
        raise Refusal(400, f"Escribe {label} ({key}) con entre 1 y {limit} caracteres.")
    if any(is_unsafe_char(char) for char in value):
        raise Refusal(400, f"Quita los saltos de línea y caracteres no válidos de {label} ({key}).")
    return value


def check_speaker(value):
    if value is None:
        raise Refusal(400, "Falta el seudónimo del hablante (speaker).")
    if not isinstance(value, str) or not SPEAKER_PATTERN.fullmatch(value):
        raise Refusal(
            400,
            "Usa un seudónimo (speaker) de 1 a 40 caracteres: letras sin tilde, "
            "números, guion o guion bajo.",
        )
    return value


def check_consent(value):
    if value is not True:
        raise Refusal(
            400,
            "Falta el consentimiento del hablante (consent): debe ser true para guardar la muestra.",
        )


def check_consent_date(value):
    if value is None:
        raise Refusal(400, "Falta la fecha del consentimiento (consent_date).")
    message = "Escribe la fecha del consentimiento (consent_date) con el formato AAAA-MM-DD."
    if not isinstance(value, str) or not DATE_PATTERN.fullmatch(value):
        raise Refusal(400, message)
    try:
        day = datetime.date.fromisoformat(value)
    except ValueError:
        raise Refusal(400, message) from None
    # Un día de margen: la fecha local del hablante puede ir por delante de UTC.
    today = datetime.datetime.now(datetime.timezone.utc).date()
    if day > today + datetime.timedelta(days=1):
        raise Refusal(400, "La fecha del consentimiento (consent_date) no puede ser futura.")
    return value


def is_coefficient(value):
    # La comparación también descarta NaN e infinitos.
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and abs(value) <= MAX_COEFFICIENT
    )


def check_features(value):
    if value is None:
        raise Refusal(400, "Faltan los rasgos de la muestra (features).")
    if not isinstance(value, list) or not MIN_FRAMES <= len(value) <= MAX_FRAMES:
        raise Refusal(
            400,
            f"Los rasgos (features) deben ser una lista de {MIN_FRAMES} a {MAX_FRAMES} "
            "tramas; vuelve a grabar la palabra.",
        )
    for number, frame in enumerate(value, start=1):
        if (
            not isinstance(frame, list)
            or len(frame) != FRAME_SIZE
            or not all(is_coefficient(item) for item in frame)
        ):
            raise Refusal(
                400,
                f"La trama {number} de los rasgos (features) debe tener "
                f"{FRAME_SIZE} números finitos.",
            )
    return value


# --- Lenguas ---

def list_languages(db, account):
    rows = db.execute(
        "SELECT id, name, variety, place FROM languages WHERE account = ? ORDER BY id",
        (account,),
    ).fetchall()
    return 200, {"languages": [dict(row) for row in rows]}


def create_language(db, account, data):
    name = read_text(data, "name", "el nombre de la lengua")
    variety = read_text(data, "variety", "la variedad")
    place = read_text(data, "place", "el lugar")
    repeated = db.execute(
        "SELECT id FROM languages WHERE account = ? AND name = ? AND variety = ? AND place = ?",
        (account, name, variety, place),
    ).fetchone()
    if repeated:
        raise Refusal(409, "Esa variedad ya existe en tu cuenta; ábrela o indica otra variedad o lugar.")
    cursor = db.execute(
        "INSERT INTO languages (account, name, variety, place) VALUES (?, ?, ?, ?)",
        (account, name, variety, place),
    )
    return 201, {
        "id": cursor.lastrowid,
        "name": name,
        "variety": variety,
        "place": place,
    }


def require_language(db, account, language_id):
    row = db.execute(
        "SELECT id FROM languages WHERE account = ? AND id = ?",
        (account, language_id),
    ).fetchone()
    if row is None:
        raise Refusal(404, "No encontramos esa lengua en tu cuenta; elige una de tu lista.")


# --- Palabras ---

def list_words(db, account, language_id):
    require_language(db, account, language_id)
    rows = db.execute(
        "SELECT id, language_id, text, meaning FROM words "
        "WHERE account = ? AND language_id = ? ORDER BY id",
        (account, language_id),
    ).fetchall()
    return 200, {"words": [dict(row) for row in rows]}


def create_word(db, account, language_id, data):
    require_language(db, account, language_id)
    text = read_text(data, "text", "la palabra")
    meaning = read_text(data, "meaning", "el significado")
    repeated = db.execute(
        "SELECT id FROM words WHERE account = ? AND language_id = ? AND text = ?",
        (account, language_id, text),
    ).fetchone()
    if repeated:
        raise Refusal(409, "Esa palabra ya está en la lengua; añade muestras a la existente o escribe otra.")
    total = db.execute(
        "SELECT COUNT(*) AS total FROM words WHERE account = ? AND language_id = ?",
        (account, language_id),
    ).fetchone()["total"]
    if total >= MAX_WORDS:
        raise Refusal(409, f"Esta lengua ya tiene el máximo de {MAX_WORDS} palabras; usa las existentes.")
    cursor = db.execute(
        "INSERT INTO words (account, language_id, text, meaning) VALUES (?, ?, ?, ?)",
        (account, language_id, text, meaning),
    )
    return 201, {
        "id": cursor.lastrowid,
        "language_id": language_id,
        "text": text,
        "meaning": meaning,
    }


def require_word(db, account, word_id):
    row = db.execute(
        "SELECT id FROM words WHERE account = ? AND id = ?",
        (account, word_id),
    ).fetchone()
    if row is None:
        raise Refusal(404, "No encontramos esa palabra en tu cuenta; elige una de tu lista.")


# --- Muestras ---

def sample_to_dict(row):
    sample = dict(row)
    sample["consent"] = bool(sample["consent"])
    sample["features"] = json.loads(sample["features"])
    return sample


def list_samples(db, account, word_id):
    require_word(db, account, word_id)
    rows = db.execute(
        "SELECT id, word_id, speaker, consent, consent_date, purpose, features "
        "FROM samples WHERE account = ? AND word_id = ? ORDER BY id",
        (account, word_id),
    ).fetchall()
    return 200, {"samples": [sample_to_dict(row) for row in rows]}


def create_sample(db, account, word_id, data):
    require_word(db, account, word_id)
    check_consent(data.get("consent"))
    speaker = check_speaker(data.get("speaker"))
    consent_date = check_consent_date(data.get("consent_date"))
    purpose = read_text(data, "purpose", "la finalidad", MAX_PURPOSE)
    features = check_features(data.get("features"))
    total = db.execute(
        "SELECT COUNT(*) AS total FROM samples WHERE account = ? AND word_id = ?",
        (account, word_id),
    ).fetchone()["total"]
    if total >= MAX_SAMPLES:
        raise Refusal(409, f"Esta palabra ya tiene el máximo de {MAX_SAMPLES} muestras; graba otra palabra.")
    cursor = db.execute(
        "INSERT INTO samples "
        "(account, word_id, speaker, consent, consent_date, purpose, features) "
        "VALUES (?, ?, ?, 1, ?, ?, ?)",
        (account, word_id, speaker, consent_date, purpose, json.dumps(features)),
    )
    return 201, {
        "id": cursor.lastrowid,
        "word_id": word_id,
        "speaker": speaker,
        "consent": True,
        "consent_date": consent_date,
        "purpose": purpose,
        "features": features,
    }


def delete_speaker(db, account, speaker):
    check_speaker(speaker)
    cursor = db.execute(
        "DELETE FROM samples WHERE account = ? AND speaker = ?",
        (account, speaker),
    )
    return 200, {"message": f"borradas: {cursor.rowcount}"}


# --- Entrada del servicio ---

def route(db, account, method, path, data):
    if path == "/api/languages":
        if method == "GET":
            return list_languages(db, account)
        if method == "POST":
            return create_language(db, account, data)

    match = WORDS_PATH.fullmatch(path)
    if match:
        language_id = int(match.group(1))
        if method == "GET":
            return list_words(db, account, language_id)
        if method == "POST":
            return create_word(db, account, language_id, data)

    match = SAMPLES_PATH.fullmatch(path)
    if match:
        word_id = int(match.group(1))
        if method == "GET":
            return list_samples(db, account, word_id)
        if method == "POST":
            return create_sample(db, account, word_id, data)

    match = SPEAKER_PATH.fullmatch(path)
    if match and method == "DELETE":
        return delete_speaker(db, account, match.group(1))

    raise Refusal(404, "Esa operación no existe; revisa la dirección y el método.")


def handle(db, account, method, path, data):
    """Atiende una petición de la cuenta y devuelve (status, dict)."""
    if data is None:
        data = {}
    try:
        if not isinstance(data, dict):
            raise Refusal(400, "Envía los datos como un objeto JSON con sus campos.")
        return route(db, account, method, path, data)
    except Refusal as refusal:
        return refusal.status, {"error": refusal.message}


def seed(db, account):
    """Añade una lengua ficticia con palabras inventadas si la cuenta está vacía.

    No crea muestras: cada una exige el consentimiento de un hablante.
    """
    existing = db.execute(
        "SELECT id FROM languages WHERE account = ? LIMIT 1", (account,)
    ).fetchone()
    if existing:
        return
    language_id = db.execute(
        "INSERT INTO languages (account, name, variety, place) VALUES (?, ?, ?, ?)",
        (account, "Lengua ficticia de ejemplo", "Variedad inventada", "Valle imaginario"),
    ).lastrowid
    for text, meaning in (("talumi", "agua"), ("oreka", "casa"), ("simbau", "sol")):
        db.execute(
            "INSERT INTO words (account, language_id, text, meaning) VALUES (?, ?, ?, ?)",
            (account, language_id, text, meaning + " (ejemplo inventado)"),
        )