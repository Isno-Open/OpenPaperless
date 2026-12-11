# Image officielle de Playwright : Python et Chromium avec toutes ses dépendances système.
# Sa version suit celle de la bibliothèque playwright du pyproject.
FROM mcr.microsoft.com/playwright/python:v1.65.3-noble

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir --break-system-packages .

VOLUME /data
ENV OPENPAPERLESS_DATA=/data
ENTRYPOINT ["openpaperless"]
