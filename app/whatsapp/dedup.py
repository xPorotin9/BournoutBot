"""Memoria corta de mensajes ya atendidos.

Meta reenvia el webhook cuando cree que no le respondimos a tiempo, asi que el
mismo mensaje puede llegar dos o tres veces. Sin esto la persona recibiria la
respuesta repetida.

Es memoria del proceso, no de la base de datos. Alcanza para el piloto, que
corre en un solo proceso; si algun dia hay varios trabajadores en paralelo,
esto tiene que pasar a una tabla o a un Redis.
"""

from collections import deque


class MemoriaDeMensajes:
    def __init__(self, capacidad: int = 500) -> None:
        self._orden: deque[str] = deque(maxlen=capacidad)
        self._vistos: set[str] = set()

    def ya_visto(self, message_id: str) -> bool:
        """True si este id ya paso por aqui. Si no, lo registra y devuelve False."""
        if not message_id:
            return False
        if message_id in self._vistos:
            return True

        if self._orden.maxlen is not None and len(self._orden) == self._orden.maxlen:
            self._vistos.discard(self._orden[0])
        self._orden.append(message_id)
        self._vistos.add(message_id)
        return False
