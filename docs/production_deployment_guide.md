# SAMS Production Deployment Guide

This guide describes how to deploy the Smart Asset Management System (SAMS) to a production environment using Docker, Nginx, and Gunicorn.

---

## 1. System Architecture

In production, SAMS is deployed as a multi-container app managed by Docker Compose:

```
[ Client (Browser) ] 
       │ (Port 80/443 HTTPS)
       ▼
┌──────────────────────────────────────────────┐
│                  Nginx                       │
│  - Serves static/media directly from volume  │
│  - Proxies application requests to Gunicorn  │
└──────┬───────────────────────────────────────┘
       │ (Port 8000 Internal)
       ▼
┌──────────────────────────────────────────────┐
│              Gunicorn (Django)               │
│  - Runs python wsgi application worker pool   │
└──────┬───────────────────────────────────────┘
       │ (Port 5432 Internal)
       ▼
┌──────────────────────────────────────────────┐
│              PostgreSQL DB                   │
│  - Persistent data volume storage            │
└──────────────────────────────────────────────┘
```

---

## 2. Server Prerequisites

Provision a Linux VPS (Ubuntu 22.04 LTS or 24.04 LTS is recommended) and install:
1. **Docker**: `sudo apt install docker.io`
2. **Docker Compose**: `sudo apt install docker-compose-v2`
3. Make sure docker is active: `sudo systemctl enable --now docker`

---

## 3. Deployment Configuration

### A. Environment Configuration (`.env`)
Create a production environment file at `/opt/sams/.env`:

```env
# Django Production Config
DJANGO_SETTINGS_MODULE=config.settings.production
SECRET_KEY=generate-a-secure-random-64-character-string-here
DEBUG=False
ALLOWED_HOSTS=sams.yourdomain.com,server-ip-here

# Database Config
DB_NAME=sams_db
DB_USER=sams_admin
DB_PASSWORD=choose-a-strong-password-for-database
DB_HOST=db
DB_PORT=5432
```

> [!WARNING]
> Never use default passwords or enable `DEBUG=True` in a production environment. Make sure the `.env` file is protected with read-only permissions: `chmod 600 /opt/sams/.env`.

---

## 4. Launching the Application

### A. Clone and Prepare Directories
Clone the project repository to `/opt/sams` on the host:
```bash
git clone <repository_url> /opt/sams
cd /opt/sams
```

### B. Build and Start Container Services
Run the following command to build the Docker images and launch the services in detached background mode:
```bash
docker compose up -d --build
```
This automatically:
1. Waits for the PostgreSQL database port to accept connections.
2. Runs database migrations (`python manage.py migrate`).
3. Compresses and collects static files into the shared static volume.
4. Boots up Gunicorn to serve Django on port 8000.
5. Launches Nginx to bind to host port 80, serving static assets directly.

### C. Create a Superuser Account
Run this command on the running web container to create an admin account:
```bash
docker compose exec web python manage.py createsuperuser
```

---

## 5. SSL & HTTPS Setup (Let's Encrypt)

For production, all traffic should run over HTTPS (port 443). To configure SSL via Certbot:

1. Install Certbot on the host:
   ```bash
   sudo apt install certbot python3-certbot-nginx
   ```
2. Temporarily stop Nginx container if it binds to port 80/443, or use Certbot in webroot mode:
   ```bash
   sudo certbot certonly --standalone -d sams.yourdomain.com
   ```
3. Update `./docker/nginx/nginx.conf` on the host to listen on port 443 with SSL certificates:
   ```nginx
   server {
       listen 80;
       server_name sams.yourdomain.com;
       return 301 https://$host$request_uri;
   }

   server {
       listen 443 ssl;
       server_name sams.yourdomain.com;

       ssl_certificate /etc/letsencrypt/live/sams.yourdomain.com/fullchain.pem;
       ssl_certificate_key /etc/letsencrypt/live/sams.yourdomain.com/privkey.pem;

       # ... rest of location configs ...
   }
   ```
4. Map the SSL cert folders into the Nginx container in `docker-compose.yml`:
   ```yaml
   nginx:
     ...
     ports:
       - "80:80"
       - "443:443"
     volumes:
       - /etc/letsencrypt:/etc/letsencrypt:ro
       ...
   ```
5. Restart the containers:
   ```bash
   docker compose down && docker compose up -d
   ```

---

## 6. Maintenance & Diagnostics

### Viewing Container Logs
To inspect application logs:
```bash
docker compose logs -f web
```
For Nginx logs:
```bash
docker compose logs -f nginx
```

### Database Backups
Create a cron job on the host server to backup the database daily:
```bash
# Backup command
docker compose exec -t db pg_dump -U sams_admin sams_db > /opt/sams/backups/db_backup_$(date +%F).sql
```

### Releasing Application Updates
To pull updates and rebuild the containers without service interruption:
```bash
git pull origin main
docker compose up -d --build
```
This will rebuild the wheels, copy new code, migrate, collect static, and restart gunicorn workers gracefully.
