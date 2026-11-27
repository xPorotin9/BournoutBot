"""Sprint 4 - recordatorios de compromisos agendados (HU-13).

Un servicio externo (cron-job.org) llama a GET /recordatorios cada 10
minutos. En cada llamada se avisa por WhatsApp de lo que empieza dentro de la
proxima hora, una sola vez por compromiso.
"""

from datetime import date, datetime, time, timedelta

import pytest

from app.calendar import seguridad
from app.config import Settings
from app.storage import repo
from app.storage.models import Task
from app.tasks import recordatorios

SECRETO = "secreto-de-prueba"
HOY = date(2026, 11, 27)
AHORA = datetime(2026, 11, 27, 16, 10)  # hora local de Lima, sin zona


class WhatsAppFalso:
    def __init__(self, exito: bool = True):
        self.enviados: list[tuple[str, str]] = []
        self.exito = exito

    async def send_text(self, to: str, texto: str) -> bool:
        self.enviados.append((to, texto))
        return self.exito


@pytest.fixture()
def config():
    return Settings(_env_file=None, token_secret=SECRETO, minutos_anticipacion_recordatorio=60)


def _estudiante(session, wa_hash, numero="51911111111"):
    u = repo.get_or_create_user(session, wa_hash)
    repo.registrar_consentimiento(session, u.id)
    if numero:
        repo.guardar_numero_cifrado(session, u.id, seguridad.cifrar(numero, SECRETO))
    return u


def _agendada(session, user_id, titulo, fecha=HOY, hora=None, hora_fin=None):
    t = repo.save_propuesta(
        session, user_id, titulo=titulo, fecha=fecha, hora=hora, hora_fin=hora_fin
    )
    repo.confirmar_tarea(session, t.id, google_event_id=f"ev-{t.id}")
    return t


# --- cuando corresponde recordar ---------------------------------------------


@pytest.mark.parametrize(
    "hora, esperado",
    [
        (time(16, 40), True),  # en 30 minutos
        (time(17, 10), True),  # justo en 60 minutos
        (time(17, 11), False),  # todavia falta mas de una hora
        (time(16, 0), False),  # ya empezo
    ],
)
def test_se_recuerda_lo_que_empieza_dentro_de_la_proxima_hora(hora, esperado):
    tarea = Task(titulo="X", fecha=HOY, hora=hora)

    assert recordatorios.debe_recordarse(tarea, AHORA, timedelta(minutes=60)) is esperado


def test_lo_de_todo_el_dia_se_recuerda_esa_misma_manana():
    tarea = Task(titulo="Entrega", fecha=HOY, hora=None)

    assert (
        recordatorios.debe_recordarse(tarea, datetime(2026, 11, 27, 6, 50), timedelta(hours=1))
        is False
    )
    assert (
        recordatorios.debe_recordarse(tarea, datetime(2026, 11, 27, 7, 0), timedelta(hours=1))
        is True
    )
    assert (
        recordatorios.debe_recordarse(tarea, datetime(2026, 11, 27, 22, 0), timedelta(hours=1))
        is True
    )


def test_lo_de_todo_el_dia_de_manana_todavia_no():
    tarea = Task(titulo="Entrega", fecha=HOY + timedelta(days=1), hora=None)

    assert recordatorios.debe_recordarse(tarea, AHORA, timedelta(hours=1)) is False


def test_un_recordatorio_a_medianoche_mira_el_dia_siguiente():
    tarea = Task(titulo="Examen", fecha=HOY + timedelta(days=1), hora=time(0, 30))

    assert recordatorios.debe_recordarse(tarea, datetime(2026, 11, 27, 23, 50), timedelta(hours=1))


# --- envio ---------------------------------------------------------------------


async def test_avisa_al_numero_de_la_persona_y_marca_la_tarea(session, config):
    u = _estudiante(session, "h1", numero="51911111111")
    t = _agendada(session, u.id, "Parcial de cálculo", hora=time(16, 40), hora_fin=time(18, 40))
    wa = WhatsAppFalso()

    enviados = await recordatorios.enviar_pendientes(session, wa, config, AHORA)

    assert enviados == 1
    numero, texto = wa.enviados[0]
    assert numero == "51911111111"
    assert "Parcial de cálculo" in texto
    assert "16:40" in texto
    assert session.get(Task, t.id).recordatorio_enviado_at is not None


async def test_cada_compromiso_se_recuerda_una_sola_vez(session, config):
    u = _estudiante(session, "h2")
    _agendada(session, u.id, "Parcial", hora=time(16, 40))
    wa = WhatsAppFalso()

    await recordatorios.enviar_pendientes(session, wa, config, AHORA)
    await recordatorios.enviar_pendientes(session, wa, config, AHORA + timedelta(minutes=10))

    assert len(wa.enviados) == 1


async def test_no_se_recuerda_lo_cancelado_ni_lo_descartado_ni_lo_lejano(session, config):
    u = _estudiante(session, "h3")
    cancelada = _agendada(session, u.id, "Cancelada", hora=time(16, 40))
    repo.cancelar_tarea(session, cancelada.id)
    repo.save_propuesta(session, u.id, titulo="Sin confirmar", fecha=HOY, hora=time(16, 40))
    _agendada(session, u.id, "La otra semana", fecha=HOY + timedelta(days=7), hora=time(16, 40))
    wa = WhatsAppFalso()

    assert await recordatorios.enviar_pendientes(session, wa, config, AHORA) == 0
    assert wa.enviados == []


async def test_sin_numero_guardado_no_se_puede_avisar_y_no_se_marca(session, config):
    u = _estudiante(session, "h4", numero=None)
    t = _agendada(session, u.id, "Parcial", hora=time(16, 40))
    wa = WhatsAppFalso()

    assert await recordatorios.enviar_pendientes(session, wa, config, AHORA) == 0
    assert session.get(Task, t.id).recordatorio_enviado_at is None


async def test_si_whatsapp_rechaza_el_envio_no_se_marca(session, config):
    """Pasa si la persona no escribio en las ultimas 24 horas (regla de WhatsApp)."""
    u = _estudiante(session, "h5")
    t = _agendada(session, u.id, "Parcial", hora=time(16, 40))
    wa = WhatsAppFalso(exito=False)

    assert await recordatorios.enviar_pendientes(session, wa, config, AHORA) == 0
    assert session.get(Task, t.id).recordatorio_enviado_at is None


async def test_un_numero_cifrado_con_otra_clave_no_rompe_el_resto(session, config):
    roto = repo.get_or_create_user(session, "h6")
    repo.registrar_consentimiento(session, roto.id)
    repo.guardar_numero_cifrado(session, roto.id, "esto-no-es-un-cifrado-valido")
    _agendada(session, roto.id, "Del roto", hora=time(16, 40))
    bien = _estudiante(session, "h7", numero="51922222222")
    _agendada(session, bien.id, "Del bien", hora=time(16, 45))
    wa = WhatsAppFalso()

    assert await recordatorios.enviar_pendientes(session, wa, config, AHORA) == 1
    assert wa.enviados[0][0] == "51922222222"


def test_el_mensaje_dice_que_y_cuando():
    from app.tasks import mensajes

    texto = mensajes.recordatorio("Parcial de cálculo", HOY, time(16, 40), time(18, 40), AHORA)

    assert "Parcial de cálculo" in texto
    assert "16:40" in texto
    assert "30 min" in texto


def test_el_mensaje_de_todo_el_dia_no_inventa_una_hora():
    from app.tasks import mensajes

    texto = mensajes.recordatorio("Entrega del informe", HOY, None, None, AHORA)

    assert "Entrega del informe" in texto
    assert "hoy" in texto.lower()
