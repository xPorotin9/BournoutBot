"""Mensajes de repliegue: lo que se responde cuando no aplica ningun modulo.

El detector de "fuera de alcance" de este archivo es PROVISIONAL. Es una lista
de frases obvias, suficiente para el Sprint 2, donde todavia no existe el
modulo de tareas. En el Sprint 4, con HU-14 ya en el backlog, esto se
reemplaza por una clasificacion de intencion hecha con el LLM, que es la unica
forma de distinguir bien entre "quiero organizar mis tareas", "necesito
hablar" y "hazme la tarea".

La lista se mantiene corta a proposito: equivocarse hacia el lado de tratar el
mensaje como emocional es barato, y equivocarse hacia el otro lado significa
responderle con un texto enlatado a alguien que escribio para desahogarse.
"""

import re

from app.text import normalizar

SIN_TEXTO = "No me llegó nada que pueda leer 🤔 Escríbeme con palabras y seguimos."

NO_ES_TEXTO = "Por ahora solo puedo leer mensajes de texto 🙏 Si me lo escribes, te respondo."

FUERA_DE_ALCANCE = (
    "Eso se me escapa 😅 Yo estoy para dos cosas: acompañarte cuando los estudios "
    "te tengan cargado, y ayudarte a ordenar tus tareas y fechas.\n\n"
    "¿Te ayudo con alguna de las dos?"
)

_PEDIDOS_FUERA_DE_ALCANCE = [
    re.compile(p)
    for p in (
        r"\bresuelve\w*\s+(?:este|esta|el|la|ese|esa|mi|los|las)\b",
        r"\bhaz(?:me)?\s+(?:la|mi|el|los|mis)\s+(?:tarea|tareas|trabajo|ejercicio|ejercicios)\b",
        r"\bescrib(?:e|eme)\s+(?:un|una|el|la|mi)\s+"
        r"(?:ensayo|codigo|programa|resumen|monografia|informe)\b",
        r"\bdame la respuesta\b",
        r"\bcuanto es\b",
        r"\btraduce\w*\b",
        r"\bquien gano\b",
        r"\bque hora es\b",
        r"\bque dia es hoy\b",
    )
]


def parece_fuera_de_alcance(texto: str) -> bool:
    limpio = normalizar(texto)
    return any(patron.search(limpio) for patron in _PEDIDOS_FUERA_DE_ALCANCE)
