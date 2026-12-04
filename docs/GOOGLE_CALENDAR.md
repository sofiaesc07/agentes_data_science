# Conectar Google Calendar

Clarifica publica en Google Calendar los recordatorios que una persona aprobó. Tiene dos modos:

| Modo | Cuándo | Login |
|---|---|---|
| **service_account** (recomendado) | Contenedor, servidor o app publicada | Ninguno: una «cuenta de servicio» escribe en un calendario que usted le comparte |
| oauth | Uso local en su computadora | Usted autoriza con su cuenta en el navegador |

Estado de verificación: la lógica está probada con un simulador de la API (`tests/test_google_calendar_mock.py`) y con
una credencial real de prueba hasta el punto de red. La conexión con su cuenta debe verificarla usted siguiendo estos
pasos (unos 10 minutos).

## Modo cuenta de servicio (paso a paso)

1. **Proyecto y API**: entre a https://console.cloud.google.com, cree un proyecto (por ejemplo, «clarifica») y en
   *APIs y servicios → Biblioteca* habilite **Google Calendar API**.
2. **Cuenta de servicio**: en *IAM y administración → Cuentas de servicio → Crear cuenta de servicio*, póngale un
   nombre (no necesita roles). Entre a la cuenta → pestaña *Claves* → *Agregar clave → Crear clave nueva → JSON*. Se
   descarga un archivo `.json`: **es una contraseña, no lo suba a GitHub**.
3. **Calendario compartido**: en https://calendar.google.com cree un calendario nuevo (por ejemplo, «Clarifica ·
   Seguimiento»). En su *Configuración y uso compartido → Compartir con determinadas personas*, agregue el correo de la
   cuenta de servicio (termina en `@…iam.gserviceaccount.com`) con permiso **«Hacer cambios en eventos»**.
4. **ID del calendario**: en esa misma configuración, sección *Integrar el calendario*, copie el **ID del calendario**
   (`…@group.calendar.google.com`).
5. **Configurar Clarifica** (`.env`):
   ```
   GOOGLE_CALENDAR_ENABLED=true
   GOOGLE_AUTH_MODE=service_account
   GOOGLE_CALENDAR_ID=xxxxxxxx@group.calendar.google.com
   GOOGLE_SERVICE_ACCOUNT_FILE=C:\Users\USUARIO\.clarifica\google-service-account.json
   ```
   - **Contenedores**: copie el JSON como `secrets/google-service-account.json`; el `compose.yaml` ya lo monta.
   - **Nube** (Render u otro): pegue el contenido del JSON en la variable secreta `GOOGLE_SERVICE_ACCOUNT_JSON`.
6. Reinicie la app y abra **Calendario**: debe decir «Conectado». Apruebe los pendientes de un proyecto: los
   recordatorios se publican solos. El botón **Sincronizar ahora** reintenta cuando hubo errores.

> Si usa una cuenta institucional o corporativa, es posible que no permita compartir con cuentas externas. En ese caso
> use una cuenta Gmail personal o del proyecto.

## Qué se sincroniza

| Acción en Clarifica | En Google |
|---|---|
| Aprobar pendientes (Agente 4) | Crea un evento por recordatorio (ID determinista: no hay duplicados) |
| Reprogramar un recordatorio | Retira el anterior y crea el nuevo |
| Registrar la respuesta / completar o cancelar | Retira el recordatorio |
| Error 401/403 | Estado «sin permiso»: el calendario no está compartido con la cuenta de servicio |
| Error de red o 429 | Queda «pendiente/error»: reintente con «Sincronizar ahora» |

Un evento solo se marca «sincronizado» cuando Google responde con su ID. Los cambios hechos en Google **no** se
devuelven a Clarifica: el estado de una tarea solo lo cambia una persona dentro de la app.

## Modo OAuth (uso local)

Cree un cliente OAuth de tipo **App de escritorio** en la consola, guarde el JSON como
`GOOGLE_CREDENTIALS_FILE` (fuera del repo) y defina `GOOGLE_AUTH_MODE=oauth`. La primera conexión abre el navegador
para autorizar y el token queda en `GOOGLE_TOKEN_FILE`. Este modo no funciona dentro de un contenedor ni en un servidor.
