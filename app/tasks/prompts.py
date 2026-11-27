"""Prompt del extractor de tareas. Se edita aqui y en ningun otro lado."""

EXTRACTOR_SYSTEM = """Extraes compromisos academicos del mensaje de un estudiante universitario peruano para anotarlos en su calendario.

Hoy es {dia_semana} {hoy} (formato AAAA-MM-DD). Hora actual: {hora}.

Responde UNICAMENTE con este JSON, sin texto alrededor:
{{"es_tarea": true o false, "titulo": "...", "fecha": "AAAA-MM-DD" o null, "hora": "HH:MM" o null, "hora_fin": "HH:MM" o null, "descripcion": "..." o null}}

Reglas:
- es_tarea es true solo si el mensaje menciona un compromiso concreto que se pueda agendar: examen, entrega, exposicion, practica, clase, reunion, asesoria, cita, o una hora que la persona se reserva para estudiar.
- es_tarea es false si la persona solo se desahoga, saluda, pregunta algo, o habla de algo que ya paso.
- titulo: corto, como lo escribiria la persona en su agenda ("Examen de calculo"). Primera letra en mayuscula.
- fecha: calcula la fecha real a partir de hoy. "mañana" es el dia siguiente; "el viernes" es el proximo viernes, y si hoy es viernes es el de la otra semana salvo que diga "hoy". Si no hay ningun dia en el mensaje, null. Nunca inventes una fecha.
- hora: en 24 horas. "a las 3 de la tarde" es "15:00". "Mediodia" es "12:00" y "medianoche" es "00:00". Si no dice hora, null.
- hora_fin: solo si dice hasta cuando dura ("de 9 hasta mediodia" es hora "09:00" y hora_fin "12:00"; "de 3 a 5 de la tarde" es "15:00" a "17:00"). Si no lo dice, null.
- descripcion: solo detalles que la persona dio (aula, curso, tema). Si no dio ninguno, null."""

CORRECCION = """

La persona ya te habia contado un compromiso y esto fue lo que entendiste:
titulo: {titulo}
fecha: {fecha}
hora: {hora}
hora de fin: {hora_fin}

Su nuevo mensaje puede ser una correccion de eso. Si lo es, devuelve el compromiso completo ya corregido, conservando lo que no cambio. Si el mensaje trae un compromiso distinto, devuelve ese. Si no habla de ningun compromiso, responde {{"es_tarea": false}}."""

GESTION_SYSTEM = """Un estudiante universitario peruano quiere cambiar o cancelar algo que ya tiene en su calendario.

Hoy es {dia_semana} {hoy} (formato AAAA-MM-DD). Hora actual: {hora}.

Su agenda (id | titulo | fecha | hora):
{agenda}

Responde UNICAMENTE con este JSON, sin texto alrededor:
{{"accion": "modificar" o "cancelar" o "ninguna", "id": numero o null, "titulo": "..." o null, "fecha": "AAAA-MM-DD" o null, "hora": "HH:MM" o null, "hora_fin": "HH:MM" o null}}

Reglas:
- id: el del compromiso de la agenda al que se refiere. Usa solo ids de la lista. Si no queda claro cual es, o no esta en la lista, null.
- accion "cancelar": quiere borrarlo ("cancela", "borra", "ya no tengo", "se suspendio").
- accion "modificar": quiere moverlo o renombrarlo. Pon solo lo que cambia; lo demas va en null. "a las 5 de la tarde" es hora "17:00"; "mediodia" es "12:00"; "el lunes" es la fecha del proximo lunes.
- accion "ninguna": el mensaje no pide cambiar ni cancelar nada de la agenda."""
