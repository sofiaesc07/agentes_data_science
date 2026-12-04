# Clarifica en OpenShift (opcional)

Es un extra para la demo: el camino principal sigue siendo `podman compose up --build` (o `docker compose`), y nada de
eso depende de esta carpeta. El chart construye la imagen dentro del clúster desde el `Containerfile` del repositorio
público, así que no hace falta subirla a un registro.

Requisitos: `oc` con la sesión iniciada en el proyecto (por ejemplo, la Developer Sandbox de Red Hat) y `helm`.

## Instalar o actualizar

Desde la raíz del repositorio:

1. El `.env` pasa al clúster como Secret; la clave del LLM nunca entra al chart. La Route es pública: antes de crearlo,
   ponga un `APP_ACCESS_CODE` en el `.env` para que no cualquiera con el enlace pueda usar la app (y su clave).

   ```powershell
   oc create secret generic clarifica-env --from-env-file=.env --dry-run=client -o yaml | oc apply -f -
   ```

2. Instalar la primera vez o actualizar el release `agente`, con el mismo comando:

   ```powershell
   helm upgrade --install agente deploy/openshift/clarifica
   ```

3. Seguir la construcción y abrir la dirección pública:

   ```powershell
   oc logs -f bc/agente
   ```

   ```powershell
   oc get route agente -o jsonpath='https://{.spec.host}'
   ```

Para desplegar cambios nuevos de la rama `develop`: `oc start-build agente --follow`. El Deployment se reinicia solo
con la imagen nueva. Si cambia el `.env`, se vuelve a correr el paso 1 y luego `oc rollout restart deployment/agente`.

## Qué crea

| Recurso | Para qué |
|---|---|
| ImageStream y BuildConfig | Construyen la imagen desde el `Containerfile`, con las imágenes base de `mirror.gcr.io` para evitar el límite de Docker Hub |
| Deployment | Un solo pod (SQLite), sin root, con el UID que asigna OpenShift |
| PersistentVolumeClaim | La base SQLite. Se conserva aunque se desinstale el release |
| Service y Route | La dirección pública con HTTPS |

## Límites de la Developer Sandbox

La cuenta dura 30 días y OpenShift borra los pods que llevan 12 horas corriendo; el Deployment crea uno nuevo y los
datos siguen en el volumen. Conviene levantarla poco antes de la demo.

## Quitarla

```powershell
helm uninstall agente
```

El volumen y el Secret quedan; se borran con `oc delete pvc agente-data` y `oc delete secret clarifica-env`.
