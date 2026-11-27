"""La mascota: un robot empatico dibujado en SVG, sin imagenes externas.

Los colores salen de variables CSS (ver estilos.py), asi se adapta solo al
modo oscuro. Las animaciones -parpadeo, latido del corazon, saludo- tambien
viven en estilos.py y se apagan si la persona pidio reducir el movimiento.

Poses:
    saluda      agita la mano
    agenda      sostiene un calendario
    recuerda    sostiene una campanita
    escucha     una mano sobre el corazon
    analiza     sostiene un grafico de barras
    celebra     calendario con check en una mano, pulgar arriba en la otra
    pensando    mano en el menton y un signo de pregunta
    guardian    sostiene un candado
"""

_BRAZO_IZQ_ABAJO = '<path d="M52 142 Q36 152 40 168" class="r-brazo"/>'

_OJOS_FELICES = (
    '<g class="r-ojos"><path d="M78 76 Q84 68 90 76" class="r-trazo"/>'
    '<path d="M110 76 Q116 68 122 76" class="r-trazo"/></g>'
)
_OJOS_ABIERTOS = (
    '<g class="r-ojos"><circle cx="84" cy="75" r="6" class="r-ojo"/>'
    '<circle cx="116" cy="75" r="6" class="r-ojo"/></g>'
)
_SONRISA = '<path d="M86 94 Q100 106 114 94" class="r-trazo"/>'
_SONRISA_SUAVE = '<path d="M88 97 Q100 103 112 97" class="r-trazo"/>'

_CALENDARIO = (
    '<g class="r-prop">'
    '<rect x="{x}" y="{y}" width="44" height="40" rx="7" class="r-hoja"/>'
    '<rect x="{x}" y="{y}" width="44" height="11" rx="5" class="r-hoja-cabeza"/>'
    '<rect x="{x}" y="{y2}" width="44" height="5" class="r-hoja-cabeza"/>'
    "{contenido}"
    "</g>"
)


def _calendario(x: int, y: int, *, check: bool) -> str:
    if check:
        contenido = (
            f'<path d="M{x + 12} {y + 26} L{x + 19} {y + 33} L{x + 33} {y + 18}" class="r-check"/>'
        )
    else:
        contenido = "".join(
            f'<rect x="{x + 7 + c * 11}" y="{y + 18 + f * 9}" width="7" height="5" rx="1.5" class="r-celda"/>'
            for f in range(2)
            for c in range(3)
        )
    return _CALENDARIO.format(x=x, y=y, y2=y + 6, contenido=contenido)


_POSES = {
    "saluda": {
        "ojos": _OJOS_FELICES,
        "boca": _SONRISA,
        "brazos": _BRAZO_IZQ_ABAJO
        + '<g class="r-saludo"><path d="M148 140 Q170 124 168 102" class="r-brazo"/>'
        '<circle cx="168" cy="98" r="10" class="r-mano"/></g>',
    },
    "agenda": {
        "ojos": _OJOS_ABIERTOS,
        "boca": _SONRISA,
        "brazos": _BRAZO_IZQ_ABAJO
        + '<path d="M148 140 Q164 136 166 126" class="r-brazo"/>'
        + _calendario(148, 92, check=False),
    },
    "recuerda": {
        "ojos": _OJOS_ABIERTOS,
        "boca": _SONRISA_SUAVE,
        "brazos": _BRAZO_IZQ_ABAJO + '<path d="M148 140 Q168 128 166 108" class="r-brazo"/>'
        '<g class="r-campana"><path d="M152 100 Q152 80 166 78 Q180 80 180 100 L184 106 L148 106 Z" class="r-bell"/>'
        '<circle cx="166" cy="110" r="4" class="r-bell"/></g>',
    },
    "escucha": {
        "ojos": _OJOS_FELICES,
        "boca": _SONRISA_SUAVE,
        "brazos": _BRAZO_IZQ_ABAJO,
        # Va delante del cuerpo: la mano descansa sobre el corazon.
        "frente": '<path d="M146 134 Q140 156 120 162" class="r-brazo"/>'
        '<circle cx="117" cy="162" r="9" class="r-mano-frente"/>',
    },
    "analiza": {
        "ojos": _OJOS_ABIERTOS,
        "boca": _SONRISA_SUAVE,
        "brazos": _BRAZO_IZQ_ABAJO + '<path d="M148 142 Q164 148 168 158" class="r-brazo"/>'
        '<g class="r-prop"><rect x="146" y="148" width="46" height="38" rx="6" class="r-hoja"/>'
        '<rect x="154" y="168" width="7" height="11" rx="2" class="r-barra r-b1"/>'
        '<rect x="165" y="160" width="7" height="19" rx="2" class="r-barra r-b2"/>'
        '<rect x="176" y="154" width="7" height="25" rx="2" class="r-barra r-b3"/></g>',
    },
    "celebra": {
        "ojos": _OJOS_FELICES,
        "boca": '<path d="M84 92 Q100 112 116 92 Z" class="r-boca"/>',
        "brazos": '<path d="M52 138 Q34 120 36 100" class="r-brazo"/>'
        + _calendario(12, 58, check=True)
        + '<g class="r-pulgar"><path d="M148 138 Q166 124 166 108" class="r-brazo"/>'
        # Puño con el pulgar arriba por un costado, y las lineas de los dedos.
        '<rect x="154" y="98" width="28" height="22" rx="8" class="r-mano"/>'
        '<rect x="152" y="78" width="11" height="28" rx="5.5" class="r-mano"/>'
        '<path d="M166 104 H179 M166 110 H179 M166 116 H178" class="r-dedos"/></g>',
    },
    "pensando": {
        "ojos": '<g class="r-ojos"><circle cx="90" cy="72" r="5.5" class="r-ojo"/>'
        '<circle cx="120" cy="72" r="5.5" class="r-ojo"/></g>',
        "boca": '<path d="M90 98 Q98 93 112 97" class="r-trazo"/>',
        "brazos": _BRAZO_IZQ_ABAJO + '<path d="M148 142 Q152 120 130 108" class="r-brazo"/>'
        '<circle cx="126" cy="106" r="9" class="r-mano"/>'
        '<text x="164" y="54" class="r-pregunta">?</text>',
    },
    "guardian": {
        "ojos": _OJOS_ABIERTOS,
        "boca": _SONRISA_SUAVE,
        "brazos": _BRAZO_IZQ_ABAJO + '<path d="M148 142 Q164 140 166 128" class="r-brazo"/>'
        '<g class="r-prop"><path d="M156 112 V102 Q156 90 168 90 Q180 90 180 102 V112" class="r-arco"/>'
        '<rect x="150" y="110" width="36" height="30" rx="7" class="r-hoja-cabeza"/>'
        '<circle cx="168" cy="123" r="4" class="r-ojo"/></g>',
    },
}

POSES = tuple(_POSES)


def robot(pose: str = "saluda", tamano: int = 160, etiqueta: str = "", clase: str = "") -> str:
    """SVG del robot. `etiqueta` es el texto que oye un lector de pantalla;
    vacia, el dibujo se marca como decorativo."""
    partes = _POSES.get(pose, _POSES["saluda"])
    accesible = f'role="img" aria-label="{etiqueta}"' if etiqueta else 'aria-hidden="true"'
    return (
        f'<svg class="robot pose-{pose} {clase}" width="{tamano}" height="{tamano}" '
        f'viewBox="0 0 200 200" {accesible}>'
        '<ellipse cx="100" cy="192" rx="54" ry="6" class="r-sombra"/>'
        '<line x1="100" y1="36" x2="100" y2="22" class="r-antena"/>'
        '<path d="M100 22 C94 12 82 16 86 26 L100 36 L114 26 C118 16 106 12 100 22 Z" '
        'class="r-corazon r-latido"/>'
        f"{partes['brazos']}"
        '<rect x="50" y="120" width="100" height="62" rx="24" class="r-cuerpo"/>'
        '<path d="M100 162 C94 152 82 156 86 164 L100 174 L114 164 C118 156 106 152 100 162 Z" '
        'class="r-corazon"/>'
        '<rect x="44" y="36" width="112" height="88" rx="32" class="r-cabeza"/>'
        '<rect x="58" y="50" width="84" height="62" rx="22" class="r-pantalla"/>'
        f"{partes['ojos']}{partes['boca']}{partes.get('frente', '')}"
        '<circle cx="70" cy="94" r="6" class="r-mejilla"/>'
        '<circle cx="130" cy="94" r="6" class="r-mejilla"/>'
        "</svg>"
    )


def logo(tamano: int = 36) -> str:
    return (
        f'<svg width="{tamano}" height="{tamano}" viewBox="0 0 40 40" aria-hidden="true">'
        '<rect x="4" y="8" width="32" height="26" rx="10" class="r-cabeza"/>'
        '<rect x="9" y="13" width="22" height="16" rx="6" class="r-pantalla"/>'
        '<circle cx="16" cy="21" r="2.4" class="r-ojo"/><circle cx="24" cy="21" r="2.4" class="r-ojo"/>'
        '<path d="M20 7 C18 3 13 5 15 8 L20 12 L25 8 C27 5 22 3 20 7 Z" class="r-corazon"/>'
        "</svg>"
    )
