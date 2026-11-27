"""Sesion del panel del investigador: cookie firmada y limite de intentos."""

from app.config import Settings
from app.web import sesion

SECRETO = "secreto-de-prueba"


def test_una_cookie_recien_creada_es_valida():
    assert sesion.leer(sesion.crear("JoMachaca", SECRETO), SECRETO) == "JoMachaca"


def test_una_cookie_alterada_no_vale():
    valor = sesion.crear("JoMachaca", SECRETO)
    usuario, vence, firma = valor.split("|")

    assert sesion.leer(f"otro|{vence}|{firma}", SECRETO) is None
    assert sesion.leer(f"{usuario}|{int(vence) + 99999}|{firma}", SECRETO) is None
    assert sesion.leer(valor, "otro-secreto") is None


def test_una_cookie_vencida_no_vale():
    valor = sesion.crear("JoMachaca", SECRETO, ahora=1000.0)

    assert sesion.leer(valor, SECRETO, ahora=1000.0 + sesion.DURACION_SEGUNDOS + 1) is None


def test_basura_no_rompe_nada():
    for valor in (None, "", "a|b", "a|b|c|d", "x|no-numero|firma"):
        assert sesion.leer(valor, SECRETO) is None


def test_sin_credenciales_configuradas_nadie_entra():
    vacio = Settings(_env_file=None)

    assert sesion.configurado(vacio) is False
    assert sesion.credenciales_validas("", "", vacio) is False


def test_credenciales():
    config = Settings(_env_file=None, admin_usuario="JoMachaca", admin_clave="clave*123")

    assert sesion.credenciales_validas("JoMachaca", "clave*123", config) is True
    assert sesion.credenciales_validas("JoMachaca", "clave*124", config) is False
    assert sesion.credenciales_validas("jomachaca", "clave*123", config) is False


def test_el_limitador_bloquea_tras_cinco_fallos_y_libera_con_el_tiempo():
    lim = sesion.Limitador(maximo=5, ventana=60)
    for _ in range(5):
        lim.fallo("1.2.3.4", ahora=100.0)

    assert lim.bloqueado("1.2.3.4", ahora=110.0) is True
    assert lim.bloqueado("5.6.7.8", ahora=110.0) is False
    assert lim.bloqueado("1.2.3.4", ahora=161.0) is False
