# AgendApp

Sistema de gestión de citas con API REST en Django, frontend en React (Vite) y base de datos PostgreSQL (Neon). El despliegue está preparado para **Render** mediante el archivo `render.yaml`.

## Estructura

```
.
├── backend/          # API Django + DRF
│   ├── sql/          # Esquema PostgreSQL y SQLite para instalaciones nuevas
│   ├── requirements.txt
│   └── manage.py
├── frontend/         # Aplicación React + Vite
│   ├── src/
│   └── package.json
├── render.yaml       # Blueprint de Render (API + frontend estático)
├── .gitignore
└── README.md
```

> Los HTML del prototipo anterior no forman parte de este repositorio: quedaron excluidos en `.gitignore` porque no se usan en producción.

## Enlaces de interés (producción)

| Recurso | URL |
| --- | --- |
| Aplicación web | <https://agendappvweb-1.onrender.com> |
| API | <https://agendappvweb.onrender.com> |
| Documentación Swagger | <https://agendappvweb.onrender.com/api/docs/> |
| Documentación ReDoc | <https://agendappvweb.onrender.com/api/redoc/> |
| Esquema OpenAPI | <https://agendappvweb.onrender.com/api/schema/> |
| Estado del servicio | <https://agendappvweb.onrender.com/api/health/> |
| Panel Django | <https://agendappvweb.onrender.com/admin/> |
| Repositorio GitHub | <https://github.com/Ibaannss/agendappvweb> |
| Panel Render | <https://dashboard.render.com> |
| Consola Neon | <https://console.neon.tech> |
| Brevo (correos) | <https://app.brevo.com> |

## Requisitos

- Python 3.13+
- Node.js 22+ y pnpm 11
- PostgreSQL (Neon en producción)

## Ejecutar en local

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # completar variables
python manage.py migrate
python manage.py runserver 8000
```

- API: <http://127.0.0.1:8000/api/>
- Salud: <http://127.0.0.1:8000/health/>
- Documentación: <http://127.0.0.1:8000/api/docs/>

Para una base local rápida con SQLite, copia `.env.local.example` como `.env` y ejecuta:

```powershell
python setup_local_db.py
```

### 2. Frontend

```powershell
cd frontend
pnpm install
pnpm dev
```

Frontend local: <http://127.0.0.1:5500>. Vite redirige `/api` al backend en `127.0.0.1:8000`.

## Variables de entorno del backend

| Variable | Uso |
| --- | --- |
| `DEBUG` | `False` en producción |
| `SECRET_KEY` | Clave secreta de Django |
| `ALLOWED_HOSTS` | Hosts permitidos, separados por coma |
| `DATABASE_URL` | Cadena de conexión PostgreSQL (Neon) |
| `CORS_ALLOWED_ORIGINS` | Origen del frontend, por ejemplo `https://agendappvweb-1.onrender.com` |
| `FRONTEND_BASE_URL` | URL pública del frontend (redirección de la raíz y enlaces de correo) |
| `USE_HTTPS` | `True` en producción |
| `EMAIL_BACKEND` | `notificaciones.email_backend.BrevoEmailBackend` en producción |
| `BREVO_API_KEY` | Clave de la API de Brevo para enviar correos |
| `DEFAULT_FROM_EMAIL` | Remitente; debe estar verificado en Brevo |

> `.env` está excluido de Git. Nunca subas credenciales reales al repositorio.

## Instalación de la base de datos

En una base **nueva**, ejecuta en este orden desde el editor SQL de Neon:

1. `backend/sql/schema.sql`
2. `backend/sql/constraints.sql`

Las tablas del negocio usan `managed = False`, por lo que `manage.py migrate` solo administra las tablas internas de Django. **No vuelvas a ejecutar `schema.sql` sobre una base que ya tiene las tablas.**

## Despliegue en Render

1. Sube el repositorio a GitHub (la raíz debe contener `backend/`, `frontend/` y `render.yaml`).
2. En Render: **New → Blueprint** y selecciona el repositorio.
3. Render creará dos servicios:
   - `agendappvweb` (Django + Gunicorn)
   - `agendappvweb-1` (frontend estático)
4. Completa los secretos que no están en el Blueprint:
   - `DATABASE_URL`
   - `BREVO_API_KEY`
5. Verifica las URLs. Si Render agrega un sufijo a los nombres, actualiza:
   - `ALLOWED_HOSTS`
   - `CORS_ALLOWED_ORIGINS`
   - `FRONTEND_BASE_URL`
   - `VITE_API_BASE` del sitio estático

### Verificación posterior al despliegue

- `https://TU-API.onrender.com/health/` → `{"status": "ok"}`
- `https://TU-API.onrender.com/api/docs/` → Swagger
- Login, reserva de hora y creación de profesional desde el frontend.

El frontend muestra un indicador real de conexión con la API (`API conectada` / `API sin conexión`) consultando `/api/health/` cada 30 segundos.

### Correos que envía la app

Todos tienen versión HTML y texto plano:

- **Confirmación de cita** al cliente al reservar.
- **Nueva cita** al profesional cuando le agendan una hora.
- **Cancelación** al cliente y al profesional cuando se cancela una cita.
- **Recordatorio** al cliente (manual, ver abajo).
- **Recuperación de contraseña** al usuario que la solicita.

Los avisos enviados se registran en `aviso_cita_enviado` para no duplicarse.

#### Por qué Brevo y no Gmail SMTP

Los servicios **Free de Render bloquean el tráfico SMTP saliente** en los puertos 25, 465 y 587. Por eso Gmail SMTP no puede conectar desde producción (el worker termina en timeout). La solución es enviar por **API HTTP sobre el puerto 443** con Brevo.

Configuración en Render → servicio `agendappvweb` → **Environment**:

```env
EMAIL_BACKEND=notificaciones.email_backend.BrevoEmailBackend
BREVO_API_KEY=<clave de Brevo>
DEFAULT_FROM_EMAIL=AgendApp <tu-correo-verificado@gmail.com>
```

Pasos para obtener la clave:

1. Crea una cuenta en <https://app.brevo.com> (plan Free: 300 correos/día).
2. Verifica el remitente en **Senders & IP → Senders**; Brevo enviará un correo de confirmación a esa dirección.
3. Ve a **SMTP & API → API Keys** y crea una clave.
4. Cópiala en `BREVO_API_KEY` en Render y en tu `backend/.env` local.

Para validar el envío sin crear una cita:

```bash
python manage.py probar_correo tu-correo@dominio.com
```

> En local, `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` imprime el correo en consola y no necesita clave.

### Plan gratuito y recordatorios

Los **Cron Jobs de Render requieren plan pagado**, por eso el Blueprint no los incluye. El comando busca citas que empiezan dentro de las próximas 24 horas (±15 minutos); si se ejecuta fuera de esa ventana, puede enviar 0 recordatorios.

Opciones para ejecutarlo:

- **Render Shell** del servicio backend:

  ```bash
  python manage.py enviar_recordatorios
  ```

- **En local contra la base de producción**, definiendo `DATABASE_URL` y las variables `EMAIL_*` (por ejemplo desde `backend/.env`):

  ```powershell
  python manage.py enviar_recordatorios
  ```

- **Flujo externo** (GitHub Actions, cron-job.org, etc.) que ejecute el comando con las variables de entorno como secretos.

## Reglas del negocio

- El almuerzo es un bloque **fijo de 12:00 a 13:00** y no admite reservas.
- El `id_cliente` de una reserva se obtiene siempre del JWT; el navegador no puede elegirlo.
- La sucursal se deduce del profesional cuando no se envía explícitamente.
- Se rechazan dos reservas activas del mismo profesional en el mismo intervalo.

## Seguridad

- Rota cualquier contraseña o cadena de conexión que se haya compartido por chat o correo.
- Usa una contraseña de aplicación de Gmail, no la contraseña normal de la cuenta.
- Mantén `DEBUG=False`, `USE_HTTPS=True` y una `SECRET_KEY` aleatoria en producción.
