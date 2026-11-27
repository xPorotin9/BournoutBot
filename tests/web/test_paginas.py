"""Paginas web: el robot, el inicio y el dashboard."""

import pytest

from app.web import paginas
from app.web.robot import POSES, robot


@pytest.mark.parametrize("pose", POSES)
def test_cada_pose_es_un_svg_completo(pose):
    svg = robot(pose, etiqueta="Robot")

    assert svg.startswith("<svg") and svg.endswith("</svg>")
    assert f"pose-{pose}" in svg
    assert 'aria-label="Robot"' in svg


def test_sin_etiqueta_el_robot_es_decorativo():
    assert 'aria-hidden="true"' in robot("saluda")


def test_el_robot_celebra_con_un_calendario_con_check_y_el_pulgar():
    svg = robot("celebra")

    assert "r-check" in svg
    assert "r-pulgar" in svg


def test_el_inicio_cambia_de_pose_y_de_frase():
    html = paginas.inicio("https://wa.me/1?text=Hola", "Bienestar ULS")

    for pose, _frase in paginas.ESCENA:
        assert f"pose-{pose}" in html
    assert "¿Quieres que anote algo en tu calendario?" in html
    assert "prefers-reduced-motion" in html


def test_el_inicio_no_enlaza_las_estadisticas():
    html = paginas.inicio(None, "Bienestar ULS")

    assert "/admin" not in html
    assert "/estadisticas" not in html
    assert "/privacidad" in html


def test_todas_las_paginas_tienen_modo_oscuro():
    assert "prefers-color-scheme: dark" in paginas.no_encontrado()


DATOS = {
    "usuarios": {"total": 17, "aceptaron": 11, "rechazaron": 3, "sin_terminar_onboarding": 3},
    "mensajes": {"de_estudiantes": 62, "por_emocion": {"positivo": 21, "estres": 5}},
    "agenda": {
        "propuestas": 331,
        "confirmadas": 264,
        "descartadas": 65,
        "canceladas": 0,
        "pendientes": 2,
        "recordatorios_enviados": 1,
        "vincularon_google": 11,
    },
    "crisis": {"total": 3, "estudiantes_distintos": 3, "por_tipo": {"llm": 2, "filtro_local": 1}},
    "por_semana": [
        {
            "semana": "2026-11-09",
            "mensajes": 18,
            "estudiantes_activos": 10,
            "propuestas_agenda": 93,
            "crisis": 0,
        }
    ],
}


def test_el_dashboard_muestra_los_conteos():
    html = paginas.admin(DATOS, "JoMachaca")

    assert "Estadísticas de uso" in html
    assert "264" in html and "331" in html
    assert "Estrés" in html and "Positivo" in html
    assert "9 nov" in html
    assert "/admin/estadisticas.csv" in html


def test_un_dashboard_vacio_no_rompe():
    vacio = {
        "usuarios": {"total": 0, "aceptaron": 0, "rechazaron": 0, "sin_terminar_onboarding": 0},
        "mensajes": {"de_estudiantes": 0, "por_emocion": {}},
        "agenda": {k: 0 for k in DATOS["agenda"]},
        "crisis": {"total": 0, "estudiantes_distintos": 0, "por_tipo": {}},
        "por_semana": [],
    }

    html = paginas.admin(vacio, "JoMachaca")

    assert "No hubo episodios de crisis" in html


def test_el_nombre_de_usuario_se_escapa():
    assert "<script>" not in paginas.admin(DATOS, "<script>alert(1)</script>")
