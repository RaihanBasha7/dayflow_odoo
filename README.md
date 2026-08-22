# Dayflow - Human Resource Management System

Dayflow is an Odoo-integrated HRMS. Odoo 17 is the backend business system of
record; the current implementation contains only the backend foundation and
native authentication/authorization layer.

## Current scope

- Odoo 17 and PostgreSQL 15 development containers
- Custom `dayflow_hr` addon
- Native Odoo users, passwords, and sessions
- Native Employee versus HR/Admin access boundaries
- Focused Odoo authorization tests

Attendance, leave, payroll, frontend, and AI functionality are not included in
this branch.

## Prerequisites

- Git
- Docker with Docker Compose v2

## Start the development environment

Copy the environment template:

```bash
cp .env.example .env
```

The values in `.env.example` are local-development defaults. Change all
passwords for any shared or deployed environment.

Start PostgreSQL, initialize the configured `dayflow` database, and install the
addon:

```bash
docker compose up -d db
docker compose run --rm odoo --database=dayflow --init=dayflow_hr --without-demo=all --stop-after-init
docker compose up -d odoo
```

If `DB_NAME` is changed, replace `dayflow` in the initialization command with
that value. Odoo is then available at <http://localhost:8069> by default.

To stop the containers without deleting database or filestore data:

```bash
docker compose down
```

## Run authentication tests

Stop the long-running Odoo service before running database tests, then update
the addon with its test tag enabled:

```bash
docker compose stop odoo
docker compose run --rm odoo --database=dayflow --update=dayflow_hr --test-enable --test-tags=dayflow_auth --stop-after-init
docker compose up -d odoo
```

## Repository structure

```text
backend/
  addons/dayflow_hr/    Odoo foundation addon and tests
  config/odoo.conf      Non-secret Odoo development configuration
docs/
  api/                  Frontend/backend integration documentation
docker-compose.yml      Odoo and PostgreSQL development services
```

See [backend architecture](docs/backend-architecture.md) and
[authentication integration](docs/api/authentication.md) for security and
client integration details.

## Git workflow

All work belongs on `feature/*` branches and reaches `main` only through a
reviewed pull request. Do not commit directly to `main`.

Commit messages follow Conventional Commits, for example:

```text
feat(auth): add native Odoo authentication foundation
```

## License

MIT License - see [LICENSE](LICENSE).
