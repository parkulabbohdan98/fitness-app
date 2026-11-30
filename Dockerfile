# Один образ: зібраний фронт + FastAPI-бекенд + core/ + модель MediaPipe.
# Збірка: docker compose --profile prod build

# ---------- 1. Фронт ----------
FROM node:22.12-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ARG VITE_POSE_MODEL=full
ENV VITE_POSE_MODEL=$VITE_POSE_MODEL
RUN npm run build

# ---------- 2. Бекенд ----------
FROM python:3.14-slim AS app

# OpenCV і MediaPipe потребують libGL / glib; MediaPipe Tasks ще й libEGL / libGLES (без них
# PoseLandmarker падає з "libEGL.so.1: cannot open shared object file"); ffmpeg — для H.264 у рендері
# відео (4.3); DejaVu — шрифт з кирилицею для підписів помилок на відео
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libegl1 libgles2 libglib2.0-0 ffmpeg curl \
       fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STORAGE_DIR=/data/storage \
    FRONTEND_DIST=/app/frontend/dist

WORKDIR /app
COPY requirements.txt ./requirements.txt
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install -r requirements.txt -r backend/requirements.txt

# Модель у git не зберігається — качаємо під час збірки
ARG POSE_MODEL_URL=https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task
RUN mkdir -p models && curl -fsSL "$POSE_MODEL_URL" -o models/pose_landmarker_full.task

COPY core/ ./core/
COPY backend/ ./backend/
# Промпти LLM-критика й плану (core/critic.py, core/planner.py читають їх з диска)
COPY prompts/ ./prompts/
COPY --from=frontend /frontend/dist ./frontend/dist
COPY deploy/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh \
    && useradd --create-home --uid 1000 app \
    && mkdir -p /data/storage && chown -R app:app /data
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD curl -fs "http://localhost:${PORT:-8000}/api/health" || exit 1
ENTRYPOINT ["/entrypoint.sh"]
