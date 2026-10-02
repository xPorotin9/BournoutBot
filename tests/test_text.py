"""Normalizacion de texto compartida por onboarding y deteccion de crisis."""

from app.text import normalizar


def test_quita_tildes_y_pasa_a_minusculas():
    assert normalizar("Sí, ACEPTO") == "si acepto"


def test_quita_signos_de_puntuacion_y_espacios_de_sobra():
    assert normalizar("  ¡Acepto!  ") == "acepto"
    assert normalizar("acepto.") == "acepto"


def test_conserva_la_enie_porque_cambia_el_significado():
    assert normalizar("MAÑANA") == "mañana"


def test_texto_vacio_no_revienta():
    assert normalizar("") == ""
    assert normalizar("   ") == ""
