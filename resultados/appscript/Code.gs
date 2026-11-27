/**
 * Encuestas PRE y POST del piloto del chatbot (BAT-12 + SUS) y datos FICTICIOS de prueba.
 *
 * Como usarlo:
 *   1. Crea una Hoja de calculo nueva en Google Drive.
 *   2. Extensiones > Apps Script, pega este archivo completo y guarda.
 *   3. Ejecuta crearTodo() y acepta los permisos.
 *
 * Funciones que se ejecutan a mano:
 *   crearTodo()            Crea los formularios REALES (PRE y POST) vinculados a esta hoja.
 *   crearPrueba()          Crea COPIAS DE PRUEBA de los formularios ("[PRUEBA] ..."), les envía
 *                          respuestas ficticias con createResponse().submit() y arma
 *                          analisis_prueba_pre / analisis_prueba_post.
 *   prepararAnalisisReal() Cuando el piloto termine: arma analisis_pre / analisis_post con las
 *                          respuestas de los formularios reales.
 *
 * Las respuestas ficticias van SOLO a los formularios [PRUEBA]. Nunca al formulario real:
 * una respuesta enviada por script no se distingue de la de un participante.
 * Las pestañas analisis_* se descargan como CSV (Archivo > Descargar) para analisis_resultados.py.
 */

const CONFIG = {
  N_PRE: 30,           // inscritos que responden la encuesta inicial
  N_POST: 27,          // los que llegan a la encuesta final
  SEMILLA: 2026,
  PRE_DESDE: '2026-10-22',  // ventana en que se responde la encuesta inicial
  PRE_HASTA: '2026-10-25',
  POST_DESDE: '2026-11-23',
  POST_HASTA: '2026-11-26',
};

const ESCALA_BAT = ['Nunca', 'Rara vez', 'A veces', 'A menudo', 'Siempre'];

const BAT = [
  { cod: 'AG1', txt: 'En mis estudios, me siento mentalmente agotado/a.' },
  { cod: 'AG2', txt: 'Después de un día de clases o de estudio, me cuesta recuperar mis energías.' },
  { cod: 'AG3', txt: 'En mis estudios, me siento físicamente agotado/a.' },
  { cod: 'DM1', txt: 'Me cuesta encontrar entusiasmo por mis estudios.' },
  { cod: 'DM2', txt: 'Siento un fuerte rechazo hacia mis estudios.' },
  { cod: 'DM3', txt: 'Soy indiferente respecto a lo que mis estudios significan para los demás.' },
  { cod: 'DC1', txt: 'Cuando estudio, me cuesta mantener la atención.' },
  { cod: 'DC2', txt: 'Cuando estoy estudiando, me cuesta concentrarme.' },
  { cod: 'DC3', txt: 'Cometo errores en mis tareas o exámenes porque tengo la mente en otras cosas.' },
  { cod: 'DE1', txt: 'En mis estudios, me siento incapaz de controlar mis emociones.' },
  { cod: 'DE2', txt: 'No me reconozco en la forma en que reacciono emocionalmente en mis estudios.' },
  { cod: 'DE3', txt: 'En mis estudios, puedo reaccionar de forma exagerada sin querer.' },
];

const SUS = [
  { cod: 'SUS1', txt: 'Creo que me gustaría usar este chatbot con frecuencia.' },
  { cod: 'SUS2', txt: 'Encontré el chatbot innecesariamente complejo.' },
  { cod: 'SUS3', txt: 'Pensé que el chatbot era fácil de usar.' },
  { cod: 'SUS4', txt: 'Creo que necesitaría ayuda de alguien con conocimientos técnicos para usar este chatbot.' },
  { cod: 'SUS5', txt: 'Las distintas funciones del chatbot (apoyo emocional y agenda) estaban bien integradas.' },
  { cod: 'SUS6', txt: 'Noté demasiada inconsistencia en el chatbot.' },
  { cod: 'SUS7', txt: 'Imagino que la mayoría de personas aprendería a usar este chatbot muy rápido.' },
  { cod: 'SUS8', txt: 'Encontré el chatbot muy engorroso de usar.' },
  { cod: 'SUS9', txt: 'Me sentí con confianza al usar el chatbot.' },
  { cod: 'SUS10', txt: 'Necesité aprender muchas cosas antes de poder usar el chatbot.' },
];

const P = {
  consentimiento: 'Consentimiento informado',
  celular: 'Número de celular (el mismo con el que usas WhatsApp)',
  sexo: 'Sexo',
  edad: 'Edad',
  carrera: 'Carrera',
  ciclo: 'Ciclo que cursas',
  ocupacion: '¿Actualmente trabajas además de estudiar?',
  ayudo: '¿Qué fue lo que más te ayudó del chatbot?',
  mejorar: '¿Qué mejorarías o qué no te gustó?',
};

const CARRERAS = ['Ingeniería de Software', 'Administración', 'Derecho', 'Arquitectura',
  'Ingeniería Industrial', 'Contabilidad', 'Psicología'];
const OCUPACION = ['No, solo estudio', 'Sí, medio tiempo', 'Sí, tiempo completo'];

// ======================================================================
// 1. Formularios
// ======================================================================

function crearTodo() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const pre = crearFormularioPre_('');
  const post = crearFormularioPost_('');
  vincular_(ss, pre, 'respuestas_pre');
  vincular_(ss, post, 'respuestas_post');

  const info = hoja_(ss, 'LEEME');
  info.clear();
  info.getRange(1, 1, 4, 2).setValues([
    ['Formulario PRE (editar)', pre.getEditUrl()],
    ['Formulario PRE (enviar a participantes)', pre.getPublishedUrl()],
    ['Formulario POST (editar)', post.getEditUrl()],
    ['Formulario POST (enviar a participantes)', post.getPublishedUrl()],
  ]);
  info.autoResizeColumns(1, 2);
  Logger.log('PRE:  ' + pre.getPublishedUrl());
  Logger.log('POST: ' + post.getPublishedUrl());
}

function crearPrueba() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const pre = crearFormularioPre_('[PRUEBA] ');
  const post = crearFormularioPost_('[PRUEBA] ');
  const hPre = vincular_(ss, pre, 'PRUEBA_respuestas_pre');
  const hPost = vincular_(ss, post, 'PRUEBA_respuestas_post');

  const datos = construirFicticios_(CONFIG);
  enviarRespuestas_(pre, datos.pre);
  enviarRespuestas_(post, datos.post);
  SpreadsheetApp.flush();
  Utilities.sleep(3000);  // dar tiempo a que Forms copie las respuestas a la hoja

  const { tablaPre, tablaPost } = construirAnalisis_(hPre.getDataRange().getValues(),
    hPost.getDataRange().getValues());
  escribir_(hoja_(ss, 'analisis_prueba_pre'), tablaPre, '#fce8e6');
  escribir_(hoja_(ss, 'analisis_prueba_post'), tablaPost, '#fce8e6');

  const info = hoja_(ss, 'LEEME');
  const fila = info.getLastRow() + 2;
  info.getRange(fila, 1, 3, 2).setValues([
    ['[PRUEBA] PRE (editar)', pre.getEditUrl()],
    ['[PRUEBA] POST (editar)', post.getEditUrl()],
    ['Datos de prueba', 'Respuestas FICTICIAS. Borra los formularios [PRUEBA] y sus pestañas antes del análisis real.'],
  ]);
  Logger.log('Prueba lista: ' + (datos.pre.length - 1) + ' respuestas PRE y ' +
    (datos.post.length - 1) + ' POST enviadas a los formularios [PRUEBA].');
}

/** Vincula el formulario a la hoja y renombra la pestaña de respuestas que crea Forms. */
function vincular_(ss, form, nombre) {
  form.setDestination(FormApp.DestinationType.SPREADSHEET, ss.getId());
  SpreadsheetApp.flush();
  const id = form.getId();
  for (let i = 0; i < 10; i++) {
    const h = ss.getSheets().find(s => {
      const url = s.getFormUrl();
      return url && FormApp.openByUrl(url).getId() === id;
    });
    if (h) { h.setName(nombre); return h; }
    Utilities.sleep(1000);
  }
  throw new Error('Forms no creó la pestaña de respuestas para ' + form.getTitle());
}

/** Envía cada fila (sin la marca temporal) como una respuesta del formulario. */
function enviarRespuestas_(form, filas) {
  const items = {};
  form.getItems().forEach(it => { if (it.getTitle()) items[it.getTitle().trim()] = it; });
  const encabezado = filas[0];

  filas.slice(1).forEach((fila, n) => {
    const resp = form.createResponse();
    encabezado.forEach((titulo, j) => {
      if (j === 0) return;  // marca temporal: la pone Forms
      const it = items[titulo];
      if (!it) throw new Error('No se encontró la pregunta: "' + titulo + '"');
      const v = fila[j];
      if (v === '' || v === null) return;  // preguntas opcionales en blanco
      let r;
      switch (it.getType()) {
        case FormApp.ItemType.SCALE: r = it.asScaleItem().createResponse(Number(v)); break;
        case FormApp.ItemType.TEXT: r = it.asTextItem().createResponse(String(v)); break;
        case FormApp.ItemType.PARAGRAPH_TEXT: r = it.asParagraphTextItem().createResponse(String(v)); break;
        case FormApp.ItemType.MULTIPLE_CHOICE: r = it.asMultipleChoiceItem().createResponse(String(v)); break;
        case FormApp.ItemType.LIST: r = it.asListItem().createResponse(String(v)); break;
        case FormApp.ItemType.CHECKBOX: r = it.asCheckboxItem().createResponse([String(v)]); break;
        default: throw new Error('Tipo de pregunta no soportado: ' + it.getType());
      }
      resp.withItemResponse(r);
    });
    resp.submit();
    if ((n + 1) % 10 === 0) Logger.log((n + 1) + ' respuestas enviadas a ' + form.getTitle());
  });
}

function crearFormularioPre_(prefijo) {
  const f = FormApp.create(prefijo + 'Encuesta inicial – Bienestar académico (piloto chatbot)');
  f.setDescription(
    'Esta encuesta es parte de la tesis "Chatbot conversacional con IA en WhatsApp para apoyo ' +
    'emocional y reducción del burnout". Toma unos 5 minutos. Tus respuestas son confidenciales y ' +
    'solo se usarán con fines académicos. Tu número de celular sirve únicamente para relacionar ' +
    'esta encuesta con la final; no se publica ni se comparte.');
  f.setCollectEmail(false);
  f.setProgressBar(true);

  f.addCheckboxItem().setTitle(P.consentimiento)
    .setHelpText('Leí la información del estudio y acepto participar de forma voluntaria. Sé que puedo retirarme cuando quiera.')
    .setChoiceValues(['Acepto participar']).setRequired(true);

  agregarDatosGenerales_(f);

  f.addPageBreakItem().setTitle('Cómo te has sentido en tus estudios')
    .setHelpText('Piensa en las últimas semanas. Marca con qué frecuencia te pasa cada situación.\n' +
      '1 = Nunca · 2 = Rara vez · 3 = A veces · 4 = A menudo · 5 = Siempre');
  BAT.forEach(it => agregarEscala_(f, it.txt, 'Nunca', 'Siempre'));
  return f;
}

function crearFormularioPost_(prefijo) {
  const f = FormApp.create(prefijo + 'Encuesta final – Bienestar académico y uso del chatbot');
  f.setDescription(
    'Gracias por participar en el piloto. Esta encuesta tiene dos partes: la primera repite las ' +
    'preguntas sobre cómo te sientes en tus estudios y la segunda trata sobre el chatbot. Toma unos 7 minutos.');
  f.setCollectEmail(false);
  f.setProgressBar(true);

  f.addTextItem().setTitle(P.celular)
    .setHelpText('Solo números, sin +51. Ej.: 987654321')
    .setValidation(FormApp.createTextValidation().requireTextMatchesPattern('^9\\d{8}$')
      .setHelpText('Escribe los 9 dígitos de tu celular').build())
    .setRequired(true);

  f.addPageBreakItem().setTitle('Cómo te has sentido en tus estudios')
    .setHelpText('Piensa en las últimas semanas. Marca con qué frecuencia te pasa cada situación.\n' +
      '1 = Nunca · 2 = Rara vez · 3 = A veces · 4 = A menudo · 5 = Siempre');
  BAT.forEach(it => agregarEscala_(f, it.txt, 'Nunca', 'Siempre'));

  f.addPageBreakItem().setTitle('Tu experiencia con el chatbot')
    .setHelpText('Indica qué tan de acuerdo estás con cada frase.\n1 = Totalmente en desacuerdo · 5 = Totalmente de acuerdo');
  SUS.forEach(it => agregarEscala_(f, it.txt, 'Totalmente en desacuerdo', 'Totalmente de acuerdo'));

  f.addPageBreakItem().setTitle('Comentarios');
  f.addParagraphTextItem().setTitle(P.ayudo).setRequired(false);
  f.addParagraphTextItem().setTitle(P.mejorar).setRequired(false);
  return f;
}

function agregarDatosGenerales_(f) {
  f.addPageBreakItem().setTitle('Datos generales');
  f.addTextItem().setTitle(P.celular)
    .setHelpText('Solo números, sin +51. Ej.: 987654321')
    .setValidation(FormApp.createTextValidation().requireTextMatchesPattern('^9\\d{8}$')
      .setHelpText('Escribe los 9 dígitos de tu celular').build())
    .setRequired(true);
  f.addMultipleChoiceItem().setTitle(P.sexo).setChoiceValues(['Femenino', 'Masculino', 'Prefiero no decirlo']).setRequired(true);
  f.addTextItem().setTitle(P.edad)
    .setValidation(FormApp.createTextValidation().requireNumberBetween(16, 60).build()).setRequired(true);
  f.addListItem().setTitle(P.carrera).setChoiceValues(CARRERAS.concat(['Otra'])).setRequired(true);
  f.addListItem().setTitle(P.ciclo).setChoiceValues(['1','2','3','4','5','6','7','8','9','10']).setRequired(true);
  f.addMultipleChoiceItem().setTitle(P.ocupacion).setChoiceValues(OCUPACION).setRequired(true);
}

function agregarEscala_(f, titulo, izq, der) {
  f.addScaleItem().setTitle(titulo).setBounds(1, 5).setLabels(izq, der).setRequired(true);
}

// ======================================================================
// 2. Datos ficticios (mismo orden de columnas que la hoja de respuestas de Forms)
// ======================================================================

/** Lógica pura (sin servicios de Google) para poder probarla fuera de Apps Script. */
function construirFicticios_(cfg) {
  const rnd = mulberry32_(cfg.SEMILLA);
  const normal = (m, s) => {
    const u = Math.max(rnd(), 1e-9), v = rnd();
    return m + s * Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
  };
  const elegir = (arr, pesos) => {
    if (!pesos) return arr[Math.floor(rnd() * arr.length)];
    let r = rnd() * pesos.reduce((a, b) => a + b, 0);
    for (let i = 0; i < arr.length; i++) { r -= pesos[i]; if (r <= 0) return arr[i]; }
    return arr[arr.length - 1];
  };
  const lik = x => Math.min(5, Math.max(1, Math.round(x)));
  const fecha = (desde, hasta) => {
    const a = new Date(desde + 'T07:00:00-05:00').getTime();
    const b = new Date(hasta + 'T23:30:00-05:00').getTime();
    let t = a + rnd() * (b - a);
    const h = new Date(t).getUTCHours() - 5;  // hora Lima
    if (h >= 0 && h < 7) t += 8 * 3600e3;     // casi nadie responde de madrugada
    return new Date(t);
  };

  // sesgo por dimensión: el agotamiento suele ser lo más alto en estudiantes
  const ajusteDim = { AG: 0.45, DM: -0.25, DC: 0.1, DE: -0.3 };

  const personas = [];
  const usados = {};
  for (let i = 0; i < cfg.N_PRE; i++) {
    let cel;
    do { cel = '9' + String(Math.floor(rnd() * 1e8)).padStart(8, '0'); } while (usados[cel]);
    usados[cel] = true;
    const trabaja = elegir(OCUPACION, [0.62, 0.28, 0.10]);
    const nivel = normal(2.85, 0.5) + (trabaja === OCUPACION[0] ? 0 : 0.25);
    personas.push({
      cel, trabaja, nivel,
      sexo: elegir(['Femenino', 'Masculino', 'Prefiero no decirlo'], [0.55, 0.42, 0.03]),
      edad: Math.round(Math.min(29, Math.max(17, normal(20.8, 2.1) + (trabaja === OCUPACION[2] ? 3 : 0)))),
      carrera: elegir(CARRERAS, [0.34, 0.14, 0.12, 0.1, 0.12, 0.1, 0.08]),
      ciclo: String(Math.min(10, Math.max(1, Math.round(normal(5.6, 2.2))))),
      // compromiso con el bot: algunos lo usan mucho, otros casi nada
      uso: Math.min(1.8, Math.max(0.1, normal(1, 0.45))),
      estiloResp: normal(0, 0.25),  // algunos tienden a marcar más alto o más bajo
    });
  }

  const itemsBat = (p, nivel) => BAT.map(it => {
    const d = it.cod.slice(0, 2);
    return lik(normal(nivel + ajusteDim[d] + p.estiloResp, 0.6));
  });

  const pre = [['Marca temporal', P.consentimiento, P.celular, P.sexo, P.edad, P.carrera, P.ciclo, P.ocupacion]
    .concat(BAT.map(b => b.txt))];
  const fechasPre = personas.map(() => fecha(cfg.PRE_DESDE, cfg.PRE_HASTA)).sort((a, b) => a - b);
  personas.forEach((p, i) => {
    p.bat_pre = itemsBat(p, p.nivel);
    pre.push([fechasPre[i], 'Acepto participar', p.cel, p.sexo, p.edad, p.carrera, p.ciclo, p.trabaja]
      .concat(p.bat_pre));
  });

  // abandonan los que menos usaron el bot (más creíble que al azar)
  const quedan = personas.slice().sort((a, b) => b.uso - a.uso).slice(0, cfg.N_POST);
  const post = [['Marca temporal', P.celular].concat(BAT.map(b => b.txt), SUS.map(s => s.txt), [P.ayudo, P.mejorar])];
  const fechasPost = quedan.map(() => fecha(cfg.POST_DESDE, cfg.POST_HASTA)).sort((a, b) => a - b);
  const orden = quedan.slice().sort(() => rnd() - 0.5);
  orden.forEach((p, i) => {
    // la mejora depende del uso, con ruido; algunos empeoran un poco (semana de parciales)
    const mejora = 0.12 + 0.28 * p.uso + normal(0, 0.28);
    p.bat_post = itemsBat(p, p.nivel - mejora);
    const gusto = normal(3.75, 0.45) + 0.2 * (p.uso - 1);  // actitud general hacia el bot
    const sus = SUS.map((s, k) => {
      const positivo = k % 2 === 0;
      return lik(normal(positivo ? gusto : 6 - gusto, 0.55));
    });
    const [ayudo, mejorar] = comentarios_(rnd, elegir, p.uso);
    post.push([fechasPost[i], p.cel].concat(p.bat_post, sus, [ayudo, mejorar]));
  });

  return { pre, post };
}

function comentarios_(rnd, elegir, uso) {
  const ayudo = [
    'agendar mis trabajos solo escribiendole',
    'Me ayudo a organizar las entregas de la semana, antes se me pasaban',
    'que me recuerde los examenes en el calendario',
    'poder hablar cuando estaba estresada, a cualquier hora',
    'Que no te juzga, puedes contarle cosas que no le dirias a alguien',
    'lo de las tareas, lo de las emociones lo use poco',
    'Me calmaba un poco en semana de parciales',
    'responde rapido y entiende lo que le escribes',
    'Tener todo en whatsapp sin descargar otra app',
    'me ayudo a ver que tenia demasiadas cosas el mismo dia y reorganizarme',
    'los consejos cuando le dije que no podia dormir por los trabajos',
    'organizacion',
    'Que me pregunte si confirmo antes de guardar en el calendario',
  ];
  const mejorar = [
    'a veces no entendia fechas como "el otro jueves" o "pasado mañana en la noche"',
    'Tuve que vincular google calendar dos veces porque no me salia',
    'las respuestas son un poco largas',
    'nada, estuvo bien',
    'A veces repetia las mismas frases de animo',
    'que se pueda borrar o cambiar una tarea desde el chat',
    'se demoraba en contestar algunas veces',
    'que mande recordatorios antes de la entrega, no solo que lo guarde',
    'ninguna',
    'que entienda audios',
    'un poco robotico cuando le cuentas algo serio',
    'Que pueda ver mis tareas de la semana en un mensaje',
  ];
  // los que lo usaron poco dejan más respuestas en blanco
  const pBlanco = uso < 0.6 ? 0.55 : 0.18;
  return [
    rnd() < pBlanco ? '' : elegir(ayudo),
    rnd() < pBlanco + 0.1 ? '' : elegir(mejorar),
  ];
}

function mulberry32_(a) {
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ======================================================================
// 3. Tablas limpias para el análisis (códigos AG1..., SUS1...)
// ======================================================================

function prepararAnalisisReal() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const leer = n => {
    const h = ss.getSheetByName(n);
    if (!h) throw new Error('No existe la pestaña ' + n + '. ¿Ejecutaste crearTodo()?');
    return h.getDataRange().getValues();
  };
  escribirAnalisis_(ss, leer('respuestas_pre'), leer('respuestas_post'));
  Logger.log('analisis_pre y analisis_post actualizados con las respuestas reales.');
}

function escribirAnalisis_(ss, pre, post) {
  const { tablaPre, tablaPost } = construirAnalisis_(pre, post);
  escribir_(hoja_(ss, 'analisis_pre'), tablaPre, '#e8f0fe');
  escribir_(hoja_(ss, 'analisis_post'), tablaPost, '#e8f0fe');
}

function construirAnalisis_(pre, post) {
  const col = (enc, titulo) => {
    const i = enc.indexOf(titulo);
    if (i < 0) throw new Error('Falta la columna: ' + titulo);
    return i;
  };
  const limpiarCel = v => String(v).replace(/\D/g, '').slice(-9);
  const encPre = pre[0], encPost = post[0];

  const codigos = {};
  const tablaPre = [['codigo', 'celular', 'sexo', 'edad', 'carrera', 'ciclo', 'trabaja'].concat(BAT.map(b => b.cod))];
  pre.slice(1).forEach((f, i) => {
    const cel = limpiarCel(f[col(encPre, P.celular)]);
    if (codigos[cel]) return;  // si alguien respondió dos veces, vale la primera
    const cod = 'P' + String(Object.keys(codigos).length + 1).padStart(2, '0');
    codigos[cel] = cod;
    const sexo = { Femenino: 'F', Masculino: 'M' }[f[col(encPre, P.sexo)]] || 'NR';
    const trabaja = f[col(encPre, P.ocupacion)] === OCUPACION[0] ? 'No' : 'Si';
    tablaPre.push([cod, cel, sexo, Number(f[col(encPre, P.edad)]), f[col(encPre, P.carrera)],
      Number(f[col(encPre, P.ciclo)]), trabaja].concat(BAT.map(b => Number(f[col(encPre, b.txt)]))));
  });

  const tablaPost = [['codigo', 'celular'].concat(BAT.map(b => b.cod), SUS.map(s => s.cod), ['que_te_ayudo', 'que_mejorarias'])];
  post.slice(1).forEach(f => {
    const cel = limpiarCel(f[col(encPost, P.celular)]);
    const cod = codigos[cel];
    if (!cod) return;  // respondió la final pero no la inicial: no sirve para el pre-post
    tablaPost.push([cod, cel].concat(
      BAT.map(b => Number(f[col(encPost, b.txt)])),
      SUS.map(s => Number(f[col(encPost, s.txt)])),
      [f[col(encPost, P.ayudo)], f[col(encPost, P.mejorar)]]));
  });
  tablaPost.splice(1, tablaPost.length - 1, ...tablaPost.slice(1).sort((a, b) => a[0].localeCompare(b[0])));
  return { tablaPre, tablaPost };
}

// ======================================================================
// utilidades
// ======================================================================

function hoja_(ss, nombre) {
  return ss.getSheetByName(nombre) || ss.insertSheet(nombre);
}

function escribir_(h, filas, color) {
  h.clear();
  h.getRange(1, 1, filas.length, filas[0].length).setValues(filas);
  h.getRange(1, 1, 1, filas[0].length).setFontWeight('bold').setBackground(color).setWrap(true);
  h.setFrozenRows(1);
}

// Para probar fuera de Google (node): exporta las funciones puras.
if (typeof module !== 'undefined') {
  module.exports = { construirFicticios_, construirAnalisis_, CONFIG, BAT, SUS };
}
