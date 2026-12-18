# Blanket Run

Greenfield foundation for the Blanket Run humanitarian resource coordination platform.

## Stack

- **Backend**: FastAPI, Python 3.11+, SQLAlchemy 2 async, Alembic, PostgreSQL
- **Frontend**: React, TypeScript, Vite
- **Local infrastructure**: Docker Compose
- **Optimization (next phase)**: Google OR-Tools CP-SAT

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.11+ (for local backend development)
- Node.js 20+ (for local frontend development)

### Run with Docker Compose (Recommended)

```bash
# Start all services
docker compose up --build

# Services will be available at:
# Frontend: http://localhost:5173
# API root: http://localhost:8000/
# API docs: http://localhost:8000/docs
# Liveness: http://localhost:8000/api/v1/health/live
# Readiness: http://localhost:8000/api/v1/health/ready
```

### Run Backend Locally (Outside Docker)

```bash
cd backend

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -e '.[dev]'

# Copy environment file
cp .env.example .env

# Run database (Docker only)
docker compose up -d db

# Run migrations
alembic upgrade head

# Start API server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Run Frontend Locally

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
```

## Project Structure

```
blanket-run/
├── backend/
│   ├── app/
│   │   ├── core/           # Configuration, database, logging
│   │   ├── api/            # API routes and dependencies
│   │   ├── optimization/   # OR-Tools CP-SAT optimizer (read-only)
│   │   ├── allocations/    # Approval, reservation, inventory
│   │   ├── volunteers/     # Volunteer eligibility and tasks
│   │   ├── deliveries/     # Pickup, transit, delivery workflows
│   │   ├── audit/          # Append-only event logging
│   │   ├── analytics/      # Organization-scoped reporting
│   │   ├── storage/        # S3/local storage adapters
│   │   └── shared/         # Shared domain contracts (Rudra-owned)
│   ├── tests/              # Unit and integration tests
│   ├── alembic/            # Database migrations
│   ├── pyproject.toml      # Python dependencies
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.ts
├── docker-compose.yml
├── docs/
│   ├── architecture-boundaries.md
│   └── shared-domain-contracts.md
└── README.md
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `APP_ENV` | Environment (development/staging/production) | `development` |
| `DATABASE_URL` | PostgreSQL async connection URL | `postgresql+asyncpg://blanket:blanket@localhost:5432/blanket_run` |
| `FRONTEND_ORIGIN` | Frontend origin for CORS | `http://localhost:5173` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `AWS_REGION` | AWS region (production) | - |
| `S3_BUCKET_NAME` | S3 bucket for object storage (production) | - |
| `COGNITO_USER_POOL_ID` | Cognito user pool ID (production) | - |
| `COGNITO_CLIENT_ID` | Cognito app client ID (production) | - |
| `SECRET_KEY` | Secret key for JWT (production) | - |

**Production Note**: In production (`APP_ENV=production`), all AWS and security variables are required. The application will fail to start with a clear error message if any are missing.

## Testing

```bash
cd backend

# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=term-missing

# Run specific test file
pytest tests/test_health.py -v
```

## Database Migrations

```bash
cd backend

# Create new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback one migration
alembic downgrade -1
```

## Architecture Boundaries

See [docs/architecture-boundaries.md](docs/architecture-boundaries.md) for module ownership and safety invariants.

## Shared Domain Contracts

See [docs/shared-domain-contracts.md](docs/shared-domain-contracts.md) for models requiring team agreement.

## Current Status

This is the **foundation milestone** (Phase 0). The following are intentionally not yet implemented:

- Shared business-domain models (User, Organization, Inventory, Request, etc.)
- Authentication provider integration (AWS Cognito)
- Inventory workflow
- Optimizer (OR-Tools CP-SAT)
- AWS infrastructure (CDK/Terraform)
- Production deployment

These are sequenced after shared API/model contracts and security decisions with the team.

## Team Ownership

| Module | Owner |
|--------|-------|
| Authentication, Organizations, Users, Shared Platform APIs | Rudra |
| Dashboard/Frontend, AI-Chat UI | Abhinav |
| Optimization, Allocations, Volunteers, Deliveries, Audit, Analytics, AWS Infrastructure | You (Backend/Infra) |

## License

Internal project - all rights reserved.