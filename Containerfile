# OpenShift puede cambiarlas por un espejo (deploy/openshift): Docker Hub limita las descargas anónimas.
ARG NODE_IMAGE=docker.io/library/node:22-alpine
ARG PYTHON_IMAGE=docker.io/library/python:3.12-slim

# ---------- 1) Compilar el frontend (React + Vite) ----------
FROM ${NODE_IMAGE} AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---------- 2) Backend FastAPI que sirve API + interfaz ----------
FROM ${PYTHON_IMAGE} AS app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    DATABASE_URL=sqlite:////app/data/app.db PORT=8000
WORKDIR /app
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY src/ ./src/
COPY templates/ ./templates/
COPY data_samples/ ./data_samples/
COPY scripts/ ./scripts/
COPY --from=web /web/dist ./frontend/dist
# OpenShift corre con un UID al azar del grupo 0: los datos son del grupo 0 con los mismos permisos del dueño.
RUN useradd --create-home --uid 1000 --gid 0 clarifica \
    && mkdir -p /app/data && chgrp -R 0 /app/data && chmod -R g=u /app/data
USER 1000
VOLUME ["/app/data"]
EXPOSE 8000
CMD ["sh", "-c", "uvicorn src.api.main:app --host 0.0.0.0 --port ${PORT}"]
