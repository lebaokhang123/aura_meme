<p align="center">
  <img src="frontend/public/assets/brand/symbol-dark-2048.png" alt="AuraMeme" width="100" />
</p>
<h1 align="center">AuraMeme</h1>
<p align="center"><em>Meme. Connect. Elevate.</em></p>
<p align="center">An open-source social platform for memes, community and personal progression.</p>
<p align="center">
  <a href="https://github.com/lebaokhang123/aura_meme/actions"><img src="https://img.shields.io/github/actions/workflow/status/lebaokhang123/aura_meme/ci.yml?branch=main&amp;style=flat-square&amp;label=CI" alt="CI" /></a>
  <a href="https://github.com/lebaokhang123/aura_meme/releases"><img src="https://img.shields.io/github/v/release/lebaokhang123/aura_meme?style=flat-square&amp;color=8b5cf6" alt="Release" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-8b5cf6?style=flat-square" alt="MIT License" /></a>
</p>
<p align="center"><strong>English</strong> · <a href="README.vi.md">Tiếng Việt</a></p>
<p align="center"><img src="docs/showcase/hero.webp" alt="AuraMeme product showcase — Home, Vault, Explore and mobile profile" width="100%" /></p>

---

## Overview

**AuraMeme** brings social blogging, meme culture and gamified identity together. Discover content, connect with others and customize your profile through Aura and the Vault.

| Social & community | Aura & progression |
| --- | --- |
| Home feed, Explore, search and bookmarks | Daily check-in, EXP and 100 levels |
| Posts, threaded comments and meme reactions | Ten realms and collectible rarity tiers D–S |
| Profiles, follows and notifications | Vault, inventory and profile customization |
| Account security and admin moderation | Aura Plus and Aura Prime (sandbox payments) |

### Built with

<p>
  <img src="https://img.shields.io/badge/React-20232A?style=flat-square&amp;logo=react" alt="React" />
  <img src="https://img.shields.io/badge/Vite-20232A?style=flat-square&amp;logo=vite" alt="Vite" />
  <img src="https://img.shields.io/badge/FastAPI-20232A?style=flat-square&amp;logo=fastapi" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-20232A?style=flat-square&amp;logo=postgresql" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/SQLAlchemy-20232A?style=flat-square&amp;logo=sqlalchemy" alt="SQLAlchemy" />
  <img src="https://img.shields.io/badge/Alembic-20232A?style=flat-square&amp;logo=alembic" alt="Alembic" />
  <img src="https://img.shields.io/badge/Pytest-20232A?style=flat-square&amp;logo=pytest" alt="Pytest" />
  <img src="https://img.shields.io/badge/Playwright-20232A?style=flat-square&amp;logo=playwright" alt="Playwright" />
  <img src="https://img.shields.io/badge/GitHub%20Actions-20232A?style=flat-square&amp;logo=githubactions" alt="GitHub%20Actions" />
</p>

React + Vite frontend, FastAPI REST API and PostgreSQL database. Session-based authentication, CSRF protection, role-based authorization and automated regression tests support the application.

[Architecture](docs/architecture/04-architecture-decisions.md) · [Database](docs/design/03-database-design.md) · [API](docs/api/05-api-design.md) · [OpenAPI](docs/api/05-openapi.yaml)

## Team

| Developer | Role |
| --- | --- |
| [Lê Bảo Khang](https://github.com/lebaokhang123) | Team Lead / System Development |
| [Phan Trung Kiên](https://github.com/phTrKi3n) | Team Member / System Development |

## Release and deployment

[**Live Demo**](https://aurameme-showcase-v110.eastasia.cloudapp.azure.com) · On demand. The website can be offline while the VM is deallocated. [Azure deployment guide](docs/docker-azure.md)

v1.1.0 adds a reproducible Docker stack and an isolated HTTPS production lab. The website is available for local or private Homelab use. See the [release notes, architecture and recovery procedure](docs/releases/v1.1.0.md) and the [GitHub Releases page](https://github.com/lebaokhang123/aura_meme/releases) for published versions.

## Getting Started

To run the isolated local stack with Docker Desktop or Docker Engine, follow the [Docker Compose quick start](docs/docker-local.md).
The [monitoring overlay](docs/monitoring.md) provisions loopback dashboards and local alert rules.
For HTTPS, separate database roles and runtime secrets, see the [production readiness guide](docs/docker-production.md).

### Native development setup

**Requirements:** Node.js 22.12+ · Python 3.12+ · PostgreSQL 15+. The commands below use Windows PowerShell and a local PostgreSQL instance.

### 1. Get the source

```powershell
git clone https://github.com/lebaokhang123/aura_meme.git
cd aura_meme
```

Alternatively, extract a published source archive from [Releases](https://github.com/lebaokhang123/aura_meme/releases). The archives omit the development launchers; the manual steps below do not require them.

### 2. Prepare PostgreSQL

Create a local database named `aurameme_qa` and a dedicated PostgreSQL login role with a password and permission to create objects in its public schema. Use a fresh database, not an existing demo or production database.

### 3. Install and start the backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-ci.txt
.\.venv\Scripts\python.exe -m pip install -e . --no-deps

$env:DATABASE_URL = "postgresql+psycopg://YOUR_USER:YOUR_PASSWORD@127.0.0.1:5432/aurameme_qa"
$env:AUTH_SIGNING_KEY = (.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))")
$env:AUTH_ENVIRONMENT = "development"
$env:AUTH_ALLOWED_ORIGINS = '["http://127.0.0.1:5173","http://localhost:5173"]'
$env:EMAIL_MODE = "disabled"
$env:EMAIL_VERIFICATION_REQUIRED = "false"

.\.venv\Scripts\alembic.exe -x target=qa upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Replace the database credentials; URL-encode reserved characters. These settings are for local development only. Keep secrets private; see [`backend/.env.example`](backend/.env.example). The explicit `qa` target is required for this runtime setup.

### 4. Start the frontend

Open a second PowerShell terminal at the project root:

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Backend health: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health).

> [!NOTE]
> A fresh database starts without the private demo catalog, posts, categories or administrator accounts. Guest browsing and local registration/login are available; full Aura and Vault behavior requires approved catalog and policy provisioning. The Rank page is still an MVP placeholder. Google sign-in, SMTP and external payment integrations require separate configuration.

### Verification

From `frontend/`, run `npm run build` and `node --test tests/*.test.mjs`. From `backend/`, with its virtual environment, run `pytest -m "not integration" -q`. Database integration tests require a separate, disposable test database; never point them at demo or production data.

## Acknowledgements & License

Thank you to our lecturers, technical mentors, friends and everyone who contributed feedback throughout the project. AuraMeme began as a university Web Programming project and aims to grow through open-source collaboration.

Project-authored source code is licensed under the [MIT License](LICENSE). Third-party media, trademarks and assets have separate rights and are not automatically covered by MIT. See [asset sources](frontend/ASSET_SOURCES.md) and [third-party notices](frontend/public/third-party-notices.txt).

<p align="center"><sub>Copyright (c) 2026 lebaokhang123</sub></p>
