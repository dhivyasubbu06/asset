# Stage 1: Build dependency wheels
FROM python:3.13-slim-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /usr/src/app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY ./requirements/ /usr/src/app/requirements/

# Build wheels for production requirements
RUN pip install --no-cache-dir --upgrade pip \
    && pip wheel --no-cache-dir --wheel-dir /usr/src/app/wheels -r requirements/production.txt

# Stage 2: Final runner stage
FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PATH="/home/django-user/.local/bin:${PATH}"

WORKDIR /code

# Install runtime dependencies (libpq5 for postgres client libraries, postgresql-client for pg_isready)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    postgresql-client \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Create a non-privileged system user and group
RUN groupadd -r django-user && useradd -r -g django-user -d /home/django-user -m django-user

# Copy and install pre-built dependency wheels from builder stage
COPY --from=builder /usr/src/app/wheels /wheels
COPY --from=builder /usr/src/app/requirements /code/requirements
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir --no-index --find-links=/wheels -r /code/requirements/production.txt \
    && rm -rf /wheels

# Copy application files
COPY --chown=django-user:django-user . /code/

# Create folders for static and media files and assign ownership to the non-root user
RUN mkdir -p /code/staticfiles /code/media \
    && chown -R django-user:django-user /code/staticfiles /code/media

# Change ownership of production script directories
RUN mkdir -p /code/docker/production \
    && chown -R django-user:django-user /code/docker

# Copy entrypoint script and make it executable
COPY --chown=django-user:django-user ./docker/production/entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//g' /entrypoint.sh \
    && chmod +x /entrypoint.sh

# Switch to the non-root user
USER django-user

EXPOSE 8000

ENTRYPOINT ["/entrypoint.sh"]
