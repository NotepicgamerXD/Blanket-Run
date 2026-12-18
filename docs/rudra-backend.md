# Blanket Run — Backend Architecture & API Documentation

> **Owner:** RUDRA (Backend Foundation & Resource Management)
> **Version:** 1.0
> **Date:** December 2026

---

## Table of Contents
1. [Architecture Overview](#architecture-overview)
2. [Technology Stack](#technology-stack)
3. [Project Structure](#project-structure)
4. [Configuration](#configuration)
5. [Database Schema](#database-schema)
6. [API Endpoints](#api-endpoints)
7. [Authentication & Authorization](#authentication--authorization)
8. [Running Locally](#running-locally)
9. [Testing](#testing)
10. [Deployment Notes](#deployment-notes)

---

## Architecture Overview

The Blanket Run backend is a **modular monolith** built with FastAPI, organized around domain-driven modules:

```
┌─────────────────────────────────────────────────────────────┐
│                      FastAPI Application                     │
├─────────────────────────────────────────────────────────────┤
│  Core Layer                                                  │
│  ├── Config (Pydantic Settings)                             │
│  ├── Database (Async SQLAlchemy + Alembic)                  │
│  ├── Logging (Structured + Correlation IDs)                 │
│  ├── Responses (Standardized API Responses)                 │
│  └── Exceptions (Custom Exception Hierarchy)                │
├─────────────────────────────────────────────────────────────┤
│  Domain Modules                                              │
│  ├── Auth & Organizations     → Users, Orgs, Memberships    │
│  ├── Donations                → Donation lifecycle          │
│  ├── Inventory                → Batch-level stock           │
│  ├── Shelter Requests         → Request management          │
│  └── File Storage             → Local/S3 adapters           │
├─────────────────────────────────────────────────────────────┤
│  Infrastructure Adapters                                     │
│  ├── Cognito JWT Verification   (Production)                │
│  ├── Local Dev Auth             (Development only)          │
│  ├── S3 Presigned URLs          (Production)                │
│  └── Local Filesystem           (Development only)          │
└─────────────────────────────────────────────────────────────┘
```

### Key Design Principles

| Principle | Implementation |
|-----------|----------------|
| **Organization Isolation** | All queries scoped to `user.current_org_id` via middleware |
| **Immutable Audit Trail** | Every state change creates audit/log records |
| **Transactional Correctness** | Inventory movements use DB transactions with row-level locks |
| **Adapter Pattern** | AWS services behind interfaces; local adapters for dev |
| **Fail-Closed Config** | Production requires Cognito/S3; no silent fallbacks |

---

## Technology Stack

| Layer | Technology | Version |
|-------|------------|---------|
| **Framework** | FastAPI | 0.115+ |
| **Database** | PostgreSQL (asyncpg) | 16+ |
| **ORM** | SQLAlchemy | 2.0+ |
| **Migrations** | Alembic | 1.13+ |
| **Validation** | Pydantic | 2.9+ |
| **Auth** | python-jose (JWT) | 3.3+ |
| **AWS SDK** | boto3 | 1.35+ |
| **Logging** | structlog | 24.4+ |
| **Optimization** | OR-Tools CP-SAT | 9.15+ |
| **Testing** | pytest + pytest-asyncio | 8.3+ |
| **Linting** | Ruff | 0.17+ |

---

## Project Structure

```
blanket-run/
├── .env.example                 # Configuration template
├── docker-compose.yml           # Local dev: PostgreSQL + MinIO
├── Dockerfile                   # Multi-stage build
├── pyproject.toml               # Dependencies & tool config
├── alembic.ini                  # Alembic configuration
├── alembic/
│   ├── env.py                   # Migration environment
│   ├── script.py.mako           # Migration template
│   └── versions/
│       ├── 001_initial_create.py
│       ├── 002_add_donations_items_units.py
│       ├── 003_add_inventory.py
│       ├── 004_add_requests.py
│       └── 005_add_storage.py
├── app/
│   ├── main.py                  # FastAPI app factory
│   ├── core/                    # Shared infrastructure
│   │   ├── config.py            # Pydantic Settings
│   │   ├── database.py          # Async SQLAlchemy session
│   │   ├── logging.py           # Structured logging + correlation IDs
│   │   ├── responses.py         # Standard API response models
│   │   └── exceptions.py        # Custom exceptions + handlers
│   ├── auth/                    # Authentication & Organizations
│   │   ├── cognito.py           # Cognito JWT verification
│   │   ├── local.py             # Local dev auth (APP_ENV=local only)
│   │   ├── dependencies.py      # FastAPI deps: get_current_user, require_org, require_role
│   │   ├── models.py            # User, Organization, Membership, Location
│   │   ├── schemas.py           # Pydantic request/response schemas
│   │   └── router.py            # /auth/me, /organizations/*
│   ├── donations/               # Donation Management
│   │   ├── models.py            # Donation, DonationItem
│   │   ├── schemas.py           # Request/response schemas
│   │   ├── service.py           # Business logic
│   │   └── router.py            # /donations/*
│   ├── inventory/               # Inventory Management
│   │   ├── models.py            # InventoryBatch, InventoryMovement
│   │   ├── schemas.py           # Request/response schemas
│   │   ├── service.py           # Stock operations
│   │   └── router.py            # /inventory/*
│   ├── requests/                # Shelter Requests
│   │   ├── models.py            # ShelterRequest, RequestItem
│   │   ├── schemas.py           # Request/response schemas
│   │   ├── service.py           # Request lifecycle
│   │   └── router.py            # /requests/*
│   ├── storage/                 # File Storage
│   │   ├── interface.py         # StorageBackend ABC
│   │   ├── local.py             # Local filesystem adapter
│   │   ├── s3.py                # S3 presigned URL adapter
│   │   ├── models.py            # StoredFile
│   │   ├── schemas.py           # Validation + schemas
│   │   ├── service.py           # Upload workflow
│   │   └── router.py            # /files/*
│   ├── common/                  # Shared domain
│   │   ├── enums.py             # All domain enums
│   │   ├── models.py            # ItemCategory, Item, Unit
│   │   └── pagination.py        # Pagination helpers
│   └── api/v1/
│       └── router.py            # Aggregate router
├── tests/
│   ├── conftest.py              # Pytest fixtures
│   ├── unit/                    # Unit tests
│   ├── integration/             # Integration tests
│   └── security/                # Security tests
└── docs/
    └── rudra-backend.md         # This file
```

---

## Configuration

All configuration via `.env` file (see `.env.example`):

### Application
```bash
APP_ENV=local                    # local|development|staging|production
APP_NAME="Blanket Run"
API_V1_PREFIX=/api/v1
FRONTEND_ORIGIN=http://localhost:5173
```

### Database
```bash
DATABASE_URL=postgresql+asyncpg://blanket:blanket@localhost:5432/blanket_run
DATABASE_POOL_SIZE=5
DATABASE_MAX_OVERFLOW=10
```

### Authentication
```bash
AUTH_PROVIDER=local              # local|cognito

# Cognito (required for production)
COGNITO_REGION=us-east-1
COGNITO_USER_POOL_ID=
COGNITO_APP_CLIENT_ID=
COGNITO_ISSUER=https://cognito-idp.us-east-1.amazonaws.com/us-east-1_XXXXXXXXX

# Local dev (only when AUTH_PROVIDER=local)
LOCAL_DEV_USER_SUB=dev-user-sub
LOCAL_DEV_USER_EMAIL=dev@local.test
LOCAL_DEV_USER_NAME=Local Dev User
LOCAL_DEV_ROLES=admin,operator,coordinator,volunteer
```

### File Storage
```bash
STORAGE_PROVIDER=local           # local|s3

# S3 (required for production)
AWS_REGION=us-east-1
S3_BUCKET_NAME=
S3_UPLOAD_URL_TTL_SECONDS=300
S3_DOWNLOAD_URL_TTL_SECONDS=300

# Local storage
LOCAL_STORAGE_PATH=./storage
```

### AWS Secrets Manager (Optional)
```bash
AWS_SECRETS_MANAGER_SECRET_ID=
```

### Logging
```bash
LOG_LEVEL=INFO
```

### Production Validation
When `APP_ENV=production`, the following are **enforced**:
- `AUTH_PROVIDER=cognito`
- `STORAGE_PROVIDER=s3`
- All Cognito and S3 config values must be set
- Local auth/storage adapters are **disabled**

---

## Database Schema

### Core Tables (17 Total)

| Table | Purpose | Key Columns |
|-------|---------|-------------|
| `users` | Internal user mapping | `cognito_sub` (unique), `email`, `name`, `is_active` |
| `organizations` | Organizations | `name`, `slug` (unique), `description`, `is_active` |
| `memberships` | User↔Org with roles | `user_id`, `organization_id`, `role`, `is_active` |
| `locations` | Physical locations | `organization_id`, `name`, `address`, `city`, `state`, `lat/long` |
| `item_categories` | Item categorization | `name`, `description` |
| `items` | Item catalog | `category_id`, `name`, `default_unit_id` |
| `units` | Units of measure | `name`, `abbreviation` |

### Donation Tables
| Table | Purpose |
|-------|---------|
| `donations` | Donation header: `organization_id`, `donor_id`, `status`, timestamps |
| `donation_items` | Line items: `declared/received/accepted/rejected_quantity`, `condition`, `expiry_date` |

### Inventory Tables
| Table | Purpose |
|-------|---------|
| `inventory_batches` | Batch-level stock: `on_hand`, `reserved`, `in_transit`, `condition`, `state`, `expiry_date`, `provenance` |
| `inventory_movements` | Immutable ledger: `reason`, `quantity` (+/-), `reference_type/id`, `from/to_location` |

### Request Tables
| Table | Purpose |
|-------|---------|
| `shelter_requests` | Request header: `requester_id`, `delivery_location_id`, `urgency`, `required_by`, `status`, timestamps |
| `request_items` | Line items: `requested/allocated/fulfilled_quantity` with check constraints |

### Storage Table
| Table | Purpose |
|-------|---------|
| `stored_files` | File metadata: `object_key`, `bucket`, `size`, `content_type`, `purpose`, `related_type/id` |

---

## API Endpoints

All endpoints under `/api/v1` with organization-scoped authorization.

### Auth & Organizations
| Method | Endpoint | Description | Roles |
|--------|----------|-------------|-------|
| GET | `/auth/me` | Current user + memberships | Any authenticated |
| POST | `/organizations` | Create organization | Any authenticated |
| GET | `/organizations` | List user's organizations | Any authenticated |
| GET | `/organizations/{id}` | Get organization | Member |
| PATCH | `/organizations/{id}` | Update organization | Org Admin |
| GET | `/organizations/{id}/memberships` | List memberships | Org Admin |
| POST | `/organizations/{id}/memberships` | Add member | Org Admin |
| PATCH | `/organizations/{id}/memberships/{mid}` | Update membership | Org Admin |
| DELETE | `/organizations/{id}/memberships/{mid}` | Remove member | Org Admin |
| GET | `/organizations/{id}/locations` | List locations | Member |
| POST | `/organizations/{id}/locations` | Create location | Operator+ |
| GET | `/organizations/{id}/locations/{lid}` | Get location | Member |
| PATCH | `/organizations/{id}/locations/{lid}` | Update location | Operator+ |

### Donations
| Method | Endpoint | Description | Roles |
|--------|----------|-------------|-------|
| POST | `/donations` | Create donation (DRAFT) | Donor+ |
| GET | `/donations` | List with filters | Member |
| GET | `/donations/{id}` | Get donation | Member |
| PATCH | `/donations/{id}` | Update (DRAFT only) | Donor+ |
| POST | `/donations/{id}/submit` | Submit (DRAFT→SUBMITTED) | Donor+ |
| POST | `/donations/{id}/receive` | Record receipt (→RECEIVED) | Operator+ |
| POST | `/donations/{id}/verify` | Verify quantities | Operator+ |
| POST | `/donations/{id}/reject` | Reject donation | Operator+ |
| POST | `/donations/{id}/cancel` | Cancel donation | Donor/Org Admin |
| GET | `/donations/{id}/history` | Status history | Member |

**Donation Status Flow:** `DRAFT → SUBMITTED → RECEIVED → PARTIALLY_VERIFIED → VERIFIED` (or `REJECTED`)

### Inventory
| Method | Endpoint | Description | Roles |
|--------|----------|-------------|-------|
| POST | `/inventory/batches` | Create batch | Operator+ |
| GET | `/inventory/batches` | List with filters | Member |
| GET | `/inventory/batches/{id}` | Get batch | Member |
| PATCH | `/inventory/batches/{id}` | Update condition/expiry | Operator+ |
| POST | `/inventory/batches/{id}/add` | Add stock | Operator+ |
| POST | `/inventory/batches/{id}/remove` | Remove stock | Operator+ |
| POST | `/inventory/batches/{id}/reserve` | Reserve stock | Operator+ |
| POST | `/inventory/batches/{id}/release` | Release reservation | Operator+ |
| POST | `/inventory/batches/{id}/pickup` | Pickup (reserved→in_transit) | Operator+ |
| POST | `/inventory/batches/{id}/deliver` | Deliver (in_transit→done) | Operator+ |
| POST | `/inventory/batches/{id}/adjust` | Adjust stock (org_admin+) | Org Admin |
| GET | `/inventory/batches/{id}/movements` | Movement history | Member |
| GET | `/inventory/movements` | All movements | Member |
| GET | `/inventory/summary` | Organization summary | Member |
| GET | `/inventory/batches/{id}/reconcile` | Reconcile batch | Operator+ |
| GET | `/inventory/reconcile` | Reconcile all | Org Admin |

**Batch State Flow:** `AVAILABLE ↔ PARTIALLY_RESERVED ↔ RESERVED → IN_TRANSIT → DEPLETED`

**Eligibility:** Only `AVAILABLE`/`PARTIALLY_RESERVED` batches with `condition` not in {DAMAGED, QUARANTINED, EXPIRED} and not expired are allocatable.

### Shelter Requests
| Method | Endpoint | Description | Roles |
|--------|----------|-------------|-------|
| POST | `/requests` | Create request | Coordinator+ |
| GET | `/requests` | List with filters | Member |
| GET | `/requests/{id}` | Get request | Member |
| PATCH | `/requests/{id}` | Update (DRAFT/SUBMITTED) | Coordinator+ |
| POST | `/requests/{id}/submit` | Submit (DRAFT→SUBMITTED) | Coordinator+ |
| POST | `/requests/{id}/review` | Review (→APPROVED/REJECTED) | Org Admin |
| POST | `/requests/{id}/cancel` | Cancel request | Requester/Org Admin |
| GET | `/requests/{id}/history` | Status history | Member |
| GET | `/requests/{id}/allocation-summary` | Allocation progress | Member |

**Request Status Flow:** `DRAFT → SUBMITTED → UNDER_REVIEW → APPROVED → PARTIALLY_ALLOCATED/FULLY_ALLOCATED → PARTIALLY_FULFILLED → FULFILLED`

### File Storage
| Method | Endpoint | Description | Roles |
|--------|----------|-------------|-------|
| POST | `/files/upload-intent` | Create upload intent + presigned URL | Member |
| POST | `/files/confirm-upload` | Confirm upload completed | Member |
| POST | `/files/upload-direct/{key}` | Direct upload (local dev) | Member |
| GET | `/files` | List files | Member |
| GET | `/files/{id}` | Get file metadata | Member |
| GET | `/files/{id}/download` | Presigned download URL | Member |
| GET | `/files/{id}/download-direct` | Direct download (local dev) | Member |
| DELETE | `/files/{id}` | Delete file | Operator+ |
| GET | `/files/{id}/info` | Storage metadata | Member |

**Upload Flow:** `Create Intent → Get Presigned URL → Client Uploads to S3/Local → Confirm Upload`

**Allowed Types:** JPEG, PNG, GIF, WebP, PDF, TXT, CSV, DOC/DOCX, XLS/XLSX (max 100MB)

---

## Authentication & Authorization

### JWT Verification (Cognito)
- Validates RS256 signature using JWKS from Cognito
- Checks: `iss` (issuer), `exp` (expiry), `aud` (app client ID), `token_use` (access/id)
- Caches JWKS for 1 hour

### Local Development Auth
- Enabled **only** when `APP_ENV=local` and `AUTH_PROVIDER=local`
- Accepts `Bearer dev`, `Bearer local`, or `Bearer dev:<sub>`
- Maps to configured `LOCAL_DEV_USER_SUB`
- **Cannot be enabled in production** (enforced in config validation)

### User Mapping
- Cognito `sub` → internal `User` record (created on first login)
- Email/name updated from token claims on each login
- Users must be added to organizations via membership by org admin

### Authorization Dependencies
```python
# Organization membership required
user = Depends(require_organization_membership)

# Role-based access
user = Depends(require_role('operator', 'org_admin', 'platform_admin'))
user = Depends(require_org_admin)      # org_admin, platform_admin
user = Depends(require_operator)       # operator, org_admin, platform_admin
user = Depends(require_coordinator)    # coordinator, org_admin, platform_admin
user = Depends(require_volunteer)      # volunteer, coordinator, org_admin, platform_admin
```

### Organization Isolation
- All service methods require `organization_id` parameter
- Routers extract `user.current_org_id` from membership
- Cross-organization access raises `AuthorizationError` (403)

---

## Running Locally

### Prerequisites
- Docker & Docker Compose
- Python 3.12+ (for local development without Docker)

### Option 1: Docker Compose (Recommended)
```bash
# Start PostgreSQL + MinIO
docker compose up -d

# Run migrations
docker compose exec backend alembic upgrade head

# Start backend
docker compose up backend

# Frontend (separate)
cd frontend && npm install && npm run dev
```

### Option 2: Local Python
```bash
# Install dependencies
pip install -e ".[dev]"

# Start PostgreSQL (Docker)
docker compose up -d postgres

# Copy env template
cp .env.example .env

# Run migrations
alembic upgrade head

# Start server
uvicorn app.main:app --reload --port 8000
```

### Local MinIO (S3 Compatible)
```bash
docker compose up -d minio
# Console: http://localhost:9001 (minioadmin/minioadmin)
# Update .env: STORAGE_PROVIDER=s3, AWS_REGION=us-east-1, S3_BUCKET_NAME=blanket-run
```

### Health Checks
```bash
curl http://localhost:8000/health   # {"status": "healthy"}
curl http://localhost:8000/ready    # {"status": "ready"}
```

### API Documentation
- Swagger UI: http://localhost:8000/docs (local only)
- ReDoc: http://localhost:8000/redoc (local only)
- OpenAPI JSON: http://localhost:8000/api/v1/openapi.json

---

## Testing

### Run All Tests
```bash
# Unit tests
pytest tests/unit -v

# Integration tests
pytest tests/integration -v

# Security tests
pytest tests/security -v

# All tests with coverage
pytest --cov=app --cov-report=term-missing
```

### Test Categories

| Category | Coverage |
|----------|----------|
| **Auth** | Cognito token validation, local auth isolation, role checks |
| **Donations** | Partial verification, rejected qty never becomes inventory |
| **Inventory** | Movement ledger reconciliation, no negative stock, ineligible exclusion |
| **Requests** | Validation, status transitions, partial fulfillment |
| **Storage** | Auth, size/type validation, adapter tests (mocks) |
| **Security** | Cross-org access denial, role escalation, unauthorized transitions |
| **Concurrency** | Simultaneous reservations cannot oversell |

### Key Test Fixtures (`tests/conftest.py`)
- `db_session`: Async SQLAlchemy session with transaction rollback
- `client`: Async HTTPX test client
- `auth_headers`: Valid Bearer token for local dev user
- `organization`: Test organization with memberships
- `sample_items`: Pre-seeded Item/Unit/Category

### Example Test
```python
async def test_donation_partial_verification(client, auth_headers, sample_donation):
    # Receive partial quantity
    await client.post(f"/donations/{sample_donation.id}/receive", 
        json={"items": [{"donation_item_id": str(item_id), "received_quantity": 5}]},
        headers=auth_headers)
    
    # Verify: accept 3, reject 2
    response = await client.post(f"/donations/{sample_donation.id}/verify",
        json={"items": [{"donation_item_id": str(item_id), "accepted_quantity": 3, "rejected_quantity": 2}]},
        headers=auth_headers)
    
    assert response.json()["data"]["status"] == "PARTIALLY_VERIFIED"
    # Rejected quantity should NOT appear in inventory
```

---

## Deployment Notes

### Infrastructure (Owned by Jahan)
- **Container Registry:** Amazon ECR
- **Compute:** ECS Fargate (API + optional worker)
- **Database:** RDS PostgreSQL (private subnets)
- **Storage:** S3 + CloudFront (private bucket, OAC)
- **Auth:** Cognito User Pool + App Client
- **DNS/SSL:** Route 53 + ACM
- **Observability:** CloudWatch Logs/Metrics, Secrets Manager

### Required Secrets (Secrets Manager)
```json
{
  "DATABASE_URL": "postgresql+asyncpg://...",
  "COGNITO_USER_POOL_ID": "us-east-1_XXXXXXXXX",
  "COGNITO_APP_CLIENT_ID": "xxxxxxxxxxxx",
  "COGNITO_ISSUER": "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_XXXXXXXXX",
  "S3_BUCKET_NAME": "blanket-run-prod",
  "AWS_REGION": "us-east-1"
}
```

### Production Checklist
- [ ] `APP_ENV=production`
- [ ] `AUTH_PROVIDER=cognito`
- [ ] `STORAGE_PROVIDER=s3`
- [ ] All Cognito/S3 config set
- [ ] RDS in private subnets, SG allows only ECS tasks
- [ ] S3 bucket private, CloudFront OAC configured
- [ ] ALB + ACM certificate for HTTPS
- [ ] CloudWatch log groups created
- [ ] Budget alerts configured
- [ ] `alembic upgrade head` run as deployment step

### Rollback
```bash
# Database rollback (if needed)
alembic downgrade -1

# ECS rollback
aws ecs update-service --cluster prod --service api --task-definition previous-task-def
```

---

## API Response Format

### Success
```json
{
  "success": true,
  "data": { ... },
  "message": "Optional message",
  "meta": { ... }
}
```

### Paginated
```json
{
  "success": true,
  "data": [...],
  "meta": {
    "page": 1,
    "page_size": 20,
    "total": 100,
    "total_pages": 5
  }
}
```

### Error
```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR|NOT_FOUND|FORBIDDEN|CONFLICT|UNAUTHORIZED",
    "message": "Human-readable message",
    "field": "optional_field_name"
  }
}
```

---

## Correlation IDs

- Client sends `X-Correlation-ID` header (optional)
- Server generates UUID if not provided
- Returned in response header `X-Correlation-ID`
- Included in all structured log entries

---

## License & Ownership

This backend module is owned by **RUDRA** for the Blanket Run hackathon project.

**Modules Owned:**
- ✅ Backend Foundation (FastAPI, Config, DB, Logging, Responses, Exceptions)
- ✅ Authentication & Organizations (Cognito, Local Dev, RBAC, Org Isolation)
- ✅ Donation Management (Full lifecycle, partial verification, audit)
- ✅ Inventory Management (Batch-level, movements, reconciliation, eligibility)
- ✅ Shelter Requests (Itemized, partial fulfillment, status workflow)
- ✅ File Storage (Interface, Local, S3, validation, presigned URLs)

**Not Owned (Jahan):**
- Infrastructure as Code (CDK/Terraform)
- Deployment pipelines
- Frontend application
- Allocation optimizer (OR-Tools CP-SAT)
- Delivery/volunteer task management

---

*Document generated as part of Blanket Run MVP implementation.*