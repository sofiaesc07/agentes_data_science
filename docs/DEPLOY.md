# Publicar Clarifica (opciones gratuitas)

La imagen (`Containerfile`) sirve la API y la interfaz en un solo proceso (`PORT` configurable). Para publicarla hacen falta:

1. **Base persistente**: en la mayoría de servicios gratuitos el disco se borra al reiniciar, así que SQLite no sirve.
   Cree una base Postgres gratuita (por ejemplo, Neon o Supabase) y defina `DATABASE_URL=postgresql://…`. La app
   detecta el driver y crea las tablas al arrancar.
2. **Código de acceso**: `APP_ACCESS_CODE=<algo largo>`, para que no cualquiera con el enlace pueda entrar.
3. **Google Calendar**: modo `service_account`, con el JSON en la variable secreta `GOOGLE_SERVICE_ACCOUNT_JSON`.

## Ejemplo: Render (web service desde el Containerfile)

1. Suba el repositorio a GitHub.
2. En Render, cree un *New → Web Service*, conecte el repo y elija runtime **Docker** y, en *Dockerfile Path*, escriba `./Containerfile`.
3. Variables de entorno: `DATABASE_URL`, `APP_ACCESS_CODE`, `GOOGLE_CALENDAR_ENABLED=true`,
   `GOOGLE_AUTH_MODE=service_account`, `GOOGLE_CALENDAR_ID`, `GOOGLE_SERVICE_ACCOUNT_JSON` y, si quiere,
   `DISPLAY_TZ=America/Guatemala`.
4. Health check: `/api/health`.

Las condiciones de los planes gratuitos cambian: verifíquelas en la página de cada proveedor antes de decidir. Por
ejemplo, algunos «duermen» la app tras un periodo sin uso y tardan en despertar.

## Lo que esta configuración no incluye

- Cuentas de usuario con contraseña o SSO. El código de acceso es compartido; el nombre del perfil sirve para
  trazabilidad, no como identidad verificada. Ver [ROADMAP.md](../ROADMAP.md).
- Copias de seguridad automáticas (dependen del proveedor de Postgres).
