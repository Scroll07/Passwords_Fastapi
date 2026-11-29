# Password Manager Backend

Backend API and Web server for a client-server password manager built with FastAPI.
Provides user authentication, JWT access/refresh tokens, role-based access control, and zero-knowledge encrypted vaults.

## Features
- User registration, login, and account password management
- JWT authentication (Bearer/Refresh headers for CLI, `HttpOnly`/`Secure` cookies for Web)
- **Vaults**: create, rename, delete, pin/unpin, unlock with master password
- **Encrypted password entries**: add, get, update, delete entries inside vaults (AES Fernet, DEK encrypted with master password)
- Role-based access (`user` / `admin`)
- Prometheus-compatible `/metrics` endpoint (admin-only) and `/health` check
- PostgreSQL database with async SQLAlchemy 2.0 and Alembic migrations
- Reverse proxy with HTTPS (Nginx) and Docker Compose setup
- Telegram bot integration (work in progress)
- Automated test suite with `pytest`

## Tech Stack
- **Backend:** Python, FastAPI, SQLAlchemy 2.0 (async), Alembic, cryptography
- **Database:** PostgreSQL
- **Frontend:** React, Vite
- **Infrastructure:** Docker, Docker Compose, Nginx
- **Testing:** pytest

## Quick Start

1. **Configure environment variables:**
   ```bash
   cp .example-env .env
   ```

2. **Generate local SSL certificates (via `mkcert`):**
   ```bash
   mkdir -p nginx/ssl
   mkcert -key-file nginx/ssl/localhost+2-key.pem -cert-file nginx/ssl/localhost+2.pem localhost 127.0.0.1 ::1
   ```

3. **Run services with Docker Compose:**
   ```bash
   docker compose up --build -d
   ```

## Environment Variables
```bash
# API & DB
DB_HOST=db
DB_PORT=5432
DB_NAME=app_db
DB_USER=app_user
DB_PASSWORD=secret

# JWT
SECRET_TOKEN_KEY=SECRET_TOKEN_KEY

# App mode & admin credentials
APP_MODE=development
ADMIN_USERNAME=admin
ADMIN_PASSWORD=admin

# Bot (optional)
BOT_TOKEN=TOKEN

# Nginx (optional)
SERVER_NAME=localhost
PROXY_PASS=http://api:8000
```

## Documentation
- [Architecture & Project Structure](docs/architecture.md)
- [API & Web Routes](docs/routes.md)
- [Testing](docs/testing.md)