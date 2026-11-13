"""Sprint 3 - cifrado del token de Google y firma del enlace de vinculacion.

El refresh token da acceso al calendario de una persona: no puede quedar en
claro en la base. Y el enlace que se manda por WhatsApp no puede ser
adivinable, porque quien lo abre vincula SU Google a ese usuario.
"""

import pytest

from app.calendar import seguridad

SECRETO = "secreto-de-prueba"


def test_el_token_cifrado_no_se_parece_al_original():
    cifrado = seguridad.cifrar("1//refresh-token", SECRETO)

    assert "refresh-token" not in cifrado


def test_lo_que_se_cifra_se_puede_descifrar_con_el_mismo_secreto():
    cifrado = seguridad.cifrar("1//refresh-token", SECRETO)

    assert seguridad.descifrar(cifrado, SECRETO) == "1//refresh-token"


def test_con_otro_secreto_no_se_puede_descifrar():
    cifrado = seguridad.cifrar("1//refresh-token", SECRETO)

    with pytest.raises(seguridad.TokenIlegible):
        seguridad.descifrar(cifrado, "otro-secreto")


def test_el_state_firmado_devuelve_el_usuario():
    state = seguridad.firmar_state(42, SECRETO)

    assert seguridad.leer_state(state, SECRETO) == 42


@pytest.mark.parametrize("state", ["", "42", "42.firma-falsa", "abc.def", "1.2.3"])
def test_un_state_alterado_no_identifica_a_nadie(state):
    assert seguridad.leer_state(state, SECRETO) is None


def test_no_se_puede_cambiar_el_usuario_conservando_la_firma():
    state = seguridad.firmar_state(42, SECRETO)
    firma = state.split(".", 1)[1]

    assert seguridad.leer_state(f"43.{firma}", SECRETO) is None
