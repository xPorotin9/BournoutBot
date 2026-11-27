# Chatbot de apoyo emocional y organización de tareas

Chatbot de WhatsApp para estudiantes de la Universidad La Salle de Arequipa.
Combina acompañamiento emocional con organización de tareas en Google Calendar.
Proyecto de tesis de José Carlos Machaca Vera.

## Estructura del repositorio

```
app/                      código del chatbot
  emotional/              clasificador emocional, respuesta empática, crisis
  onboarding/             presentación, privacidad y consentimiento
  llm/                    interfaz LLMProvider y proveedor compatible con OpenAI
  storage/                modelos y acceso a datos (SQLAlchemy)
  tasks/                  extracción de tareas y confirmación antes de agendar
  calendar/               interfaz CalendarProvider, Google Calendar y vinculación OAuth
  whatsapp/               webhook y cliente de la Cloud API
tests/                    pruebas automatizadas (pytest), mismo orden que app/
docs/
  sprints/                entregables de cada sprint
.github/workflows/ci.yml  integración continua: Ruff + pytest en cada push
```

## Estado

| Sprint | Alcance | Estado |
|---|---|---|
| 1 | Arquitectura y webhook | webhook implementado en el Sprint 2 |
| 2 | Módulo de apoyo emocional | **completo** — fases 0 a 8 |
| 3 | Extracción de tareas y Google Calendar | **completo** — HU-08 a HU-12 |
| 4 | Integración de los tres módulos, recordatorios | **completo** — HU-13, HU-14 y HU-15 |

Historias cerradas: las 17 del backlog (HU-01 a HU-17).
Casos de prueba PU-01 a PU-14 cubiertos.

Lo que el bot hace hoy por WhatsApp:

- Acompañamiento emocional con memoria de la conversación y protocolo de crisis.
- Agendar en Google Calendar: *«mañana estudio de 9 hasta mediodía»*.
- Modificar lo agendado: *«pasa el parcial a las 5»*.
- Cancelar lo agendado: *«ya no tengo la reunión del jueves»*.
- Recordar cada compromiso una hora antes (los de todo el día, esa mañana).
- Orientar, sin resolverlo, cuando le piden algo fuera de su alcance
  (*«explícame las derivadas»*).

Todo cambio en el calendario espera un *sí* antes de hacerse.

## Páginas web

| Dirección | Para quién | Qué muestra |
|---|---|---|
| `/` | Público | Qué es el bot, con la mascota animada y el botón para escribirle por WhatsApp |
| `/privacidad` | Público | Política de privacidad (Meta la exige) |
| `/admin` | Investigador, con usuario y contraseña | Dashboard de uso (HU-15) |
| `/admin/estadisticas.csv` y `.json` | Investigador | Los mismos conteos, para Excel o análisis |

Todas tienen modo oscuro y respetan *reducir movimiento*. Una dirección que no
existe muestra una página amable en vez de un error.

### Panel del investigador (HU-15)

Solo conteos: estudiantes por estado del consentimiento, mensajes por emoción,
uso de la agenda (propuestas, confirmadas, descartadas, canceladas,
recordatorios), crisis por tipo, y todo eso por semana (lunes a domingo, hora
de Lima). Nunca texto, ids ni códigos de usuario.

El usuario y la contraseña van en `ADMIN_USUARIO` y `ADMIN_CLAVE`; sin las dos,
el panel queda cerrado. Al entrar se usa una cookie firmada con `TOKEN_SECRET`
que vence en 8 horas, y tras 5 intentos fallidos desde una misma dirección hay
que esperar 15 minutos. El CSV va separado por punto y coma, para que Excel en
español lo abra en columnas.

## Despliegue

| Pieza | Dónde |
|---|---|
| Bot | Render, plan gratuito (`render.yaml`); se actualiza solo en cada push a `main` |
| Base de datos | Supabase (PostgreSQL), con *Row Level Security* en todas las tablas |
| WhatsApp | Cloud API de Meta, con token permanente de un usuario del sistema |
| Recordatorios | cron-job.org llama a `GET /recordatorios` cada 10 minutos; esa visita también evita que Render duerma el servidor |

Las variables secretas se cargan en el panel de Render, nunca en el repositorio.

## Puesta en marcha

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
copy .env.example .env
```

Luego llena el `.env`. Lo mínimo para conversar por consola es `LLM_API_KEY`.

```bash
python -m app.cli
```

Dentro del chat: `/reset` borra tu usuario y vuelve a empezar desde el
onboarding, `/salir` termina.

## Ejecutarlo en Visual Studio Code

1. **Archivo → Abrir carpeta…** y elige la carpeta del proyecto.
2. Instala la extensión **Python** de Microsoft si VS Code la sugiere.
3. Abre una terminal (**Terminal → Nueva terminal**) y corre los comandos de
   *Puesta en marcha* de arriba.
4. `Ctrl+Shift+P` → **Python: Select Interpreter** → elige el que dice `.venv`.

Para ver los resultados de las pruebas:

- En la terminal: `pytest -v` muestra cada prueba con `PASSED` o `FAILED`, y
  `pytest --cov=app --cov-report=html` genera un reporte de cobertura en
  `htmlcov/index.html` que se abre en el navegador.
- En la interfaz: el ícono del matraz (**Testing**) de la barra lateral. La
  primera vez pide configurar: elige **pytest** y la carpeta `tests`. Ahí se ve
  el árbol de pruebas y se pueden correr una por una.

Para conversar con el bot sin WhatsApp: `python -m app.cli` (necesita
`LLM_API_KEY` en el `.env`).

## Configuración

### Proveedor de LLM

Sirve cualquier proveedor con API compatible con la de OpenAI. Cambiar de
proveedor (RNF-0007) es cambiar tres líneas del `.env`, sin tocar el código.

**Groq (gratis, recomendado para desarrollo).** No pide tarjeta y no usa las
conversaciones para entrenar sus modelos. La clave se crea en
<https://console.groq.com/keys> y empieza con `gsk_`.

```
LLM_API_KEY=gsk_...
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=openai/gpt-oss-120b
```

Groq retira modelos con frecuencia. Si el bot responde siempre con el mensaje
de "no puedo responderte bien", revisa que el modelo siga en
<https://console.groq.com/docs/models>.

**DeepSeek (de pago).** Es prepago: sin saldo, la API responde `402
Insufficient Balance`. La clave se saca en <https://platform.deepseek.com> y
empieza con `sk-`.

```
LLM_API_KEY=sk-...
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-flash
```

Al pegar la clave, cuida que la línea quede `LLM_API_KEY=clave` una sola vez,
sin comillas ni espacios.

Ningún módulo importa el SDK: todos hablan con la interfaz `LLMProvider`
(`app/llm/base.py`). La única clase que toca el SDK es `DeepSeekProvider`.

### Base de datos

En desarrollo, SQLite local; no hay nada que instalar.

```
DATABASE_URL=sqlite:///./chatbot.db
```

Para el piloto, Supabase. En el panel: **Project Settings → Database →
Connection string → Session pooler**, y reemplaza el prefijo `postgresql://`
por `postgresql+psycopg://`:

```
DATABASE_URL=postgresql+psycopg://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres
```

Hay que instalar el driver: `pip install -e ".[postgres]"`.

Se usa el *pooler* y no la conexión directa porque la directa de Supabase es
solo IPv6 salvo que se pague el add-on de IPv4.

Al arrancar sobre PostgreSQL, el bot activa *Row Level Security* en todas sus
tablas. Supabase publica las tablas del esquema `public` por su API REST; con
RLS activo y sin políticas, esa API no puede leer nada, y el bot, que se
conecta como dueño de las tablas, sigue funcionando igual.

Si la contraseña tiene caracteres como `@`, `:` o `/`, hay que escribirlos
codificados en la URL (`@` es `%40`).

### WhatsApp Cloud API

```
WHATSAPP_TOKEN=
WHATSAPP_PHONE_ID=
WHATSAPP_VERIFY_TOKEN=lo-que-quieras-mientras-coincida-con-Meta
```

```bash
uvicorn app.main:app --reload
ngrok http 8000
```

La URL de ngrok más `/webhook` va en Meta for Developers, con el mismo
`WHATSAPP_VERIFY_TOKEN`. Meta hace un `GET /webhook` para verificar y a partir
de ahí manda los mensajes por `POST`.

**Un número registrado en la Cloud API no puede estar al mismo tiempo en la app
de WhatsApp ni en WhatsApp Business.** Para desarrollo alcanza el número de
prueba que da Meta (habla con hasta 5 destinatarios que registres a mano). Para
el piloto con ~30 participantes hace falta un chip aparte.

## Desarrollo

```bash
pytest                                  # toda la suite
pytest --cov=app/emotional --cov=app/onboarding --cov-report=term-missing
ruff check . && ruff format --check .
```

Ninguna prueba llama a la API real: usan `FakeLLM` (`app/llm/fake.py`), que
devuelve respuestas encoladas y sabe simular timeouts y caídas.

## Arquitectura

```
mensaje de WhatsApp
      |
  app/main.py          responde 200 y procesa en segundo plano
      |
  app/router.py
      |- onboarding    HU-17 -> HU-16 -> HU-03; sin consentimiento no se guarda nada
      |- crisis        HU-07; filtro local primero, LLM después
      |- fuera de alcance   HU-14; lista de frases obvias, sin llamar al LLM
      |- tareas        HU-08 a HU-12: crear, modificar o cancelar, siempre con un "sí"
      |- clasificador  HU-04 y, en la misma llamada, fuera de alcance (HU-14)
      |- responder     HU-05, HU-06; usa los últimos N mensajes
      |
  app/whatsapp/client.py     envía la respuesta

GET /recordatorios (cron-job.org, cada 10 min)
      |
  app/tasks/recordatorios.py   HU-13: avisa lo que empieza en la próxima hora

GET /admin (con usuario y contraseña)
      |
  app/metricas.py              HU-15: solo conteos, por semana

GET /, /privacidad, /admin
      |
  app/web/                     páginas, mascota y estilos (modo claro y oscuro)
```

## Privacidad (RNF-0003, Ley N.º 29733)

- El número de WhatsApp nunca se guarda en claro. Para identificar al usuario se
  usa su hash con salt; para poder enviarle recordatorios se guarda además
  cifrado con `TOKEN_SECRET`, y solo después del consentimiento.
- De un episodio de crisis se registra usuario, fecha y tipo de señal. Nunca el
  texto del mensaje, ni en `crisis_events` ni en `messages`.
- Antes del consentimiento no se archiva ningún mensaje.
- En los logs los usuarios aparecen por hash recortado.

Un límite de WhatsApp a tener en cuenta: el bot solo puede escribir primero
dentro de las 24 horas desde el último mensaje de la persona. Un recordatorio
fuera de esa ventana no sale (haría falta una plantilla aprobada por Meta).

## Pendiente antes del piloto

- [ ] Que el asesor valide el texto del protocolo de crisis
      (`app/emotional/crisis.py`, función `mensaje_derivacion`).
- [ ] Confirmar el dato real del servicio psicológico de la universidad
      (`CONTACTO_PSICOLOGIA_UNIV`).
- [ ] Que el asesor y el comité de ética validen el texto del consentimiento
      (`app/onboarding/messages.py`).
- [ ] Definir `PRIVACY_SALT` definitivo y no volver a cambiarlo.
- [ ] Conseguir el número dedicado de WhatsApp.
