"""Plan de pruebas (Evidencia 3), caja blanca: caminos basicos y ciclos.

C1-C5   -> caminos independientes de interpretar_respuesta (V(G) = 5)
CI-01..08 -> ciclos anidados de extraer_mensajes (0, 1 y N iteraciones)
"""

import pytest

from app.onboarding.flow import interpretar_respuesta
from app.whatsapp.payloads import extraer_mensajes


@pytest.mark.parametrize(
    ("id_caso", "texto", "esperado"),
    [
        ("C1", "no acepto", "rechaza"),  # esta en RECHAZOS
        ("C2", "acepto", "acepta"),  # esta en ACEPTACIONES
        ("C3", "no, la verdad no acepto nada", "rechaza"),  # negacion antes de acepto
        ("C4", "bueno, yo acepto los terminos", "acepta"),  # acepto suelto
        ("C5", "mmm no se", "ambiguo"),  # ningun camino anterior
    ],
)
def test_caminos_basicos_interpretar_respuesta(id_caso, texto, esperado):
    assert interpretar_respuesta(texto) == esperado, id_caso


def _msg(i="m1", tipo="text", cuerpo="hola"):
    m = {"from": "519", "id": i, "type": tipo}
    if tipo == "text":
        m["text"] = {"body": cuerpo}
    return m


def _payload(entradas):
    return {"entry": entradas}


def _entrada(*mensajes_por_cambio):
    return {"changes": [{"value": {"messages": list(ms)}} for ms in mensajes_por_cambio]}


def test_ci01_payload_que_no_es_dict():
    assert extraer_mensajes("basura") == []


def test_ci02_entry_vacio():
    assert extraer_mensajes(_payload([])) == []


def test_ci03_entrada_sin_changes():
    assert extraer_mensajes(_payload([{}])) == []


def test_ci04_un_cambio_sin_mensajes():
    assert extraer_mensajes(_payload([_entrada([])])) == []


def test_ci05_un_cambio_un_mensaje():
    r = extraer_mensajes(_payload([_entrada([_msg()])]))
    assert [m.texto for m in r] == ["hola"]


def test_ci06_un_cambio_varios_mensajes():
    r = extraer_mensajes(_payload([_entrada([_msg("a"), _msg("b"), _msg("c")])]))
    assert [m.message_id for m in r] == ["a", "b", "c"]


def test_ci07_varias_entradas_y_cambios():
    p = _payload([_entrada([_msg("a")], [_msg("b")]), _entrada([_msg("c")])])
    assert [m.message_id for m in extraer_mensajes(p)] == ["a", "b", "c"]


def test_ci08_elementos_invalidos_se_saltan_sin_romper():
    p = _payload(
        ["x", {"changes": ["y", {"value": "z"}, {"value": {"messages": ["w", _msg("ok")]}}]}]
    )
    assert [m.message_id for m in extraer_mensajes(p)] == ["ok"]
