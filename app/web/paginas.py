"""Paginas HTML del bot: inicio publico, panel de administrador y avisos.

Todo se arma aqui, en el servidor, sin plantillas ni archivos externos aparte
de las fuentes de Google. Cualquier dato que venga de afuera pasa por
`escape()` antes de llegar al HTML.
"""

from datetime import date
from html import escape

from app.web.estilos import CSS, FAVICON, FUENTES
from app.web.robot import logo, robot

_MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic")

EMOCIONES = {
    "estres": "Estrés",
    "tristeza": "Tristeza",
    "ansiedad": "Ansiedad",
    "frustracion": "Frustración",
    "cansancio": "Cansancio",
    "positivo": "Positivo",
    "neutro": "Neutro",
}

_ICONO_WHATSAPP = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M21 11.5a8.4 8.4 0 0 1-12.3 7.5L3 21l2-5.5A8.4 8.4 0 1 1 21 11.5z"/></svg>'
)
_ICONO_DESCARGA = (
    '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5"/><path d="M12 15V3"/></svg>'
)


def documento(titulo: str, cuerpo: str, *, descripcion: str = "") -> str:
    meta = f'<meta name="description" content="{escape(descripcion)}">' if descripcion else ""
    return (
        '<!doctype html><html lang="es"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<meta name="robots" content="noindex"><title>{escape(titulo)}</title>{meta}{FAVICON}{FUENTES}'
        f"<style>{CSS}</style></head><body>{cuerpo}</body></html>"
    )


def cabecera(enlaces: list[tuple[str, str]], *, extra: str = "") -> str:
    nav = "".join(f'<a href="{escape(href)}">{escape(texto)}</a>' for texto, href in enlaces)
    return (
        '<header class="contenedor cabecera">'
        f'<a class="marca" href="/">{logo()}<span>BournoutBot</span></a>'
        f'<nav class="nav" aria-label="Principal">{nav}{extra}</nav></header>'
    )


PIE = '<footer class="pie">Proyecto de tesis · Ingeniería de Software · Universidad La Salle de Arequipa</footer>'


def _boton_whatsapp(enlace: str | None, texto: str = "Escríbele por WhatsApp") -> str:
    if not enlace:
        return ""
    return f'<a class="boton boton-principal" href="{escape(enlace)}">{_ICONO_WHATSAPP}{escape(texto)}</a>'


# --- Inicio ------------------------------------------------------------------------

# Cada momento de la escena: una pose del robot y lo que dice.
ESCENA = (
    ("saluda", "¡Hola! ¿Cómo va tu semana?"),
    ("agenda", "¿Quieres que anote algo en tu calendario?"),
    ("recuerda", "Te aviso una hora antes de tus exámenes."),
    ("escucha", "Si el día pesa, aquí estoy para escucharte."),
)

_SCRIPT_ESCENA = """
<script>
(function () {
  var escena = document.querySelector('[data-escena]');
  // Cambiar de pose y de frase es contenido, no movimiento: corre siempre.
  // Con movimiento reducido solo se apaga el fundido (ver estilos.py).
  if (!escena) return;
  var poses = escena.querySelectorAll('.poses .robot');
  var globo = escena.querySelector('.globo');
  var frases = JSON.parse(escena.getAttribute('data-frases'));
  var i = 0;
  setInterval(function () {
    poses[i].classList.remove('activa');
    i = (i + 1) % poses.length;
    poses[i].classList.add('activa');
    globo.classList.add('cambia');
    setTimeout(function () {
      globo.innerHTML = '';
      var s = document.createElement('span');
      s.textContent = frases[i];
      globo.appendChild(s);
      globo.classList.remove('cambia');
    }, 180);
  }, 4500);
})();
</script>
"""


def inicio(enlace_whatsapp: str | None, contacto_psicologia: str) -> str:
    import json

    poses = "".join(
        robot(pose, 380, clase="activa" if n == 0 else "") for n, (pose, _) in enumerate(ESCENA)
    )
    frases = escape(json.dumps([frase for _, frase in ESCENA], ensure_ascii=False))
    cuerpo = f"""
{cabecera([("Privacidad", "/privacidad")])}
<main>
  <section class="contenedor" style="display:flex;flex-wrap:wrap;align-items:center;gap:48px;padding-top:32px;padding-bottom:64px">
    <div style="flex:1 1 460px;min-width:0;display:flex;flex-direction:column;gap:20px">
      <span class="etiqueta" style="align-self:flex-start">Universidad La Salle · Arequipa</span>
      <h1 style="font-size:clamp(36px,5vw,56px)">Un compañero por WhatsApp para cuando los estudios pesan.</h1>
      <p class="suave" style="font-size:19px;max-width:560px">Te escucha cuando estás con estrés, te ayuda a ordenar tus exámenes y entregas en Google Calendar, y te avisa antes de cada compromiso.</p>
      <div style="display:flex;flex-wrap:wrap;gap:12px">{_boton_whatsapp(enlace_whatsapp)}<a class="boton boton-secundario" href="#que-hace">Qué puede hacer</a></div>
      <p class="nota">No soy una persona ni reemplazo a un psicólogo. Si la estás pasando mal, te paso los contactos de ayuda.</p>
    </div>
    <div style="flex:1 1 340px" class="escena" data-escena data-frases="{frases}">
      <p class="globo" aria-live="polite"><span>{escape(ESCENA[0][1])}</span></p>
      <div class="poses" role="img" aria-label="Robot amigable con un corazón en el pecho">{poses}</div>
      <div class="sombra-piso" aria-hidden="true"></div>
    </div>
  </section>

  <section id="que-hace" style="background:var(--tarjeta);padding:64px 0">
    <div class="contenedor" style="display:flex;flex-direction:column;gap:28px">
      <h2 style="font-size:34px">Qué puede hacer por ti</h2>
      <div class="rejilla">
        <article class="tarjeta" style="background:var(--tarjeta-2);display:flex;flex-direction:column;gap:10px">
          <span class="icono" style="background:var(--rosa-suave);color:var(--rosa-tinta)"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21.2l8.8-8.8a5.5 5.5 0 0 0 0-7.8z"/></svg></span>
          <h3 style="font-size:21px">Te escucha</h3>
          <p class="suave">Reconoce si estás con estrés, ansiedad o cansancio y te responde con calma, recordando lo que conversaron.</p>
        </article>
        <article class="tarjeta" style="background:var(--tarjeta-2);display:flex;flex-direction:column;gap:10px">
          <span class="icono" style="background:var(--marca-suave);color:var(--marca-tinta)"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="3"/><path d="M16 2v4M8 2v4M3 10h18"/></svg></span>
          <h3 style="font-size:21px">Ordena tu agenda</h3>
          <p class="suave">«Mañana tengo parcial a las 8». Lo anota en tu Google Calendar, y lo mueve o cancela cuando se lo pidas.</p>
        </article>
        <article class="tarjeta" style="background:var(--tarjeta-2);display:flex;flex-direction:column;gap:10px">
          <span class="icono" style="background:var(--ambar-suave);color:var(--ambar-tinta)"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/></svg></span>
          <h3 style="font-size:21px">Te recuerda</h3>
          <p class="suave">Te escribe una hora antes de cada compromiso para que no se te pase nada.</p>
        </article>
      </div>
    </div>
  </section>

  <section class="contenedor" style="display:flex;flex-wrap:wrap;gap:28px;align-items:center;padding-top:64px">
    <div style="flex:1 1 420px;min-width:0;display:flex;flex-direction:column;gap:12px">
      <h2 style="font-size:30px">Tu privacidad va primero</h2>
      <ul class="suave" style="margin:0;padding-left:20px;display:flex;flex-direction:column;gap:6px">
        <li>Sin tu permiso no se guarda nada.</li>
        <li>Tu número se convierte en un código; nadie de la universidad lee tus conversaciones.</li>
        <li>Para la tesis solo se usan conteos, nunca lo que escribes.</li>
      </ul>
      <a href="/privacidad" style="font-weight:600;align-self:flex-start">Leer la política de privacidad completa</a>
    </div>
    <div class="tarjeta" style="flex:1 1 320px;border:1.5px solid var(--borde);display:flex;flex-direction:column;gap:8px">
      <strong class="titulo" style="font-size:18px">¿La estás pasando muy mal?</strong>
      <p class="suave">Línea 113, opción 5 (salud mental, gratis, 24 h) · SAMU 106 en una emergencia · {escape(contacto_psicologia)}.</p>
    </div>
  </section>
</main>
{PIE}
{_SCRIPT_ESCENA}"""
    return documento(
        "BournoutBot · Apoyo emocional y agenda por WhatsApp",
        cuerpo,
        descripcion="Chatbot de WhatsApp para estudiantes: apoyo emocional y organización en Google Calendar.",
    )


# --- Avisos (vinculado, errores) --------------------------------------------------


def aviso(
    titulo: str,
    detalle: str,
    *,
    pose: str = "pensando",
    botones: str = "",
    nota: str = "",
    etiqueta_robot: str = "",
) -> str:
    """Tarjeta centrada con el robot. `detalle` puede llevar HTML propio, nunca datos de afuera."""
    clase = "salta" if pose == "celebra" else "flota"
    fila_botones = ""
    if botones:
        fila_botones = (
            '<div style="display:flex;flex-wrap:wrap;justify-content:center;gap:10px;margin-top:6px">'
            f"{botones}</div>"
        )
    pie = f'<p class="nota">{nota}</p>' if nota else ""
    cuerpo = (
        '<main class="centrado"><div class="aviso">'
        f"{robot(pose, 190, etiqueta=etiqueta_robot, clase=clase)}"
        f'<h1>{escape(titulo)}</h1><p class="suave">{detalle}</p>'
        f"{fila_botones}{pie}"
        "</div></main>"
    )
    return documento(f"BournoutBot · {titulo}", cuerpo)


def vinculado(enlace_whatsapp: str | None) -> str:
    return aviso(
        "¡Listo! Tu calendario quedó vinculado",
        "Ya puedes cerrar esta página y volver a WhatsApp. "
        "Respóndele <strong>sí</strong> al asistente para que agende tu tarea.",
        pose="celebra",
        etiqueta_robot="Robot feliz con un calendario con check en una mano y el pulgar arriba en la otra",
        botones=_boton_whatsapp(enlace_whatsapp, "Volver a WhatsApp"),
        nota="Solo puedo crear, mover o borrar los eventos que agendes conmigo.",
    )


def no_encontrado() -> str:
    return aviso(
        "Uy, aquí no hay nada",
        "Esta dirección no existe o es solo para que WhatsApp y Google hablen con el bot.",
        pose="pensando",
        etiqueta_robot="Robot pensativo con la mano en el mentón",
        botones='<a class="boton boton-principal" href="/">Ir al inicio</a>',
    )


# --- Administrador -----------------------------------------------------------------


def login(error: str = "", usuario: str = "") -> str:
    mensaje = f'<p class="error" role="alert">{escape(error)}</p>' if error else ""
    formulario = f"""
<form method="post" action="/admin/login" style="width:100%;display:flex;flex-direction:column;gap:14px;margin-top:4px">
  {mensaje}
  <div class="campo"><label for="usuario">Usuario</label>
    <input id="usuario" name="usuario" autocomplete="username" required value="{escape(usuario)}"></div>
  <div class="campo"><label for="clave">Contraseña</label>
    <input id="clave" name="clave" type="password" autocomplete="current-password" required></div>
  <button class="boton boton-principal" type="submit">Entrar</button>
</form>"""
    cuerpo = (
        '<main class="centrado"><div class="aviso">'
        f"{robot('guardian', 150, etiqueta='Robot que cuida un candado')}"
        "<h1>Panel del investigador</h1>"
        '<p class="suave">Las estadísticas de uso solo las ve el administrador.</p>'
        f"{formulario}"
        '<a href="/" class="nota">Volver al inicio</a></div></main>'
    )
    return documento("BournoutBot · Panel del investigador", cuerpo)


def _fecha_corta(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {_MESES[d.month - 1]}"


def _pct(parte: int, total: int) -> float:
    return round(100 * parte / total, 1) if total else 0.0


def _kpi(titulo: str, valor: str, detalle: str) -> str:
    return (
        f'<div class="tarjeta kpi"><span class="nota" style="font-weight:500">{escape(titulo)}</span>'
        f'<span class="valor">{escape(valor)}</span><span class="suave" style="font-size:14px">{escape(detalle)}</span></div>'
    )


def _segmentos(partes: list[tuple[str, int, str]], total: int, etiqueta: str) -> str:
    barras = "".join(
        f'<div class="{clase}" style="width:{_pct(n, total)}%" title="{escape(nombre)}: {n}"></div>'
        for nombre, n, clase in partes
        if n > 0
    )
    leyenda = "".join(
        f'<li><span class="punto {clase}"></span>{escape(nombre)} <strong>{n}</strong></li>'
        for nombre, n, clase in partes
    )
    return (
        f'<div class="segmentos" role="img" aria-label="{escape(etiqueta)}">{barras}</div>'
        f'<ul class="leyenda">{leyenda}</ul>'
    )


def _columnas(titulo: str, semanas: list[dict], clave: str) -> str:
    maximo = max((s[clave] for s in semanas), default=0) or 1
    cols = "".join(
        f'<div class="columna" title="Semana del {_fecha_corta(s["semana"])}: {s[clave]}">'
        f'<span>{s[clave]}</span><div class="barra-v" style="height:{max(3, round(160 * s[clave] / maximo))}px"></div></div>'
        for s in semanas
    )
    ejes = "".join(f"<span>{_fecha_corta(s['semana'])}</span>" for s in semanas)
    return (
        f'<figure class="tarjeta grafico"><figcaption><strong>{escape(titulo)}</strong></figcaption>'
        f'<div class="columnas">{cols}</div><div class="ejes">{ejes}</div></figure>'
    )


def admin(datos: dict, usuario: str) -> str:
    u, m, a, c = datos["usuarios"], datos["mensajes"], datos["agenda"], datos["crisis"]
    semanas = datos["por_semana"]
    recientes = semanas[-8:]

    emociones = sorted(m["por_emocion"].items(), key=lambda par: (-par[1], par[0]))
    maximo = max((n for _, n in emociones), default=0) or 1
    filas_emocion = (
        "".join(
            f'<div class="fila-barra" title="{escape(EMOCIONES.get(e, e))}: {n}">'
            f"<span>{escape(EMOCIONES.get(e, e))}</span>"
            f'<div class="barra-h" style="width:{_pct(n, maximo)}%"></div><span class="num">{n}</span></div>'
            for e, n in emociones
        )
        or '<p class="vacio">Todavía no hay mensajes.</p>'
    )

    tabla = (
        "".join(
            f'<tr><td>lun {_fecha_corta(s["semana"])}</td><td class="n">{s["mensajes"]}</td>'
            f'<td class="n">{s["estudiantes_activos"]}</td><td class="n">{s["propuestas_agenda"]}</td>'
            f'<td class="n">{s["crisis"]}</td></tr>'
            for s in semanas
        )
        or '<tr><td colspan="5" class="vacio">Sin datos todavía.</td></tr>'
    )

    semanales = (
        _columnas("Mensajes", recientes, "mensajes")
        + _columnas("Estudiantes activos", recientes, "estudiantes_activos")
        + _columnas("Propuestas de agenda", recientes, "propuestas_agenda")
        if recientes
        else '<p class="tarjeta vacio">Cuando haya conversaciones, aquí aparece cada semana.</p>'
    )

    por_tipo = ", ".join(
        f"<strong>{n}</strong> por {'el filtro local de frases' if t == 'filtro_local' else 'el modelo de lenguaje' if t == 'llm' else escape(t)}"
        for t, n in c["por_tipo"].items()
    )
    nota_crisis = (
        f"Crisis por tipo de detección: {por_tipo}. En todas el bot derivó a la Línea 113 y a "
        "Bienestar Universitario; el texto del mensaje no se guarda."
        if c["total"]
        else "No hubo episodios de crisis."
    )

    salir = (
        '<form method="post" action="/admin/salir" style="margin:0">'
        '<button class="boton boton-secundario" type="submit" style="min-height:44px">Cerrar sesión</button></form>'
    )
    cuerpo = f"""
{cabecera([("Inicio", "/")], extra=salir)}
<main class="contenedor" style="display:flex;flex-direction:column;gap:24px">
  <section class="tarjeta" style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:20px">
    <div style="display:flex;align-items:center;gap:18px;flex:1 1 520px;min-width:0">
      {robot("analiza", 110)}
      <div style="display:flex;flex-direction:column;gap:6px;min-width:0">
        <h1 style="font-size:32px">Estadísticas de uso</h1>
        <p class="suave">Hola, {escape(usuario)}. Solo conteos: aquí nunca aparece lo que escribió nadie, ni sus números. Semanas de lunes a domingo, hora de Lima.</p>
      </div>
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:10px">
      <a class="boton boton-principal" href="/admin/estadisticas.csv">{_ICONO_DESCARGA}Descargar CSV</a>
      <a class="boton boton-secundario" href="/admin/estadisticas.json">JSON</a>
    </div>
  </section>

  <section class="rejilla rejilla-kpi" aria-label="Resumen">
    {_kpi("Estudiantes que aceptaron", str(u["aceptaron"]), f"de {u['total']} que escribieron")}
    {_kpi("Mensajes de estudiantes", str(m["de_estudiantes"]), "conversación emocional")}
    {_kpi("Compromisos en Google Calendar", str(a["confirmadas"]), f"{round(_pct(a['confirmadas'], a['propuestas']))} % de {a['propuestas']} propuestas")}
    {_kpi("Crisis derivadas", str(c["total"]), f"{c['estudiantes_distintos']} estudiantes distintos")}
  </section>

  <section style="display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr))">
    <figure class="tarjeta grafico">
      <figcaption><strong>¿Cómo se sienten?</strong><span class="nota">Mensajes de estudiantes por emoción detectada</span></figcaption>
      <div style="display:flex;flex-direction:column;gap:12px">{filas_emocion}</div>
    </figure>
    <div style="display:flex;flex-direction:column;gap:16px">
      <figure class="tarjeta grafico">
        <figcaption><strong>Agenda</strong><span class="nota">Qué pasó con las {a["propuestas"]} propuestas del bot</span></figcaption>
        {_segmentos([("Confirmadas", a["confirmadas"], "c1"), ("Descartadas", a["descartadas"], "c2"), ("Sin respuesta", a["pendientes"], "c3"), ("Canceladas", a["canceladas"], "c4")], a["propuestas"], f"Confirmadas {a['confirmadas']}, descartadas {a['descartadas']}, sin respuesta {a['pendientes']}, canceladas {a['canceladas']}")}
        <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;border-top:1px solid var(--borde);padding-top:14px">
          <div><span class="nota">Vincularon Google</span><br><strong class="titulo" style="font-size:24px">{a["vincularon_google"]}</strong></div>
          <div><span class="nota">Recordatorios enviados</span><br><strong class="titulo" style="font-size:24px">{a["recordatorios_enviados"]}</strong></div>
        </div>
      </figure>
      <figure class="tarjeta grafico">
        <figcaption><strong>Consentimiento</strong><span class="nota">De las {u["total"]} personas que escribieron</span></figcaption>
        {_segmentos([("Aceptaron", u["aceptaron"], "c1"), ("Rechazaron", u["rechazaron"], "c2"), ("Sin terminar", u["sin_terminar_onboarding"], "c3")], u["total"], f"Aceptaron {u['aceptaron']}, rechazaron {u['rechazaron']}, sin terminar {u['sin_terminar_onboarding']}")}
      </figure>
    </div>
  </section>

  <section style="display:flex;flex-direction:column;gap:14px">
    <h2 style="font-size:26px">Semana a semana</h2>
    <div style="display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr))">{semanales}</div>
  </section>

  <section class="tarjeta" style="display:flex;flex-direction:column;gap:12px">
    <div style="display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:8px">
      <h2 style="font-size:22px">Tabla por semana</h2><span class="nota">La misma información que el CSV</span>
    </div>
    <div class="tabla-caja"><table>
      <thead><tr><th>Semana desde</th><th class="n">Mensajes</th><th class="n">Estudiantes activos</th><th class="n">Propuestas de agenda</th><th class="n">Crisis</th></tr></thead>
      <tbody>{tabla}</tbody></table></div>
  </section>

  <section class="tarjeta" style="background:var(--rosa-suave);color:var(--rosa-tinta);display:flex;gap:14px;align-items:center">
    <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="flex-shrink:0"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21.2l8.8-8.8a5.5 5.5 0 0 0 0-7.8z"/></svg>
    <p>{nota_crisis}</p>
  </section>
</main>
{PIE}"""
    return documento("BournoutBot · Estadísticas de uso", cuerpo)
