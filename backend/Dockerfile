FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY pyproject.toml ./
COPY dronedash ./dronedash
RUN pip install .

RUN useradd --create-home dronedash && mkdir -p /data && chown dronedash /data
USER dronedash
