"""Politica de privacidad publica (HU-16, RNF-0003, Ley N.º 29733).

Meta exige una URL con la politica de privacidad para publicar la app de
WhatsApp. Dice lo mismo que el mensaje de privacidad del onboarding, con el
detalle que en un chat no cabe. El texto definitivo lo validan el asesor y el
comite de etica antes del piloto.
"""

from html import escape

_PLANTILLA = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Política de privacidad — Chatbot de apoyo emocional y organización de tareas</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 42rem; margin: 2rem auto;
         padding: 0 1rem; line-height: 1.6; color: #1f2328; background: #fff; }}
  h1 {{ font-size: 1.6rem; }}
  h2 {{ font-size: 1.15rem; margin-top: 2rem; }}
</style>
</head>
<body>
<h1>Política de privacidad</h1>
<p>Chatbot de WhatsApp de apoyo emocional y organización de tareas para estudiantes
de la Universidad La Salle de Arequipa. Es parte de un proyecto de tesis de
pregrado. Esta política explica qué datos se tratan y para qué, de acuerdo con la
Ley N.º 29733, Ley de Protección de Datos Personales del Perú.</p>

<h2>Qué es el chatbot</h2>
<p>Es un programa con inteligencia artificial, no una persona. No reemplaza a un
psicólogo ni a ningún profesional de salud mental.</p>

<h2>Antes de aceptar</h2>
<p>El chatbot pide tu consentimiento antes de guardar cualquier conversación. Si no
aceptas, no se guarda ningún mensaje.</p>

<h2>Qué datos se guardan</h2>
<ul>
  <li><strong>Tu número de WhatsApp, convertido en un código.</strong> Para
      identificarte se usa un código del que no se puede recuperar el número.
      Además, el número se guarda cifrado, solo para poder enviarte recordatorios
      de lo que agendes.</li>
  <li><strong>Los mensajes de la conversación</strong>, para que el chatbot recuerde
      de qué hablaron.</li>
  <li><strong>Las tareas que pidas agendar</strong>: título, fecha y hora, y si ya
      te enviamos su recordatorio.</li>
  <li><strong>El permiso de Google Calendar</strong>, si decides vincularlo. Se guarda
      cifrado y solo permite crear, cambiar y borrar los eventos que agendes con el
      chatbot.</li>
  <li><strong>Episodios de crisis</strong>: si el chatbot detecta una señal de riesgo,
      registra la fecha y el tipo de señal, nunca el texto de tu mensaje.</li>
</ul>

<h2>Para qué se usan</h2>
<ul>
  <li>Para responderte y ayudarte a organizar tus tareas.</li>
  <li>Para la tesis solo se usan conteos (cuántos mensajes, cuántas tareas), nunca
      lo que escribiste.</li>
  <li>Nadie de la universidad lee tus conversaciones.</li>
</ul>

<h2>Servicios externos</h2>
<p>Para funcionar, el chatbot usa WhatsApp Business (Meta) para recibir y enviar
mensajes, un servicio externo de inteligencia artificial para redactar las
respuestas, y Google Calendar si vinculas tu calendario. Cada uno trata los datos
según su propia política.</p>

<h2>Tus derechos</h2>
<p>Puedes pedir acceder a tus datos, corregirlos o borrarlos, y retirar tu
consentimiento en cualquier momento. {contacto}</p>
</body>
</html>
"""


def pagina(contacto_investigador: str) -> str:
    if contacto_investigador:
        contacto = f"Escribe a {escape(contacto_investigador)}."
    else:
        contacto = "Pídelo escribiéndole al chatbot y el investigador se encarga."
    return _PLANTILLA.format(contacto=contacto)
