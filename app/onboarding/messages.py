"""Textos del onboarding (HU-17, HU-16, HU-03).

Cortos, en espanol peruano y sin tecnicismos: se leen en la pantalla de un
celular. El texto definitivo del consentimiento lo valida el asesor antes del
piloto; lo que hay aqui es la version de trabajo.
"""

# HU-17 / PU-01. Va en el primer mensaje, no en letra chica: el 44% de la
# encuesta (n=9) dijo que preferiria hablar con una persona real, asi que
# ocultar que es una IA seria empezar mal.
PRESENTACION = (
    "Hola 👋 Soy un chatbot con inteligencia artificial: no soy una persona, "
    "aunque te escriba como si lo fuera.\n\n"
    "Estoy para acompañarte cuando los estudios te pesen y para ayudarte "
    "a ordenar tus tareas y fechas.\n\n"
    "Ojo con algo importante: no reemplazo a un psicólogo ni a ningún profesional "
    "de salud mental. Si veo que la estás pasando mal, te paso los contactos de ayuda.\n\n"
    "Escríbeme cuando quieras y seguimos."
)

# HU-16 / PU-02. El 56% de la encuesta dio las dudas de privacidad como motivo
# de abandono, por eso esto va completo y antes de pedir nada.
PRIVACIDAD = (
    "Antes de empezar, te cuento cómo manejo tus datos:\n\n"
    "• Guardo lo que conversamos para acordarme de qué hablamos contigo.\n"
    "• Tu número se convierte en un código. Además se guarda cifrado, solo para "
    "poder mandarte recordatorios de lo que agendes.\n"
    "• Nadie de la universidad va a leer tus conversaciones.\n"
    "• Para la tesis solo se usan conteos (cuántos mensajes, cuántas tareas), "
    "nunca lo que escribiste.\n"
    "• Si en algún momento quieres que borre todo, dímelo y el investigador se encarga.\n\n"
    "¿Estamos? Respóndeme *acepto* para continuar, o *no acepto* si prefieres que no."
)

# HU-03 / PU-03.
BIENVENIDA = "Gracias 🙌 Listo, ya podemos conversar.\n\nCuéntame, ¿cómo va tu semana?"

# HU-03 / PU-04.
DESPEDIDA = (
    "Entiendo, y está perfecto 🙂 Sin tu permiso no guardo nada, así que aquí lo dejamos.\n\n"
    "Si cambias de opinión, escríbeme *acepto* y retomamos cuando quieras. Cuídate."
)

# HU-03 / PU-05.
BLOQUEADO = (
    "Por ahora no puedo conversar contigo porque no tengo tu permiso para guardar "
    "la conversación.\n\n"
    "Si quieres empezar, escríbeme *acepto*."
)

# Respuesta que no se entiende: se vuelve a preguntar, nunca se asume que acepto.
PEDIR_CONFIRMACION = (
    "Perdón, no me quedó claro 😅\n\n"
    "¿Aceptas que guarde lo que conversamos para poder ayudarte? "
    "Respóndeme *acepto* o *no acepto*."
)
