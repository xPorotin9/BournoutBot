"""Estilos compartidos de las paginas web del bot.

Colores como variables: el modo claro y el oscuro son dos juegos de valores
elegidos a mano (no una inversion automatica), cada uno con contraste
suficiente sobre su fondo. Los graficos usan azul, naranja y verde, que se
distinguen tambien con daltonismo, y siempre llevan el numero escrito al lado.

Las animaciones se apagan con `prefers-reduced-motion`.
"""

CSS = """
:root {
  color-scheme: light;
  --fondo: #F3F7F6; --tarjeta: #FFFFFF; --tarjeta-2: #F3F7F6; --borde: #DCE7E5; --borde-fuerte: #C9DCD8;
  --texto: #1D2B2A; --texto-2: #46605C; --texto-3: #5E7672;
  --marca: #1F8A7E; --marca-texto: #FFFFFF; --marca-suave: #DDF2EE; --marca-tinta: #0F5A52;
  --rosa-suave: #FCE3EA; --rosa-tinta: #8E2445; --ambar-suave: #FFF1D6; --ambar-tinta: #7A4F00;
  --serie-1: #2A78D6; --serie-2: #EB6834; --serie-3: #1BAF7A; --serie-4: #EDA100;
  --error-suave: #FDE7E7; --error-tinta: #9B1C1C;
  --sombra: 0 10px 40px rgba(18, 59, 55, 0.08);
  --r-cabeza: #1F8A7E; --r-cuerpo: #2BA597; --r-pantalla: #123B37; --r-ojo: #9FF0E4;
  --r-corazon: #E0567A; --r-mejilla: #F59AB3; --r-sombra: rgba(18, 59, 55, 0.12);
  --r-hoja: #FFFFFF; --r-hoja-borde: #C9DCD8; --r-hoja-cabeza: #E0567A; --r-check: #1BAF7A; --r-bell: #EDA100;
}
@media (prefers-color-scheme: dark) {
  :root {
    color-scheme: dark;
    --fondo: #0F1C1B; --tarjeta: #172826; --tarjeta-2: #1E3331; --borde: #2A4441; --borde-fuerte: #3A5753;
    --texto: #EAF3F1; --texto-2: #B9CFCB; --texto-3: #9DB7B2;
    --marca: #3CC2B1; --marca-texto: #0B1F1D; --marca-suave: #1D3D39; --marca-tinta: #8FE6DA;
    --rosa-suave: #3A2129; --rosa-tinta: #F7B6C8; --ambar-suave: #3A2E14; --ambar-tinta: #F2C97A;
    --serie-1: #3987E5; --serie-2: #D95926; --serie-3: #199E70; --serie-4: #C98500;
    --error-suave: #3B1E1E; --error-tinta: #F5B1B1;
    --sombra: 0 10px 40px rgba(0, 0, 0, 0.35);
    --r-cabeza: #2BA597; --r-cuerpo: #35B8A9; --r-pantalla: #0B1F1D; --r-ojo: #9FF0E4;
    --r-corazon: #F0708F; --r-mejilla: #F59AB3; --r-sombra: rgba(0, 0, 0, 0.35);
    --r-hoja: #EAF3F1; --r-hoja-borde: #9DB7B2; --r-hoja-cabeza: #F0708F; --r-check: #199E70; --r-bell: #F2B533;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--fondo); color: var(--texto);
  font-family: Inter, system-ui, -apple-system, "Segoe UI", sans-serif; font-size: 16px; line-height: 1.6; }
a { color: var(--marca-tinta); }
a:hover { color: var(--marca); }
h1, h2, h3, .titulo { font-family: Nunito, Inter, system-ui, sans-serif; font-weight: 800; line-height: 1.15; margin: 0; }
p { margin: 0; }
:focus-visible { outline: 3px solid var(--marca); outline-offset: 3px; border-radius: 8px; }

.contenedor { max-width: 1180px; margin: 0 auto; padding: 0 24px; }
.cabecera { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; padding-top: 22px; padding-bottom: 22px; }
.marca { display: flex; align-items: center; gap: 10px; text-decoration: none; color: var(--texto); font-family: Nunito, sans-serif; font-weight: 800; font-size: 22px; }
.nav { display: flex; flex-wrap: wrap; gap: 6px; }
.nav a { padding: 10px 16px; border-radius: 999px; text-decoration: none; font-weight: 600; color: var(--texto); }
.nav a:hover { background: var(--marca-suave); color: var(--marca-tinta); }
.pie { border-top: 1px solid var(--borde); padding: 26px 24px; text-align: center; font-size: 14px; color: var(--texto-3); margin-top: 48px; }

.boton { display: inline-flex; align-items: center; justify-content: center; gap: 10px; min-height: 48px; padding: 12px 22px;
  border-radius: 999px; font: inherit; font-weight: 700; text-decoration: none; cursor: pointer; border: 1.5px solid transparent;
  transition: transform .15s ease, background .15s ease; }
.boton:hover { transform: translateY(-1px); }
.boton-principal { background: var(--marca); color: var(--marca-texto); }
.boton-principal:hover { color: var(--marca-texto); filter: brightness(1.06); }
.boton-secundario { background: var(--tarjeta); color: var(--texto); border-color: var(--borde-fuerte); font-weight: 600; }
.boton-secundario:hover { color: var(--texto); }
.etiqueta { display: inline-block; background: var(--marca-suave); color: var(--marca-tinta); font-weight: 600; font-size: 14px; padding: 6px 14px; border-radius: 999px; }

.tarjeta { background: var(--tarjeta); border-radius: 24px; padding: 26px; }
.rejilla { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); }
.rejilla-kpi { grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); }
.icono { width: 48px; height: 48px; border-radius: 16px; display: flex; align-items: center; justify-content: center; }
.icono svg { width: 24px; height: 24px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.suave { color: var(--texto-2); }
.nota { font-size: 14px; color: var(--texto-3); }

/* ---------- robot ---------- */
.robot { overflow: visible; display: block; max-width: 100%; height: auto; }
.r-cabeza { fill: var(--r-cabeza); } .r-cuerpo { fill: var(--r-cuerpo); } .r-pantalla { fill: var(--r-pantalla); }
.r-ojo { fill: var(--r-ojo); } .r-corazon { fill: var(--r-corazon); } .r-mejilla { fill: var(--r-mejilla); opacity: .8; }
.r-sombra { fill: var(--r-sombra); } .r-antena { stroke: var(--r-cabeza); stroke-width: 4; stroke-linecap: round; }
.r-trazo { fill: none; stroke: var(--r-ojo); stroke-width: 5; stroke-linecap: round; } .r-boca { fill: var(--r-ojo); }
.r-brazo { fill: none; stroke: var(--r-cabeza); stroke-width: 10; stroke-linecap: round; } .r-mano { fill: var(--r-cuerpo); }
.r-mano-frente { fill: var(--r-cabeza); } .r-dedos { fill: none; stroke: var(--r-cabeza); stroke-width: 2; stroke-linecap: round; }
.r-hoja { fill: var(--r-hoja); stroke: var(--r-hoja-borde); stroke-width: 2; } .r-hoja-cabeza { fill: var(--r-hoja-cabeza); }
.r-celda { fill: var(--r-hoja-borde); } .r-barra { fill: var(--serie-1); } .r-bell { fill: var(--r-bell); }
.r-arco { fill: none; stroke: var(--r-hoja-borde); stroke-width: 6; stroke-linecap: round; }
.r-check { fill: none; stroke: var(--r-check); stroke-width: 5; stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: 40; stroke-dashoffset: 40; animation: dibujar .6s .5s ease-out forwards; }
.r-pregunta { font-family: Nunito, sans-serif; font-weight: 800; font-size: 30px; fill: var(--r-cabeza); animation: flotar 2.4s ease-in-out infinite; }

.r-latido { transform-box: fill-box; transform-origin: center; animation: latido 1.6s ease-in-out infinite; }
.r-ojos { transform-box: fill-box; transform-origin: center; animation: parpadeo 5s infinite; }
.r-saludo { transform-box: view-box; transform-origin: 148px 140px; animation: saludar 1.8s ease-in-out infinite; }
.r-campana { transform-box: fill-box; transform-origin: 50% 0; animation: campanear 1.4s ease-in-out infinite; }
.r-pulgar { transform-box: view-box; transform-origin: 148px 138px; animation: pulgar .7s .9s ease-out both; }
.r-barra { transform-box: fill-box; transform-origin: bottom; animation: crecer .8s ease-out both; }
.r-b2 { animation-delay: .15s; } .r-b3 { animation-delay: .3s; }
.flota { animation: flotar 4s ease-in-out infinite; }
.salta { animation: saltito .9s ease-in-out 2; }

@keyframes latido { 0%, 100% { transform: scale(1); } 50% { transform: scale(1.14); } }
@keyframes parpadeo { 0%, 92%, 100% { transform: scaleY(1); } 95% { transform: scaleY(.1); } }
@keyframes saludar { 0%, 100% { transform: rotate(0); } 50% { transform: rotate(-12deg); } }
@keyframes campanear { 0%, 100% { transform: rotate(0); } 25% { transform: rotate(12deg); } 75% { transform: rotate(-12deg); } }
@keyframes pulgar { from { transform: rotate(25deg); opacity: 0; } to { transform: rotate(0); opacity: 1; } }
@keyframes crecer { from { transform: scaleY(0); } to { transform: scaleY(1); } }
@keyframes flotar { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-7px); } }
@keyframes saltito { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-10px); } }
@keyframes dibujar { to { stroke-dashoffset: 0; } }
@keyframes aparecer { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }

/* ---------- robot que cambia de pose (inicio) ---------- */
.escena { position: relative; width: 380px; max-width: 100%; margin: 0 auto; }
/* Levita: sube y baja despacio con un leve balanceo; la sombra del piso se
   achica cuando sube y crece cuando baja, asi se nota que flota. */
.escena .poses { position: relative; aspect-ratio: 1; animation: levitar 3.8s ease-in-out infinite; will-change: transform; }
.escena .r-sombra { display: none; }
.escena .sombra-piso { width: 52%; height: 14px; margin: -18px auto 0; border-radius: 50%; background: var(--r-sombra);
  animation: sombra-piso 3.8s ease-in-out infinite; }
/* Cambio de pose: la que sale se desvanece hacia abajo; la que entra aparece
   con un rebote elastico. */
.escena .poses .robot { position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0;
  transform: translateY(14px) scale(.92); transform-origin: 50% 90%;
  transition: opacity .55s ease, transform .8s cubic-bezier(.34, 1.56, .64, 1); }
.escena .poses .robot.activa { opacity: 1; transform: none; }
.globo { position: relative; background: var(--tarjeta); color: var(--texto); border-radius: 20px 20px 20px 6px; padding: 14px 18px;
  box-shadow: var(--sombra); font-weight: 600; min-height: 56px; max-width: 320px; margin: 0 auto 8px;
  transition: transform .5s cubic-bezier(.34, 1.56, .64, 1); }
.globo.cambia { transform: scale(.96); }
.globo span { display: block; animation: aparecer .55s cubic-bezier(.22, 1, .36, 1); }
@keyframes levitar {
  0%, 100% { transform: translateY(0) rotate(0deg); }
  25% { transform: translateY(-6px) rotate(-1.2deg); }
  50% { transform: translateY(-12px) rotate(0deg); }
  75% { transform: translateY(-6px) rotate(1.2deg); }
}
@keyframes sombra-piso { 0%, 100% { transform: scaleX(1); opacity: 1; } 50% { transform: scaleX(.78); opacity: .6; } }

/* ---------- tarjeta centrada (vinculado, errores, login) ---------- */
.centrado { min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 40px 20px; }
.aviso { width: 100%; max-width: 520px; background: var(--tarjeta); border-radius: 32px; padding: 36px 32px; box-shadow: var(--sombra);
  display: flex; flex-direction: column; align-items: center; gap: 14px; text-align: center; }
.aviso h1 { font-size: 30px; }

/* ---------- formulario ---------- */
.campo { display: flex; flex-direction: column; gap: 6px; text-align: left; width: 100%; }
.campo label { font-weight: 600; font-size: 15px; }
.campo input { font: inherit; padding: 12px 14px; border-radius: 14px; border: 1.5px solid var(--borde-fuerte); background: var(--fondo); color: var(--texto); min-height: 48px; }
.error { background: var(--error-suave); color: var(--error-tinta); border-radius: 14px; padding: 10px 14px; font-weight: 600; width: 100%; }

/* ---------- dashboard ---------- */
.kpi { display: flex; flex-direction: column; gap: 2px; }
.kpi .valor { font-family: Nunito, sans-serif; font-weight: 800; font-size: 44px; line-height: 1.1; }
.grafico { margin: 0; display: flex; flex-direction: column; gap: 16px; }
.grafico figcaption strong { font-family: Nunito, sans-serif; font-size: 20px; display: block; }
.fila-barra { display: grid; grid-template-columns: 104px minmax(0, 1fr) 40px; align-items: center; gap: 12px; font-size: 14px; }
.barra-h { height: 14px; background: var(--serie-1); border-radius: 0 4px 4px 0; transform-origin: left; animation: crecer-h .9s ease-out both; }
.fila-barra .num { font-weight: 600; text-align: right; }
.segmentos { display: flex; gap: 2px; height: 20px; }
.segmentos > div { min-width: 4px; transform-origin: left; animation: crecer-h .9s ease-out both; }
.segmentos > div:first-child { border-radius: 4px 0 0 4px; } .segmentos > div:last-child { border-radius: 0 4px 4px 0; }
.leyenda { margin: 0; padding: 0; list-style: none; display: flex; flex-wrap: wrap; gap: 8px 20px; font-size: 14px; }
.leyenda li { display: flex; align-items: center; gap: 8px; }
.punto { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
.c1 { background: var(--serie-1); } .c2 { background: var(--serie-2); } .c3 { background: var(--serie-3); } .c4 { background: var(--serie-4); }
.columnas { display: flex; align-items: flex-end; gap: 12px; height: 190px; border-bottom: 1px solid var(--borde); padding: 0 4px; }
.columna { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 6px; height: 100%; font-size: 13px; font-weight: 600; }
.columna .barra-v { width: 100%; max-width: 38px; background: var(--serie-1); border-radius: 4px 4px 0 0; transform-origin: bottom; animation: crecer .9s ease-out both; }
.ejes { display: flex; gap: 12px; padding: 0 4px; font-size: 13px; color: var(--texto-3); }
.ejes span { flex: 1; text-align: center; }
.tabla-caja { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 15px; min-width: 560px; }
th { text-align: left; color: var(--texto-3); font-size: 13px; font-weight: 600; padding: 10px 12px; border-bottom: 1px solid var(--borde); }
td { padding: 10px 12px; border-bottom: 1px solid var(--borde); }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; }
.vacio { padding: 28px; text-align: center; color: var(--texto-3); }
.politica h1 { font-size: 34px; } .politica h2 { font-size: 22px; margin-top: 28px; }
.politica p, .politica ul { margin-top: 10px; color: var(--texto-2); } .politica li { margin-top: 6px; }
@keyframes crecer-h { from { transform: scaleX(0); } to { transform: scaleX(1); } }

/* Con "reducir movimiento" se quitan los efectos bruscos (saltos, barras que
   crecen, el saludo) y la mascota sigue viva pero mas calmada: levita menos,
   parpadea, late y cambia de pose con un fundido sin rebote. */
@media (prefers-reduced-motion: reduce) {
  .salta, .r-saludo, .r-campana, .r-pulgar, .r-barra, .barra-h, .barra-v, .segmentos > div, .boton { animation: none !important; transition: none !important; }
  .r-check { animation: none; stroke-dashoffset: 0; }
  .escena .poses { animation-name: levitar-suave; animation-duration: 5s; }
  .escena .sombra-piso { animation-duration: 5s; }
  .escena .poses .robot { transform: none; transition: opacity .8s ease; }
  @keyframes levitar-suave { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-5px); } }
}
"""

FUENTES = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
    'family=Nunito:wght@700;800&amp;family=Inter:wght@400;500;600;700&amp;display=swap">'
)

FAVICON = (
    '<link rel="icon" href="data:image/svg+xml,'
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'%3E"
    "%3Crect x='4' y='8' width='32' height='26' rx='10' fill='%231F8A7E'/%3E"
    "%3Crect x='9' y='13' width='22' height='16' rx='6' fill='%23123B37'/%3E"
    "%3Ccircle cx='16' cy='21' r='2.4' fill='%239FF0E4'/%3E%3Ccircle cx='24' cy='21' r='2.4' fill='%239FF0E4'/%3E"
    "%3Cpath d='M20 7 C18 3 13 5 15 8 L20 12 L25 8 C27 5 22 3 20 7 Z' fill='%23E0567A'/%3E%3C/svg%3E\">"
)
