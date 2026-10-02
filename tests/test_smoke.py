"""Prueba trivial: solo comprueba que la CI y el paquete estan bien armados."""

import app


def test_el_paquete_app_se_importa():
    assert app is not None
