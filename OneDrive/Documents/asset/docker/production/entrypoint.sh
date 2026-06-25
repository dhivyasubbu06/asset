#!/bin/bash

# Exit immediately if a command exits with a non-zero status
set -o errexit
# Pipeline returns exit code of last command to exit with non-zero
set -o pipefail
# Treat unset variables as an error
set -o nounset

# Function to check database connection
postgres_ready() {
python << END
import sys
import psycopg2
try:
    psycopg2.connect(
        dbname="${DB_NAME:-sams_db}",
        user="${DB_USER:-postgres}",
        password="${DB_PASSWORD:-postgres}",
        host="${DB_HOST:-db}",
        port="${DB_PORT:-5432}"
    )
except psycopg2.OperationalError as e:
    print(e)
    sys.exit(-1)
sys.exit(0)
END
}

until postgres_ready; do
  >&2 echo "PostgreSQL is unavailable - sleeping"
  sleep 1
done

>&2 echo "PostgreSQL is up - running migrations"
python manage.py migrate --noinput

>&2 echo "Collecting static files"
python manage.py collectstatic --noinput

>&2 echo "Starting Gunicorn server"
exec gunicorn config.wsgi:application --config config/gunicorn.conf.py
