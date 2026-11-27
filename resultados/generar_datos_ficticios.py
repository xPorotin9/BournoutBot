"""Genera datos FICTICIOS para probar el analisis del capitulo de resultados.

Crea tres archivos con la misma forma que tendran los datos reales:
  datos_ficticios/encuesta_pre.csv   BAT-12 antes del piloto
  datos_ficticios/encuesta_post.csv  BAT-12 despues + SUS + preguntas abiertas
  datos_ficticios/chatbot_ficticio.db  misma estructura que app/storage/models.py

Nada de esto es real. Sirve solo para ver como quedan tablas y graficos.
"""

import hashlib
import random
import sqlite3
from datetime import date, datetime, timedelta, time
from pathlib import Path

import numpy as np
import pandas as pd

SEMILLA = 7
SALT = "salt-de-prueba"
N_INSCRITOS = 18
N_ABANDONAN = 2
INICIO = datetime(2026, 10, 26, 13, 0)  # lunes 08:00 en Lima = 13:00 UTC (la BD guarda UTC)
DIAS = 28

DIMENSIONES = {"AG": 3, "DM": 3, "DC": 3, "DE": 3}  # BAT-12
EMOCIONES = ["estres", "tristeza", "ansiedad", "frustracion", "cansancio", "positivo", "neutro"]
PESOS_EMO = [0.27, 0.08, 0.17, 0.10, 0.18, 0.10, 0.10]

ABIERTAS_1 = [
    "me ayudo a ordenar mis entregas de la semana",
    "poder desahogarme a la hora que sea",
    "que me recordara los examenes en el calendario",
    "que respondia rapido y sin juzgar",
    "agendar tareas solo escribiendo",
    "me calmaba un poco cuando estaba estresado",
]
ABIERTAS_2 = [
    "a veces respondia muy largo",
    "no entendia bien cuando ponia la fecha como 'el otro jueves'",
    "repetia algunas frases",
    "nada en especial",
    "tuve que vincular google calendar dos veces",
    "a veces se demoraba en contestar",
]


def hash_wa(numero: str) -> str:
    digitos = "".join(c for c in numero if c.isdigit())
    return hashlib.sha256(f"{SALT}:{digitos}".encode()).hexdigest()


def items_bat(rng, nivel: float) -> dict:
    fila = {}
    for dim, n in DIMENSIONES.items():
        ajuste = {"AG": 0.35, "DM": -0.1, "DC": 0.05, "DE": -0.25}[dim]
        for i in range(1, n + 1):
            v = rng.normal(nivel + ajuste, 0.55)
            fila[f"{dim}{i}"] = int(np.clip(round(v), 1, 5))
    return fila


def items_sus(rng, base: float) -> dict:
    fila = {}
    base = base + rng.normal(0, 0.45)
    for i in range(1, 11):
        # impares positivas, pares negativas
        media = base if i % 2 else 6 - base
        fila[f"SUS{i}"] = int(np.clip(round(rng.normal(media, 0.5)), 1, 5))
    return fila


def main() -> None:
    rng = np.random.default_rng(SEMILLA)
    random.seed(SEMILLA)
    salida = Path(__file__).parent / "datos_ficticios"
    salida.mkdir(exist_ok=True)

    celulares = [f"9{rng.integers(10_000_000, 99_999_999)}" for _ in range(N_INSCRITOS)]
    nivel_pre = rng.normal(3.25, 0.45, N_INSCRITOS)
    actividad = rng.gamma(2.2, 1.0, N_INSCRITOS)  # que tan seguido usa el bot
    actividad = actividad / actividad.mean()

    pre, post = [], []
    for k, cel in enumerate(celulares):
        cod = f"P{k + 1:02d}"
        pre.append(
            {
                "codigo": cod,
                "celular": cel,
                "sexo": random.choice("FM"),
                "edad": int(rng.integers(18, 26)),
                "ciclo": int(rng.integers(3, 11)),
                **items_bat(rng, nivel_pre[k]),
            }
        )
        if k >= N_INSCRITOS - N_ABANDONAN:
            continue
        mejora = 0.25 + 0.22 * actividad[k] + rng.normal(0, 0.2)
        post.append(
            {
                "codigo": cod,
                "celular": cel,
                **items_bat(rng, nivel_pre[k] - mejora),
                **items_sus(rng, 3.75 + 0.25 * min(actividad[k], 1.6)),
                "que_te_ayudo": random.choice(ABIERTAS_1),
                "que_mejorarias": random.choice(ABIERTAS_2),
            }
        )
    pd.DataFrame(pre).to_csv(salida / "encuesta_pre.csv", index=False)
    pd.DataFrame(post).to_csv(salida / "encuesta_post.csv", index=False)

    db = salida / "chatbot_ficticio.db"
    db.unlink(missing_ok=True)
    con = sqlite3.connect(db)
    con.executescript("""
    CREATE TABLE users (id INTEGER PRIMARY KEY, wa_hash VARCHAR(64), estado_onboarding VARCHAR,
        consentimiento_at DATETIME, created_at DATETIME);
    CREATE TABLE messages (id INTEGER PRIMARY KEY, user_id INTEGER, rol VARCHAR(16), texto TEXT,
        emocion VARCHAR(32), created_at DATETIME);
    CREATE TABLE crisis_events (id INTEGER PRIMARY KEY, user_id INTEGER, tipo_senal VARCHAR(32),
        created_at DATETIME);
    CREATE TABLE tasks (id INTEGER PRIMARY KEY, user_id INTEGER, titulo VARCHAR(120),
        descripcion TEXT, fecha DATE, hora TIME, estado VARCHAR, google_event_id VARCHAR(255),
        created_at DATETIME);
    """)
    for k, cel in enumerate(celulares):
        uid = k + 1
        alta = INICIO + timedelta(hours=float(rng.uniform(0, 30)))
        con.execute(
            "INSERT INTO users VALUES (?,?,?,?,?)",
            (uid, hash_wa(cel), "ACEPTADO", alta.isoformat(), alta.isoformat()),
        )
        abandona = k >= N_INSCRITOS - N_ABANDONAN
        ultimo_dia = int(rng.integers(5, 11)) if abandona else DIAS
        for d in range(ultimo_dia):
            semana = d // 7
            # el uso baja un poco con las semanas, y sube en semana 3 (examenes)
            factor = [1.0, 0.85, 1.15, 0.75][semana]
            if rng.random() > min(0.9, 0.35 * actividad[k] * factor + 0.15):
                continue
            n_msj = int(rng.poisson(3.2 * factor)) + 1
            for _ in range(n_msj):
                hora = int(rng.choice(range(7, 24), p=_pesos_hora()))
                t = INICIO + timedelta(days=d, hours=hora - 8, minutes=int(rng.integers(0, 60)))
                emo = rng.choice(EMOCIONES, p=PESOS_EMO)
                con.execute(
                    "INSERT INTO messages (user_id,rol,texto,emocion,created_at) "
                    "VALUES (?,?,?,?,?)",
                    (uid, "user", "[texto ficticio]", emo, t.isoformat()),
                )
                con.execute(
                    "INSERT INTO messages (user_id,rol,texto,emocion,created_at) "
                    "VALUES (?,?,?,?,?)",
                    (uid, "assistant", "[respuesta]", None, (t + timedelta(seconds=4)).isoformat()),
                )
            if rng.random() < 0.45 * actividad[k]:
                t = INICIO + timedelta(days=d, hours=int(rng.integers(1, 14)))
                estado = rng.choice(["CONFIRMADA", "DESCARTADA", "PROPUESTA"], p=[0.78, 0.14, 0.08])
                fecha = (t + timedelta(days=int(rng.integers(1, 8)))).date()
                con.execute(
                    "INSERT INTO tasks (user_id,titulo,fecha,hora,estado,google_event_id,"
                    "created_at) VALUES (?,?,?,?,?,?,?)",
                    (
                        uid,
                        "[tarea]",
                        fecha.isoformat(),
                        time(int(rng.integers(8, 22))).isoformat(),
                        estado,
                        "evt" if estado == "CONFIRMADA" else None,
                        t.isoformat(),
                    ),
                )
    # dos senales de crisis ficticias
    for uid, d in [(4, 9), (11, 17)]:
        con.execute(
            "INSERT INTO crisis_events (user_id,tipo_senal,created_at) VALUES (?,?,?)",
            (uid, "frase_riesgo", (INICIO + timedelta(days=d, hours=14)).isoformat()),
        )
    con.commit()
    con.close()
    print("Datos ficticios en", salida)


def _pesos_hora() -> list[float]:
    base = np.array([1, 1, 1.2, 1.2, 1, 1.3, 1.5, 1.2, 1.2, 1.4, 1.6, 1.8, 2.2, 2.6, 3.0, 3.2, 2.4])
    return list(base / base.sum())


if __name__ == "__main__":
    _ = date  # evita aviso de import sin uso
    main()
