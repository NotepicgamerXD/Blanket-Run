# Local Development Guide

This guide covers setting up and running Blanket Run locally for development.

## Prerequisites

- **Docker Desktop** (includes Docker Compose)
- **Python 3.11+** (for backend development outside Docker)
- **Node.js 20+** (for frontend development)
- **Git**

## Quick Start (Docker Compose)

The fastest way to get everything running:

```bash
# Clone and navigate
cd blanket-run

# Start all services
docker compose up --build

# Verify services
curl http://localhost:8000/api/v1/health/live   # {"status":"ok"}
curl http://localhost:8000/api/v1/health/ready  # {"status":"ready","database":"connected"}
```

Open http://localhost:5173 for the frontend.

## Backend Development (Outside Docker)

For faster iteration with hot reload:

### 1. Start Database Only

```bash
docker compose up -d db
```

### 2. Set Up Python Environment

```bash
cd backend

# Create virtual environment
python -m venv .venv

# Activate
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Windows CMD:
.venv\Scripts\activate.bat

# Install dependencies
pip install -e '.[dev]'
```

### 3. Configure Environment

```bash
cp .env.example .env
# Edit .env if needed (defaults work with Docker Compose db)
```

### 4. Run Migrations

```bash
alembic upgrade head
```

### 5. Start API Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API available at http://localhost:8000/docs

## Frontend Development

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
```

Frontend available at http://localhost:5173

The frontend proxies API calls to `http://localhost:8000/api/v1` via Vite config.

## Environment Configuration

### Backend (.env)

```bash
# Required
APP_ENV=development
DATABASE_URL=postgresql+asyncpg://blanket:blanket@localhost:5432/blanket_run
FRONTEND_ORIGIN=http://localhost:5173

# Optional (for AWS features locally)
# AWS_REGION=us-east-1
# AWS_ACCESS_KEY_ID=xxx
# AWS_SECRET_ACCESS_KEY=xxx
# S3_BUCKET_NAME=blanket-run-dev
```

### Frontend (.env.local)

```bash
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

## Database Management

### Connect to Database

```bash
# Via Docker
docker exec -it blanket-run-db psql -U blanket -d blanket_run

# Via psql (local)
psql postgresql://blanket:blanket@localhost:5432/blanket_run
```

### Common Commands

```sql
-- List tables
\dt

-- Describe table
\d table_name

-- Run query
SELECT * FROM table_name;
```

### Reset Database

```bash
# Stop and remove volumes
docker compose down -v

# Restart (creates fresh database)
docker compose up -d db
```

Then re-run migrations:
```bash
cd backend && alembic upgrade head
```

## Running Tests

### Backend Tests

```bash
cd backend

# All tests
pytest

# With coverage
pytest --cov=app --cov-report=term-missing

# Specific module
pytest tests/test_health.py -v

# Watch mode (requires pytest-watch)
ptw
```

### Frontend Tests

```bash
cd frontend
npm test
```

## Code Quality

### Backend

```bash
cd backend

# Format
ruff format .

# Lint
ruff check .

# Type check (if mypy configured)
mypy app
```

### Frontend

```bash
cd frontend

# Lint
npm run lint

# Format
npm run format

# Type check
npm run typecheck
```

## Adding Dependencies

### Backend

```bash
cd backend

# Production dependency
echo 'new-package>=1.0' >> pyproject.toml  # Or edit manually
pip install -e '.[dev]'

# Development dependency
pip install new-package
# Add to pyproject.toml [project.optional-dependencies.dev]
```

### Frontend

```bash
cd frontend
npm install new-package
# For dev dependencies:
npm install -D new-package
```

## Troubleshooting

### Port Conflicts

```bash
# Check what's using ports
lsof -i :5432  # Database
lsof -i :8000  # API
lsof -i :5173  # Frontend

# Kill process
kill -9 <PID>
```

### Database Connection Issues

1. Ensure database container is healthy:
   ```bash
   docker compose ps
   docker compose logs db
   ```

2. Check DATABASE_URL in .env matches Docker Compose:
   ```
   DATABASE_URL=postgresql+asyncpg://blanket:blanket@localhost:5432/blanket_run
   ```

3. For backend in Docker, use `db` hostname:
   ```
   DATABASE_URL=postgresql+asyncpg://blanket:blanket@db:5432/blanket_run
   ```

### Migration Issues

```bash
# Check current revision
alembic current

# Check history
alembic history

# Reset and reapply (destructive!)
alembic downgrade base
alembic upgrade head
```

### Frontend Build Issues

```bash
cd frontend
rm -rf node_modules package-lock.json
npm install
```

## IDE Setup

### VS Code Extensions (Recommended)

- Python / Pylance
- Ruff
- Docker
- REST Client
- ES7+ React/Redux/React-Native snippets
- Tailwind CSS IntelliSense

### Debug Configuration

Create `.vscode/launch.json`:

```json
{
  "configurations": [
    {
      "name": "FastAPI",
      "type": "python",
      "request": "launch",
      "module": "uvicorn",
      "args": ["app.main:app", "--reload", "--host", "0.0.0.0", "--port", "8000"],
      "cwd": "${workspaceFolder}/backend",
      "envFile": "${workspaceFolder}/backend/.env"
    }
  ]
}
```

## Useful Commands Reference

```bash
# Full restart
docker compose down -v && docker compose up --build

# View logs
docker compose logs -f api
docker compose logs -f db

# Execute in container
docker compose exec api bash
docker compose exec db psql -U blanket -d blanket_run

# Run migration in Docker
docker compose exec api alembic upgrade head

# Run tests in Docker
docker compose exec api pytest
```