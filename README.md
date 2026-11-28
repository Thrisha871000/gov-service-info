# Seva Info: Government Service Availability System

![CI](https://github.com/Thrisha871000/gov-service-info/actions/workflows/ci.yml/badge.svg)

A web application that helps citizens find which government department handles a service, what documents to bring, and whether the service is working today. Authorised staff keep the information current. Information that nobody has confirmed recently is clearly marked as unconfirmed, instead of being shown as "open".

> **Status: early development.** All data in this project is sample data. It is not an official government website.

## Planned features

- Citizen portal: search services, see department, hours, documents, notices and status
- Staff dashboard: confirm status, report temporary interruptions, publish notices with expiry
- Admin area: manage departments, services and staff accounts
- Honest availability: status is computed from the schedule, interruptions and the last staff confirmation
- Audit log of every change, Kannada and English

## Tech stack

Python 3.13, FastAPI, SQLAlchemy 2.0, Alembic, MySQL 9.7, Docker, pytest, Ruff, GitHub Actions, uv

## Run it locally

You need Git, Docker and uv.

1. Clone the repository and open the folder.
2. Copy `.env.example` to `.env` and choose your own passwords.
3. Start the database: `docker compose up -d`
4. Install packages: `uv sync`
5. Start the API: `uv run fastapi dev app/main.py`
6. Open http://127.0.0.1:8000/docs

## Run the checks

    uv run ruff check .
    uv run pytest -q

## Roadmap

- [x] Project setup, MySQL in Docker, health checks, tests, CI
- [ ] Database model and migrations
- [ ] Status engine
- [ ] Public API and citizen pages
- [ ] Staff login and dashboard
- [ ] Admin area
- [ ] Kannada, analytics, deployment
