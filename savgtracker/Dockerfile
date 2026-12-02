FROM postgres:18-alpine

ARG BUILD_ARCH=amd64
ARG BUILD_VERSION=0.1.0

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PGDATA=/data/postgres \
    SAVGTRACKER_APP_VERSION="${BUILD_VERSION}" \
    PATH="/opt/venv/bin:$PATH"

RUN apk add --no-cache \
      python3 \
      py3-pip \
      py3-virtualenv \
      build-base \
      python3-dev \
      libffi-dev \
      openssl-dev \
      tzdata \
      curl \
    && python3 -m venv /opt/venv

WORKDIR /opt/savgtracker

COPY backend/pyproject.toml ./pyproject.toml
COPY backend/app ./app
COPY backend/alembic ./alembic
COPY backend/alembic.ini ./alembic.ini
COPY database/ /opt/database/
COPY savgtracker/run.sh /run.sh

RUN pip install --no-cache-dir . \
    && chmod 0755 /run.sh \
    && mkdir -p /data

EXPOSE 8000

LABEL \
    io.hass.type="app" \
    io.hass.arch="${BUILD_ARCH}" \
    io.hass.version="${BUILD_VERSION}" \
    org.opencontainers.image.title="SAVG Tracker" \
    org.opencontainers.image.source="https://github.com/cdmn1/savgtracker-ha"

CMD ["/run.sh"]
