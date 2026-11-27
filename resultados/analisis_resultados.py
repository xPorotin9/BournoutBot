"""Analisis de resultados del piloto (capitulo 2: analisis e interpretacion).

Uso:
    python analisis_resultados.py                 -> corre con los datos ficticios
    python analisis_resultados.py --real          -> corre con tus datos reales

Para tus datos reales, ajusta la seccion CONFIG REAL de abajo:
  - las rutas de las encuestas (export de Google Forms en CSV)
  - la ruta de chatbot.db
  - el PRIVACY_SALT de tu .env (para unir encuesta con usuario del bot)
  - la fecha de inicio del piloto

Las encuestas deben tener una columna "celular" (o "codigo" y una tabla de
correspondencia) y una columna por item: AG1..., DM1..., DC1..., DE1..., SUS1...SUS10.
Sirve tanto para BAT-12 como para BAT-23: toma todas las columnas de cada prefijo.

Salida: carpeta salida/ con tablas en CSV, figuras PNG y resumen.txt.
"""

import argparse
import hashlib
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

AQUI = Path(__file__).parent

CONFIG_FICTICIA = {
    "pre": AQUI / "datos_ficticios/encuesta_pre.csv",
    "post": AQUI / "datos_ficticios/encuesta_post.csv",
    "db": AQUI / "datos_ficticios/chatbot_ficticio.db",
    "salt": "salt-de-prueba",
    "inicio": "2026-10-26",
    "salida": AQUI / "salida_ficticia",
}

# ---- CONFIG REAL: cambia esto ----
CONFIG_REAL = {
    "pre": AQUI / "datos_reales/encuesta_pre.csv",
    "post": AQUI / "datos_reales/encuesta_post.csv",
    "db": AQUI.parent / "chatbot.db",
    "salt": "PEGA_AQUI_TU_PRIVACY_SALT",
    "inicio": "2026-10-26",
    "salida": AQUI / "salida_real",
}

DIMENSIONES = {
    "AG": "Agotamiento",
    "DM": "Distanciamiento mental",
    "DC": "Deterioro cognitivo",
    "DE": "Deterioro emocional",
}
AZUL, NARANJA, GRIS = "#2a78d6", "#eb6834", "#52514e"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#b5b4ad",
        "axes.grid": True,
        "grid.color": "#e6e5e0",
        "grid.linewidth": 0.6,
        "axes.axisbelow": True,
        "figure.dpi": 150,
        "savefig.bbox": "tight",
    }
)


# ---------- utilidades ----------
def hash_wa(numero, salt: str) -> str:
    digitos = "".join(c for c in str(numero) if c.isdigit())
    return hashlib.sha256(f"{salt}:{digitos}".encode()).hexdigest()


def puntajes_bat(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame({"codigo": df["codigo"]})
    for pref in DIMENSIONES:
        cols = [c for c in df.columns if c.startswith(pref) and c[len(pref) :].isdigit()]
        out[pref] = df[cols].mean(axis=1)
    item_cols = [c for c in df.columns if c[:2] in DIMENSIONES and c[2:].isdigit()]
    out["BAT"] = df[item_cols].mean(axis=1)
    return out


def puntaje_sus(df: pd.DataFrame) -> pd.Series:
    impares = sum(df[f"SUS{i}"] - 1 for i in (1, 3, 5, 7, 9))
    pares = sum(5 - df[f"SUS{i}"] for i in (2, 4, 6, 8, 10))
    return (impares + pares) * 2.5


def adjetivo_bangor(x: float) -> str:
    for lim, txt in [
        (85.5, "Excelente"),
        (72.6, "Bueno"),
        (52.1, "Aceptable (OK)"),
        (38.6, "Pobre"),
    ]:
        if x >= lim:
            return txt
    return "Muy pobre"


def alfa_cronbach(items: pd.DataFrame) -> float:
    k = items.shape[1]
    return k / (k - 1) * (1 - items.var(ddof=1).sum() / items.sum(axis=1).var(ddof=1))


def descriptiva(s: pd.Series) -> dict:
    return {
        "n": int(s.count()),
        "Media": s.mean(),
        "DE": s.std(ddof=1),
        "Mediana": s.median(),
        "Mín": s.min(),
        "Máx": s.max(),
    }


def comparar_pareado(pre: pd.Series, post: pd.Series) -> dict:
    dif = post - pre
    sw = stats.shapiro(dif)
    if sw.pvalue > 0.05:
        t = stats.ttest_rel(post, pre)
        dz = dif.mean() / dif.std(ddof=1)
        return {
            "Normalidad (S-W p)": sw.pvalue,
            "Prueba": "t pareada",
            "Estadístico": t.statistic,
            "p": t.pvalue,
            "Tamaño efecto": f"d = {abs(dz):.2f}",
            "Dif. media": dif.mean(),
        }
    w = stats.wilcoxon(post, pre)
    # correlacion biserial de rangos para muestras pareadas
    d = dif[dif != 0]
    rk = stats.rankdata(d.abs())
    rbc = (rk[d > 0].sum() - rk[d < 0].sum()) / rk.sum()
    return {
        "Normalidad (S-W p)": sw.pvalue,
        "Prueba": "Wilcoxon",
        "Estadístico": w.statistic,
        "p": w.pvalue,
        "Tamaño efecto": f"r = {abs(rbc):.2f}",
        "Dif. media": dif.mean(),
    }


# ---------- analisis ----------
def main(cfg: dict) -> None:
    sal = Path(cfg["salida"])
    sal.mkdir(exist_ok=True)
    lineas = []

    def log(*a):
        txt = " ".join(str(x) for x in a)
        print(txt)
        lineas.append(txt)

    pre_raw = pd.read_csv(cfg["pre"])
    post_raw = pd.read_csv(cfg["post"])
    inicio = pd.Timestamp(cfg["inicio"], tz="America/Lima")

    # 1. Participacion
    inscritos, completos = len(pre_raw), post_raw["codigo"].isin(pre_raw["codigo"]).sum()
    log("== PARTICIPACIÓN ==")
    log(
        f"Inscritos: {inscritos} | Completaron post: {completos} | "
        f"Abandono: {inscritos - completos} ({(inscritos - completos) / inscritos:.1%})"
    )
    for col in ("sexo", "edad", "ciclo"):
        if col in pre_raw:
            v = pre_raw[col]
            log(
                f"  {col}: "
                + (
                    str(v.value_counts().to_dict())
                    if not pd.api.types.is_numeric_dtype(v)
                    else f"media {v.mean():.1f} (DE {v.std():.1f}), rango {v.min()}-{v.max()}"
                )
            )

    # 2. Confiabilidad
    log("\n== CONFIABILIDAD (alfa de Cronbach) ==")
    conf = []
    for nombre, df in (("BAT pre", pre_raw), ("BAT post", post_raw)):
        cols = [c for c in df.columns if c[:2] in DIMENSIONES and c[2:].isdigit()]
        conf.append({"Instrumento": nombre, "Ítems": len(cols), "Alfa": alfa_cronbach(df[cols])})
    conf.append(
        {
            "Instrumento": "SUS",
            "Ítems": 10,
            "Alfa": alfa_cronbach(
                post_raw[[f"SUS{i}" for i in range(1, 11)]].assign(
                    **{f"SUS{i}": 6 - post_raw[f"SUS{i}"] for i in (2, 4, 6, 8, 10)}
                )
            ),
        }
    )
    t_conf = pd.DataFrame(conf).round(3)
    t_conf.to_csv(sal / "tabla_confiabilidad.csv", index=False)
    log(t_conf.to_string(index=False))

    # 3. BAT pre-post (solo quienes completaron ambas)
    bp = puntajes_bat(pre_raw).set_index("codigo")
    bq = puntajes_bat(post_raw).set_index("codigo")
    comunes = bp.index.intersection(bq.index)
    bp, bq = bp.loc[comunes], bq.loc[comunes]

    filas_desc, filas_inf = [], []
    for col, nombre in list(DIMENSIONES.items()) + [("BAT", "BAT total")]:
        for momento, df in (("Pre", bp), ("Post", bq)):
            filas_desc.append({"Variable": nombre, "Momento": momento, **descriptiva(df[col])})
        filas_inf.append({"Variable": nombre, **comparar_pareado(bp[col], bq[col])})
    t_desc = pd.DataFrame(filas_desc).round(2)
    t_inf = pd.DataFrame(filas_inf).round(4)
    t_desc.to_csv(sal / "tabla_bat_descriptiva.csv", index=False)
    t_inf.to_csv(sal / "tabla_bat_inferencial.csv", index=False)
    log("\n== BAT DESCRIPTIVA ==\n" + t_desc.to_string(index=False))
    log("\n== BAT INFERENCIAL ==\n" + t_inf.to_string(index=False))
    mejoraron = int((bq["BAT"] < bp["BAT"]).sum())
    log(f"Bajaron su puntaje BAT: {mejoraron} de {len(comunes)}")

    # 4. SUS
    sus = pd.Series(puntaje_sus(post_raw).values, index=post_raw["codigo"], name="SUS")
    ic = stats.t.interval(0.95, len(sus) - 1, loc=sus.mean(), scale=stats.sem(sus))
    t68 = stats.ttest_1samp(sus, 68)
    t_sus = pd.DataFrame(
        [
            {
                **descriptiva(sus),
                "IC95 inf": ic[0],
                "IC95 sup": ic[1],
                "t vs 68": t68.statistic,
                "p": t68.pvalue,
                "Adjetivo (Bangor)": adjetivo_bangor(sus.mean()),
            }
        ]
    ).round(3)
    t_sus.to_csv(sal / "tabla_sus.csv", index=False)
    cats = sus.apply(adjetivo_bangor).value_counts()
    log("\n== SUS ==\n" + t_sus.to_string(index=False))
    log("Por categoría: " + str(cats.to_dict()))

    # 5. Uso del bot (desde chatbot.db)
    con = sqlite3.connect(cfg["db"])
    users = pd.read_sql("SELECT id, wa_hash, estado_onboarding FROM users", con)
    msgs = pd.read_sql("SELECT user_id, rol, emocion, created_at FROM messages", con)
    tareas = pd.read_sql("SELECT user_id, estado, created_at FROM tasks", con)
    crisis = pd.read_sql("SELECT user_id, created_at FROM crisis_events", con)
    con.close()

    for df in (msgs, tareas, crisis):
        df["created_at"] = pd.to_datetime(df["created_at"], format="mixed", utc=True).dt.tz_convert(
            "America/Lima"
        )
    msgs = msgs[msgs["rol"] == "user"]
    for df in (msgs, tareas):
        df["semana"] = ((df["created_at"] - inicio).dt.days // 7 + 1).clip(lower=1, upper=4)

    mapa = {hash_wa(c, cfg["salt"]): cod for c, cod in zip(pre_raw["celular"], pre_raw["codigo"])}
    users["codigo"] = users["wa_hash"].map(mapa)
    sin_unir = users["codigo"].isna().sum()
    if sin_unir:
        log(f"\nAVISO: {sin_unir} usuarios del bot no se unieron con la encuesta (revisa el salt).")
    uid2cod = users.set_index("id")["codigo"]

    por_user = (
        pd.DataFrame(
            {
                "mensajes": msgs.groupby("user_id").size(),
                "dias_activos": msgs.groupby("user_id")["created_at"].apply(
                    lambda s: s.dt.date.nunique()
                ),
                "tareas_propuestas": tareas.groupby("user_id").size(),
                "tareas_confirmadas": tareas[tareas["estado"] == "CONFIRMADA"]
                .groupby("user_id")
                .size(),
            }
        )
        .fillna(0)
        .astype(int)
    )
    por_user["codigo"] = uid2cod.reindex(por_user.index).values
    por_user.to_csv(sal / "uso_por_participante.csv")

    t_uso = pd.DataFrame(
        [
            {"Indicador": k, **descriptiva(por_user[k])}
            for k in ["mensajes", "dias_activos", "tareas_propuestas", "tareas_confirmadas"]
        ]
    ).round(2)
    t_uso.to_csv(sal / "tabla_uso_descriptiva.csv", index=False)
    log("\n== USO (por participante) ==\n" + t_uso.to_string(index=False))
    log(
        f"Total mensajes de estudiantes: {len(msgs)} | Tareas propuestas: {len(tareas)} | "
        f"confirmadas: {(tareas['estado'] == 'CONFIRMADA').sum()} "
        f"({(tareas['estado'] == 'CONFIRMADA').mean():.1%})"
    )
    log(
        f"Eventos de crisis derivados: {len(crisis)} (usuarios distintos: {crisis['user_id'].nunique()})"
    )

    semanal = (
        pd.DataFrame(
            {
                "usuarios_activos": msgs.groupby("semana")["user_id"].nunique(),
                "mensajes": msgs.groupby("semana").size(),
                "tareas": tareas.groupby("semana").size(),
            }
        )
        .fillna(0)
        .astype(int)
    )
    semanal["retencion_%"] = (semanal["usuarios_activos"] / len(users) * 100).round(1)
    semanal.to_csv(sal / "tabla_uso_semanal.csv")
    log("\n== USO SEMANAL ==\n" + semanal.to_string())

    emo = msgs["emocion"].fillna("neutro").value_counts()
    t_emo = pd.DataFrame({"Mensajes": emo, "%": (emo / emo.sum() * 100).round(1)})
    t_emo.to_csv(sal / "tabla_emociones.csv")
    log("\n== ESTADOS EMOCIONALES DETECTADOS ==\n" + t_emo.to_string())

    franjas = (
        pd.cut(
            msgs["created_at"].dt.hour,
            [0, 6, 12, 18, 24],
            right=False,
            labels=["00-06 h", "06-12 h", "12-18 h", "18-24 h"],
        )
        .value_counts()
        .sort_index()
    )
    log("\nMensajes por franja horaria: " + str(franjas.to_dict()))

    # 6. Relacion uso - cambio en BAT
    cambio = (bq["BAT"] - bp["BAT"]).rename("cambio_BAT")
    rel = por_user.set_index("codigo").join(cambio, how="inner").join(sus, how="inner")
    rel.to_csv(sal / "relacion_uso_resultados.csv")
    log("\n== CORRELACIONES (Spearman) ==")
    for a, b in [
        ("mensajes", "cambio_BAT"),
        ("dias_activos", "cambio_BAT"),
        ("tareas_confirmadas", "cambio_BAT"),
        ("SUS", "cambio_BAT"),
    ]:
        r = stats.spearmanr(rel[a], rel[b])
        log(f"  {a} vs {b}: rho = {r.statistic:.3f}, p = {r.pvalue:.4f}")

    # 7. Respuestas abiertas (para codificar a mano)
    abiertas = [
        c
        for c in post_raw.columns
        if not pd.api.types.is_numeric_dtype(post_raw[c]) and c not in ("codigo", "celular")
    ]
    if abiertas:
        post_raw[["codigo"] + abiertas].to_csv(sal / "respuestas_abiertas.csv", index=False)
        for c in abiertas:
            log(f"\n== ABIERTA: {c} ==\n" + post_raw[c].value_counts().to_string())

    # ---------- figuras ----------
    # F1 pre-post por participante (lineas pareadas)
    fig, ax = plt.subplots(figsize=(4.8, 4))
    for c in comunes:
        ax.plot([0, 1], [bp.loc[c, "BAT"], bq.loc[c, "BAT"]], color="#b5b4ad", lw=1, zorder=1)
    ax.scatter(
        [0] * len(comunes),
        bp["BAT"],
        color=NARANJA,
        s=28,
        zorder=2,
        label="Pre",
        edgecolor="white",
        linewidth=1,
    )
    ax.scatter(
        [1] * len(comunes),
        bq["BAT"],
        color=AZUL,
        s=28,
        zorder=2,
        label="Post",
        edgecolor="white",
        linewidth=1,
    )
    ax.plot(
        [0, 1], [bp["BAT"].mean(), bq["BAT"].mean()], color="#0b0b0b", lw=2, zorder=3, label="Media"
    )
    ax.set_xticks([0, 1], ["Pre", "Post"])
    ax.set_xlim(-0.3, 1.3)
    ax.set_ylabel("Puntaje BAT (1-5)")
    ax.legend(frameon=False, loc="upper right")
    fig.savefig(sal / "fig1_bat_pre_post.png")
    plt.close(fig)

    # F2 dimensiones pre vs post (barras agrupadas)
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    x = np.arange(len(DIMENSIONES) + 1)
    etiquetas = list(DIMENSIONES.values()) + ["BAT total"]
    claves = list(DIMENSIONES) + ["BAT"]
    ax.bar(x - 0.19, [bp[k].mean() for k in claves], 0.36, color=NARANJA, label="Pre")
    ax.bar(x + 0.19, [bq[k].mean() for k in claves], 0.36, color=AZUL, label="Post")
    for i, k in enumerate(claves):
        ax.text(
            i - 0.19,
            bp[k].mean() + 0.05,
            f"{bp[k].mean():.2f}",
            ha="center",
            fontsize=8,
            color=GRIS,
        )
        ax.text(
            i + 0.19,
            bq[k].mean() + 0.05,
            f"{bq[k].mean():.2f}",
            ha="center",
            fontsize=8,
            color=GRIS,
        )
    ax.set_xticks(x, [e.replace(" ", "\n", 1) for e in etiquetas], fontsize=8.5)
    ax.set_ylabel("Media (1-5)")
    ax.set_ylim(0, 5)
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, ncol=2, loc="upper right")
    fig.savefig(sal / "fig2_bat_dimensiones.png")
    plt.close(fig)

    # F3 SUS por participante
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    s = sus.sort_values()
    ax.barh(range(len(s)), s.values, color=AZUL, height=0.65)
    ax.axvline(68, color=GRIS, ls="--", lw=1)
    ax.set_ylim(-0.6, len(s) + 0.8)
    ax.text(68.8, len(s) + 0.1, "referencia: 68", fontsize=8, color=GRIS)
    ax.set_yticks(range(len(s)), s.index, fontsize=7.5)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Puntaje SUS (0-100)")
    ax.grid(axis="y", visible=False)
    fig.savefig(sal / "fig3_sus.png")
    plt.close(fig)

    # F4 uso semanal
    fig, ax = plt.subplots(figsize=(5.6, 3.2))
    ax.bar(semanal.index, semanal["mensajes"], color=AZUL, width=0.55)
    for i, v in semanal["mensajes"].items():
        ax.text(i, v + max(semanal["mensajes"]) * 0.02, str(v), ha="center", fontsize=8, color=GRIS)
    ax.set_xticks(semanal.index, [f"Semana {i}" for i in semanal.index])
    ax.set_ylabel("Mensajes enviados")
    ax.grid(axis="x", visible=False)
    fig.savefig(sal / "fig4_uso_semanal.png")
    plt.close(fig)

    # F5 estados emocionales
    fig, ax = plt.subplots(figsize=(5.6, 3.2))
    nombres = {
        "estres": "Estrés",
        "tristeza": "Tristeza",
        "ansiedad": "Ansiedad",
        "frustracion": "Frustración",
        "cansancio": "Cansancio",
        "positivo": "Positivo",
        "neutro": "Neutro",
    }
    e = t_emo["%"].sort_values().rename(index=lambda k: nombres.get(k, k))
    ax.barh(e.index, e.values, color=AZUL, height=0.6)
    for i, v in enumerate(e.values):
        ax.text(v + 0.4, i, f"{v:.1f}%", va="center", fontsize=8, color=GRIS)
    ax.set_xlabel("% de mensajes")
    ax.grid(axis="y", visible=False)
    fig.savefig(sal / "fig5_emociones.png")
    plt.close(fig)

    # F6 uso vs cambio
    fig, ax = plt.subplots(figsize=(4.8, 3.6))
    ax.scatter(rel["mensajes"], rel["cambio_BAT"], color=AZUL, s=36, edgecolor="white", linewidth=1)
    ax.axhline(0, color=GRIS, lw=0.8)
    ax.set_xlabel("Mensajes enviados en el piloto")
    ax.set_ylabel("Cambio en BAT (post - pre)")
    fig.savefig(sal / "fig6_uso_vs_cambio.png")
    plt.close(fig)

    (sal / "resumen.txt").write_text("\n".join(lineas), encoding="utf-8")
    print(f"\nListo. Revisa la carpeta {sal}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true", help="usar CONFIG_REAL")
    main(CONFIG_REAL if ap.parse_args().real else CONFIG_FICTICIA)
