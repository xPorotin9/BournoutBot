"""Sprint 3 - entender un pedido de modificar o cancelar algo agendado (HU-11, HU-12)."""

from datetime import date, datetime, time

import pytest

from app.llm.fake import FakeLLM
from app.tasks import gestion
from app.tasks.gestion import ItemAgenda

AHORA = datetime(2026, 11, 27, 10, 0)  # viernes
AGENDA = [
    ItemAgenda(id=7, titulo="Parcial de cálculo", fecha=date(2026, 12, 4), hora=time(8, 0)),
    ItemAgenda(id=9, titulo="Reunión de grupo", fecha=date(2026, 12, 3), hora=time(16, 0)),
]


@pytest.mark.parametrize(
    "texto",
    [
        "cámbialo a las 5",
        "mueve el parcial al lunes",
        "pásalo para mañana",
        "pasa el parcial a las 5",
        "reprograma la reunión",
        "cancela la reunión del jueves",
        "borra el parcial",
        "elimina eso de mi calendario",
        "ya no tengo la reunión",
        "posterga la entrega",
    ],
)
def test_los_pedidos_de_cambio_pasan_el_filtro(texto):
    assert gestion.podria_ser_gestion(texto) is True


@pytest.mark.parametrize(
    "texto",
    ["mañana tengo examen", "estoy cansado", "mi vida cambió mucho", "qué pasa", "hola"],
)
def test_lo_demas_no_pasa_el_filtro(texto):
    assert gestion.podria_ser_gestion(texto) is False


async def test_entiende_una_modificacion_de_hora():
    llm = FakeLLM(['{"accion": "modificar", "id": 7, "hora": "17:00"}'])

    r = await gestion.interpretar("pasa el parcial a las 5 de la tarde", llm, AHORA, AGENDA)

    assert r.accion == "modificar"
    assert r.tarea_id == 7
    assert r.hora == time(17, 0)
    assert r.fecha is None and r.titulo is None


async def test_entiende_una_cancelacion():
    llm = FakeLLM(['{"accion": "cancelar", "id": 9}'])

    r = await gestion.interpretar("cancela la reunión", llm, AHORA, AGENDA)

    assert r.accion == "cancelar"
    assert r.tarea_id == 9


async def test_el_modelo_recibe_la_agenda_y_la_fecha_de_hoy():
    llm = FakeLLM(['{"accion": "ninguna"}'])

    await gestion.interpretar("cancela la reunión", llm, AHORA, AGENDA)

    system = llm.calls[0].system
    assert "2026-11-27" in system
    assert "id=7" in system and "Parcial de cálculo" in system and "2026-12-04" in system
    assert llm.calls[0].json_mode is True


async def test_un_id_que_no_esta_en_la_agenda_es_no_encontrada():
    llm = FakeLLM(['{"accion": "cancelar", "id": 999}'])

    r = await gestion.interpretar("cancela el examen de química", llm, AHORA, AGENDA)

    assert r.accion == "no_encontrada"


async def test_una_modificacion_sin_ningun_cambio_pide_el_dato():
    llm = FakeLLM(['{"accion": "modificar", "id": 7}'])

    r = await gestion.interpretar("cambia el parcial", llm, AHORA, AGENDA)

    assert r.accion == "falta_cambio"
    assert r.tarea_id == 7


async def test_una_fecha_pasada_no_se_acepta_como_cambio():
    llm = FakeLLM(['{"accion": "modificar", "id": 7, "fecha": "2026-11-01"}'])

    r = await gestion.interpretar("pásalo al 1 de noviembre", llm, AHORA, AGENDA)

    assert r.accion == "falta_cambio"


@pytest.mark.parametrize(
    "respuesta", ['{"accion": "ninguna"}', "no es json", '{"accion": "volar"}', "", "[]"]
)
async def test_lo_que_no_se_entiende_es_ninguna(respuesta):
    llm = FakeLLM([respuesta])

    r = await gestion.interpretar("cambia algo", llm, AHORA, AGENDA)

    assert r.accion == "ninguna"


async def test_si_el_llm_falla_es_ninguna():
    llm = FakeLLM()
    llm.queue_error()

    r = await gestion.interpretar("cancela la reunión", llm, AHORA, AGENDA)

    assert r.accion == "ninguna"
