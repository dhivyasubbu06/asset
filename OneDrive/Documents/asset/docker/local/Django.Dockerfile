FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /code

# Install system dependencies (build essentials, postgres client)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    postgresql-client \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY ./requirements/ /code/requirements/
RUN pip install --no-cache-dir -r /code/requirements/local.txt

# Copy entrypoint script
COPY ./docker/local/entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//g' /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Copy application code
COPY . /code/

ENTRYPOINT ["/entrypoint.sh"]
