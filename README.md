# Dayflow – Human Resource Management System

A modern, scalable HRMS built for production-oriented hackathon development.

## Tech Stack

- **Backend**: Odoo 17 (Python)
- **Frontend**: React + TypeScript (Vite)
- **Database**: PostgreSQL
- **Containerization**: Docker + Docker Compose

## Project Structure

```
dayflow_odoo/
├── backend/          # Odoo modules & customizations
├── frontend/         # React/TypeScript web client
├── docs/             # Architecture, API, and setup docs
├── tests/            # Unit, integration, and e2e tests
├── .github/          # CI/CD workflows
├── docker-compose.yml
├── .gitignore
├── README.md
├── LICENSE
└── .env.example
```

## Getting Started

```bash
# Copy environment template
cp .env.example .env

# Start all services
docker-compose up -d

# Access points:
# - Frontend: http://localhost:5173
# - Backend (Odoo): http://localhost:8069
# - Database: localhost:5432
```

## Git Workflow

### Branch Strategy

- **`main`** – Single stable branch, always submission-ready
- **`feature/*`** – Temporary branches for all work (features, fixes, refactors)

### Process

```text
feature/* → test locally → commit → push → PR → review → merge → main
```

### Rules

1. **Never commit directly to `main`**
2. Create a `feature/<short-description>` branch for every task
3. Write tests for new functionality
4. Run linting and tests before pushing
5. Open a Pull Request for review
6. Require at least one approval before merge
7. Squash and merge to keep history clean
8. Delete feature branch after merge

### Commit Messages

Follow Conventional Commits:

```
feat: add employee onboarding module
fix: resolve leave balance calculation
docs: update API reference
test: add unit tests for payroll
refactor: simplify attendance service
chore: update dependencies
```

### Example Workflow

```bash
# Start new work
git checkout main
git pull origin main
git checkout -b feature/employee-onboarding

# Develop, test, commit
git add .
git commit -m "feat: add employee onboarding wizard"

# Push and create PR
git push origin feature/employee-onboarding
# Open PR on GitHub → review → squash merge → delete branch
```

## License

MIT License – see [LICENSE](LICENSE) for details.