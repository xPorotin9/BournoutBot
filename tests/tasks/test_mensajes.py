"""Sprint 3 - textos del modulo de tareas."""

from datetime import date, time

from app.tasks import mensajes


def test_el_resumen_con_hora_muestra_el_rango_de_una_hora():
    texto = mensajes.resumen("Examen de cálculo", date(2026, 10, 2), time(10, 0))

    assert "*Examen de cálculo*" in texto
    assert "vie. 2 oct · 10:00 a 11:00" in texto


def test_el_resumen_sin_hora_dice_todo_el_dia():
    texto = mensajes.resumen("Entrega", date(2026, 12, 7), None)

    assert "lun. 7 dic · todo el día" in texto


def test_un_evento_de_noche_no_muestra_una_hora_imposible():
    texto = mensajes.resumen("Entrega", date(2026, 12, 7), time(23, 30))

    assert "23:30 a 00:30" in texto


def test_la_propuesta_explica_como_responder():
    texto = mensajes.propuesta("Examen", date(2026, 10, 2), time(10, 0))

    assert "sí" in texto.lower()
    assert "no" in texto.lower()


def test_el_resumen_usa_la_hora_de_fin_que_dio_la_persona():
    texto = mensajes.resumen("Estudiar", date(2026, 11, 14), time(9, 0), time(12, 0))

    assert "09:00 a 12:00" in texto
