# Blanket Run

Full-stack humanitarian resource coordination platform with FastAPI backend and React frontend.

## Stack

- **Backend**: FastAPI, Python 3.14+, SQLAlchemy 2 async, Alembic, PostgreSQL, Cognito JWT
- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS, React Query, Zustand, Cognito (PKCE)
- **Local infrastructure**: Docker Compose (PostgreSQL + MinIO)
- **Optimization**: Google OR-Tools CP-SAT (integrated)
- **Test Results**: 168 backend unit tests, 72 frontend tests

## Quick Start

### Prerequisites

- Docker and Docker Compose (recommended)
- Python 3.14+ (for local backend development)
- Node.js 24+ (for local frontend development)

### Run with Docker Compose (Recommended)

```bash
# Start all services (database, MinIO, API)
docker compose up --build

# Services will be available at:
# Frontend: http://localhost:5173
# API root: http://localhost:8000/
# API docs: http://localhost:8000/docs
# Liveness: http://localhost:8000/api/v1/health/live
# Readiness: http://localhost:8000/api/v1/health/ready
# MinIO Console: http://localhost:9001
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
# Edit .env with your Cognito and database settings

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
npm install --legacy-peer-deps

# Copy environment file
cp .env.example .env.local
# Edit .env.local with your Cognito settings

# Start dev server
npm run dev
# Frontend runs on http://localhost:5173
```

### Run Frontend and Backend Together

**Option 1: Docker Compose (API + DB + MinIO) + Frontend Dev Server**
```bash
# Terminal 1: Start backend services
docker compose up -d db minio api

# Terminal 2: Start frontend
cd frontend
npm install --legacy-peer-deps
npm run dev
```

**Option 2: Everything Local**
```bash
# Terminal 1: Start PostgreSQL (Docker or local)
docker compose up -d db

# Terminal 2: Start backend
cd backend
pip install -e '.[dev]'
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Terminal 3: Start frontend
cd frontend
npm install --legacy-peer-deps
npm run dev
```

## Project Structure

```
blanket-run/
├── app/                          # Backend application (FastAPI)
│   ├── api/                      # API routes and dependencies
│   │   ├── dependencies.py       # Auth, DB, pagination dependencies
│   │   ├── exceptions.py         # Custom API exceptions
│   │   └── v1/                   # API v1 routes
│   │       ├── auth.py           # Authentication endpoints
│   │       └── health.py         # Health check endpoints
│   ├── auth/                     # Authentication models and service
│   │   ├── models.py             # User, Organization, Membership
│   │   └── service.py            # Cognito JWT validation
│   ├── core/                     # Configuration, database, logging
│   │   ├── config.py             # Pydantic settings
│   │   ├── database.py           # Async SQLAlchemy session
│   │   └── logging.py            # Structured logging
│   ├── allocations/              # Allocation lifecycle
│   │   ├── models.py             # Allocation, AllocationStatusHistory
│   │   ├── service.py            # Approve, reserve, fulfill, cancel, expire
│   │   ├── api.py                # Allocation API routes
│   │   └── scheduler.py          # APScheduler for expiration/staleness
│   ├── donations/                # Donation management
│   │   ├── models.py, api.py, service.py
│   ├── deliveries/               # Delivery management
│   │   ├── models.py, api.py, service.py
│   ├── inventory/                # Inventory management
│   │   ├── models.py, api.py, service.py
│   ├── optimization/             # OR-Tools CP-SAT optimizer
│   │   ├── api/runs.py           # Optimization run endpoints
│   │   ├── persistence/models.py # Optimization run DB models
│   │   ├── solver/               # Solver service
│   │   └── orchestration.py      # Run orchestration
│   ├── requests/                 # Shelter requests
│   │   ├── models.py, api.py, service.py
│   ├── storage/                  # File storage (S3/local)
│   │   ├── models.py, api.py, service.py
│   ├── volunteers/               # Volunteer management
│   │   ├── models.py, api.py, service.py
│   └── shared/                   # Shared domain contracts
│       └── contracts.py          # Auth dependencies, protocols
├── frontend/                     # Frontend application (React/Vite)
│   ├── src/
│   │   ├── App.tsx               # Main app with RouterProvider
│   │   ├── main.tsx              # Entry point
│   │   ├── index.css             # Tailwind styles
│   │   ├── app/                  # App shell (providers, routes)
│   │   ├── features/             # Feature-based modules
│   │   │   ├── auth/             # Cognito auth (login, callback, store)
│   │   │   ├── donor/            # Donor dashboard and donations
│   │   │   ├── collection-centre/ # Collection centre dashboard
│   │   │   ├── shelter/          # Shelter/NGO dashboard
│   │   │   ├── allocation/       # Allocation runs and plans
│   │   │   ├── volunteer/        # Volunteer dashboard and tasks
│   │   │   └── admin/            # Admin dashboard and management
│   │   ├── shared/               # Shared code
│   │   │   ├── api/              # Centralized API client and endpoints
│   │   │   ├── components/       # Reusable UI components
│   │   │   ├── constants/        # Enums and status colors
│   │   │   ├── hooks/            # React Query hooks
│   │   │   ├── types/            # TypeScript types matching backend
│   │   │   └── utils/            # Utility functions
│   │   ├── layouts/              # Layout components
│   │   └── tests/                # Test setup
│   ├── public/                   # Static assets
│   ├── package.json              # Dependencies and scripts
│   ├── vite.config.ts            # Vite configuration
│   ├── tsconfig.json             # TypeScript configuration
│   └── vitest.config.ts          # Test configuration
├── alembic/                      # Database migrations
│   ├── versions/
│   │   ├── 000_base_rudra_tables.py
│   │   ├── 95dc4c50b245_add_optimization_run_persistence_models.py
│   │   ├── 002_add_allocation_tables.py
│   │   └── 003_add_volunteer_delivery_tables.py
├── tests/                        # Backend tests
│   ├── unit/                     # Unit tests (168 passing)
│   └── integration/              # Integration tests (16, require PostgreSQL)
├── docs/
│   ├── integration/              # Integration documentation
│   │   ├── FRONTEND_INTEGRATION_INVENTORY.md
│   │   ├── BACKEND_FRONTEND_API_CONTRACT.md
│   │   ├── FRONTEND_INTEGRATION_REPORT.md
│   │   ├── FINAL_VERIFICATION_REPORT.md
│   │   ├── PRODUCTION_READINESS.md
│   │   └── CRITICAL_REMEDIATION_REPORT.md
│   ├── architecture-boundaries.md
│   ├── shared-domain-contracts.md
│   ├── frontend-integration.md
│   ├── backend.md
│   └── ...
├── docker-compose.yml            # Multi-service Docker Compose
├── Dockerfile                    # Backend Docker image
├── .env.example                  # Backend environment template
├── frontend/.env.example         # Frontend environment template
├── pyproject.toml                # Python project configuration
└── README.md                     # This file
```

## Environment Variables

### Backend (`.env.example`)

| Variable | Description | Default |
|----------|-------------|---------|
| `APP_ENV` | Environment (development/staging/production) | `development` |
| `DATABASE_URL` | PostgreSQL async connection URL | `postgresql+asyncpg://blanket:Abhinav%401210@localhost:5432/blanket_run` |
| `FRONTEND_ORIGIN` | Frontend origin for CORS | `http://localhost:5173` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `AWS_REGION` | AWS region (production) | - |
| `S3_BUCKET_NAME` | S3 bucket for object storage (production) | - |
| `COGNITO_USER_POOL_ID` | Cognito user pool ID (production) | - |
| `COGNITO_CLIENT_ID` | Cognito app client ID (production) | - |
| `SECRET_KEY` | Secret key for JWT (production) | - |

### Frontend (`frontend/.env.example`)

| Variable | Description | Default |
|----------|-------------|---------|
| `VITE_API_BASE_URL` | API base URL | `http://localhost:8000/api/v1` |
| `VITE_COGNITO_REGION` | Cognito region | `us-east-1` |
| `VITE_COGNITO_USER_POOL_ID` | Cognito User Pool ID | (required) |
| `VITE_COGNITO_APP_CLIENT_ID` | Cognito App Client ID | (required) |
| `VITE_COGNITO_AUTH_DOMAIN` | Cognito auth domain | (required) |
| `VITE_COGNITO_REDIRECT_URI` | Cognito callback URL | `http://localhost:5173/auth/callback` |
| `VITE_COGNITO_LOGOUT_URI` | Cognito logout URL | `http://localhost:5173` |

**Production Note**: In production (`APP_ENV=production`), all AWS and security variables are required. The application will fail to start with a clear error message if any are missing.

## Testing

### Backend Tests
```bash
cd backend

# Run all unit tests
pytest tests/ -m "not integration" -q

# Run with coverage
pytest tests/ -m "not integration" --cov=app --cov-report=term-missing

# Run specific test file
pytest tests/unit/allocations/test_allocation_service.py -v

# Run integration tests (requires PostgreSQL)
TEST_POSTGRES_AVAILABLE=1 pytest tests/integration/ -v
```

**Results**: 168 unit tests passing, 16 integration tests (require PostgreSQL)

### Frontend Tests
```bash
cd frontend

# Run all tests
npm run test

# Run type checking
npm run typecheck

# Run linting
npm run lint

# Build for production
npm run build
```

**Results**: 72 frontend tests passing, production build successful

## Database Migrations

```bash
cd backend

# Create new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback one migration
alembic downgrade -1

# Check migration status
alembic current
```

## Authentication (Cognito)

The application uses AWS Cognito for authentication with Authorization Code + PKCE flow.

### Local Development
For local development without Cognito, the backend accepts tokens via the `/auth/validate-token` endpoint and the frontend uses the Cognito hosted UI for authentication.

### Production
1. Provision a Cognito User Pool in AWS
2. Create an App Client without client secret
3. Configure callback URL: `https://your-domain.com/auth/callback`
4. Configure logout URL: `https://your-domain.com`
5. Set environment variables:
   - `COGNITO_USER_POOL_ID`
   - `COGNITO_CLIENT_ID`
   - `AWS_REGION`
   - Frontend: `VITE_COGNITO_USER_POOL_ID`, `VITE_COGNITO_APP_CLIENT_ID`, `VITE_COGNITO_AUTH_DOMAIN`

## API Endpoints

**Total**: 76 endpoints across 11 domains

| Domain | Endpoints | Examples |
|--------|-----------|----------|
| Auth | 4 | `GET /auth/me`, `POST /auth/validate-token` |
| Health | 3 | `GET /health/live`, `GET /health/ready` |
| Donations | 7 | `POST /donations`, `PATCH /donations/{id}/status` |
| Inventory | 11 | `GET /inventory/batches`, `POST /inventory/batches/{id}/reserve` |
| Requests | 11 | `POST /requests`, `GET /requests/{id}` |
| Optimization | 4 | `POST /optimization/runs`, `GET /optimization/runs/{id}/result` |
| Allocations | 14 | `POST /allocations/{id}/approve`, `POST /allocations/{id}/reserve` |
| Deliveries | 14 | `POST /deliveries/{id}/pickup`, `POST /deliveries/{id}/deliver` |
| Storage | 6 | `POST /storage/upload-url`, `GET /storage/{id}/download-url` |
| Volunteers | 10 | `POST /volunteers`, `GET /volunteers/eligible` |

See `docs/integration/BACKEND_FRONTEND_API_CONTRACT.md` for complete API documentation.

## Role-Based Access Control

| Role | Routes | Permissions |
|------|--------|-------------|
| Donor | `/donor/*` | Read own donations, create donations |
| Collection Centre Operator | `/collection-centre/*` | Receive/verify donations, manage inventory |
| Shelter Coordinator | `/shelter/*` | Create/view requests, view allocations |
| Volunteer | `/volunteer/*` | View/accept tasks, pickup/deliver items |
| Org Admin | `/admin/*` | Manage organization, members, locations |
| Platform Admin | `/admin/*` | Manage all organizations, audit logs |

## Documentation

- `docs/integration/FRONTEND_INTEGRATION_REPORT.md` - Full integration report
- `docs/integration/BACKEND_FRONTEND_API_CONTRACT.md` - API contract documentation
- `docs/integration/FRONTEND_INTEGRATION_INVENTORY.md` - Frontend file inventory
- `docs/integration/PRODUCTION_READINESS.md` - Production readiness checklist
- `docs/integration/CRITICAL_REMEDIATION_REPORT.md` - Production blockers
- `docs/architecture-boundaries.md` - Module ownership and safety invariants
- `docs/shared-domain-contracts.md` - Shared domain models

## Current Status

**Phase 0-5 Complete**: Core backend functionality implemented and tested.

**Frontend Integration Complete**: React frontend integrated with all 72 tests passing and successful production build.

**Remaining Production Blockers**:
- Cognito User Pool and App Client not configured
- S3 bucket not provisioned
- PostgreSQL not running locally for integration tests
- 7 frontend API calls lack corresponding backend endpoints

See `docs/integration/CRITICAL_REMEDIATION_REPORT.md` for details.

## Git Branches

- `master` - Stable production-ready code
- `integration/full-stack-frontend` - Full-stack integration (current work)
- `frontend` - Frontend branch (upstream)

**Do not merge integration/full-stack-frontend into master without explicit instruction.**

## License

Internal project - all rights reserved.
