"""Sprint 3 - extraccion de tareas (HU-08, RF-0007)."""

from datetime import date, datetime, time

import pytest

from app.llm.fake import FakeLLM
from app.tasks import extractor

# Viernes 13 de noviembre de 2026, 4 de la tarde.
AHORA = datetime(2026, 11, 13, 16, 0)


@pytest.mark.parametrize(
    "texto",
    [
        "el viernes a las 10 tengo examen de cálculo",
        "mañana entrego el informe de física",
        "tengo exposición el 25 de noviembre",
        "agéndame una reunión de grupo",
        "recuérdame la práctica del lunes",
        "el 20/11 es la sustentación",
        "hoy a las 6pm hay asesoría",
    ],
)
def test_los_mensajes_con_fecha_o_pedido_de_agendar_pasan_el_filtro(texto):
    assert extractor.podria_ser_tarea(texto) is True


@pytest.mark.parametrize(
    "texto",
    [
        "estoy agotado",
        "tengo tres examenes y no duermo",
        "hola",
        "no sé qué hacer con mi vida",
    ],
)
def test_los_mensajes_sin_ninguna_pista_no_gastan_una_llamada_al_llm(texto):
    assert extractor.podria_ser_tarea(texto) is False


async def test_extrae_titulo_fecha_hora_y_descripcion():
    llm = FakeLLM(
        [
            '{"es_tarea": true, "titulo": "Examen de cálculo", "fecha": "2026-11-20", '
            '"hora": "10:00", "descripcion": "Unidad 3"}'
        ]
    )

    r = await extractor.extraer("el viernes a las 10 tengo examen de cálculo", llm, AHORA)

    assert r.es_tarea is True
    assert r.titulo == "Examen de cálculo"
    assert r.fecha == date(2026, 11, 20)
    assert r.hora == time(10, 0)
    assert r.descripcion == "Unidad 3"


async def test_el_modelo_recibe_la_fecha_de_hoy_para_resolver_el_viernes():
    llm = FakeLLM(['{"es_tarea": false}'])

    await extractor.extraer("el viernes tengo examen", llm, AHORA)

    assert "2026-11-13" in llm.calls[0].system
    assert "viernes" in llm.calls[0].system
    assert llm.calls[0].json_mode is True


async def test_sin_hora_la_tarea_es_valida_y_queda_sin_hora():
    llm = FakeLLM(['{"es_tarea": true, "titulo": "Informe", "fecha": "2026-11-20", "hora": null}'])

    r = await extractor.extraer("el viernes entrego el informe", llm, AHORA)

    assert r.fecha == date(2026, 11, 20)
    assert r.hora is None
    assert r.falta_fecha is False


@pytest.mark.parametrize(
    "fecha",
    ["null", '"pronto"', '"2026-13-45"', '"20/11/2026"'],
)
async def test_sin_una_fecha_valida_se_marca_que_falta_la_fecha(fecha):
    """HU-08: si no hay fecha valida, se pide aclaracion."""
    llm = FakeLLM(['{"es_tarea": true, "titulo": "Examen", "fecha": ' + fecha + "}"])

    r = await extractor.extraer("tengo examen pronto", llm, AHORA)

    assert r.es_tarea is True
    assert r.falta_fecha is True


async def test_una_fecha_que_ya_paso_tambien_pide_aclaracion():
    llm = FakeLLM(['{"es_tarea": true, "titulo": "Examen", "fecha": "2026-11-10"}'])

    r = await extractor.extraer("el martes tuve examen", llm, AHORA)

    assert r.falta_fecha is True


async def test_una_hora_invalida_se_ignora_y_la_tarea_sigue_siendo_valida():
    llm = FakeLLM(
        ['{"es_tarea": true, "titulo": "Examen", "fecha": "2026-11-20", "hora": "25:99"}']
    )

    r = await extractor.extraer("examen el viernes", llm, AHORA)

    assert r.hora is None
    assert r.falta_fecha is False


@pytest.mark.parametrize(
    "respuesta",
    [
        '{"es_tarea": false}',
        "no es json",
        "[]",
        '{"es_tarea": true}',
        '{"es_tarea": true, "titulo": "   ", "fecha": "2026-11-20"}',
    ],
)
async def test_cualquier_respuesta_rara_se_toma_como_que_no_hay_tarea(respuesta):
    llm = FakeLLM([respuesta])

    r = await extractor.extraer("mañana veremos", llm, AHORA)

    assert r.es_tarea is False


async def test_si_el_llm_falla_no_hay_tarea_y_no_se_propaga_el_error():
    llm = FakeLLM()
    llm.queue_timeout()

    r = await extractor.extraer("el viernes tengo examen", llm, AHORA)

    assert r.es_tarea is False


async def test_una_correccion_le_muestra_al_modelo_la_propuesta_anterior():
    """HU-09: 'no, es a las 11' se resuelve contra lo que ya se habia entendido."""
    llm = FakeLLM(
        [
            '{"es_tarea": true, "titulo": "Examen de cálculo", "fecha": "2026-11-20", "hora": "11:00"}'
        ]
    )
    anterior = extractor.TareaExtraida(
        es_tarea=True, titulo="Examen de cálculo", fecha=date(2026, 11, 20), hora=time(10, 0)
    )

    r = await extractor.extraer("no, es a las 11", llm, AHORA, anterior=anterior)

    assert r.hora == time(11, 0)
    assert "Examen de cálculo" in llm.calls[0].system
    assert "10:00" in llm.calls[0].system


# --- hora de fin -------------------------------------------------------------


async def test_extrae_la_hora_de_fin_cuando_la_persona_dice_hasta_cuando():
    llm = FakeLLM(
        [
            '{"es_tarea": true, "titulo": "Estudiar para el parcial", "fecha": "2026-11-14", '
            '"hora": "09:00", "hora_fin": "12:00", "descripcion": null}'
        ]
    )

    r = await extractor.extraer("mañana estudio de 9 hasta mediodía", llm, AHORA)

    assert r.hora == time(9, 0)
    assert r.hora_fin == time(12, 0)


async def test_el_modelo_sabe_que_mediodia_son_las_12():
    llm = FakeLLM(['{"es_tarea": false}'])

    await extractor.extraer("mañana de 9 hasta mediodía", llm, AHORA)

    system = llm.calls[0].system
    assert "hora_fin" in system
    assert "12:00" in system


@pytest.mark.parametrize("hora_fin", ['"08:00"', '"09:00"', '"25:00"', "null", '"tarde"'])
async def test_una_hora_de_fin_imposible_se_ignora(hora_fin):
    llm = FakeLLM(
        [
            '{"es_tarea": true, "titulo": "Estudiar", "fecha": "2026-11-14", '
            f'"hora": "09:00", "hora_fin": {hora_fin}}}'
        ]
    )

    r = await extractor.extraer("mañana estudio a las 9", llm, AHORA)

    assert r.hora == time(9, 0)
    assert r.hora_fin is None


async def test_sin_hora_de_inicio_no_hay_hora_de_fin():
    llm = FakeLLM(
        [
            '{"es_tarea": true, "titulo": "Estudiar", "fecha": "2026-11-14", '
            '"hora": null, "hora_fin": "12:00"}'
        ]
    )

    r = await extractor.extraer("mañana estudio", llm, AHORA)

    assert r.hora is None
    assert r.hora_fin is None


def test_las_clases_cuentan_como_compromiso_agendable():
    assert "clase" in extractor.prompts.EXTRACTOR_SYSTEM
