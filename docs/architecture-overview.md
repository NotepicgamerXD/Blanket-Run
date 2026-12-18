# Architecture Overview

## System Context

Blanket Run is a humanitarian resource coordination platform that matches supply (donated goods) with demand (requests from organizations) using optimization algorithms, then coordinates volunteer-driven delivery.

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Donors    │────▶│  Blanket Run     │◀───│  Recipients     │
│  (Supply)   │     │  Platform        │     │  (Demand)       │
└─────────────┘     └────────┬─────────┘     └─────────────────┘
                             │
                    ┌────────┴────────┐
                    │  Volunteers     │
                    │  (Delivery)     │
                    └─────────────────┘
```

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Frontend (React/TS)                      │
│                    http://localhost:5173                        │
└─────────────────────────────┬───────────────────────────────────┘
                              │ HTTPS / REST API
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      API Gateway / ALB                          │
│                    (Production only)                            │
└─────────────────────────────┬───────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    FastAPI Modular Monolith                     │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│  │Optimization│ │Allocation│ │Volunteers│ │Deliveries│          │
│  │ (OR-Tools) │ │          │ │          │ │          │          │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘          │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│  │  Audit   │ │Analytics │ │ Storage  │ │  Shared  │          │
│  │          │ │          │ │ Adapters │ │ Contracts│          │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘          │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              Core: Config, DB, Auth, Logging             │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────┬───────────────────────────────────┘
                              │
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
       ┌─────────────┐ ┌─────────────┐ ┌─────────────┐
       │  PostgreSQL │ │    S3       │ │  Cognito    │
       │   (RDS)     │ │  (Private)  │ │  (Auth)     │
       └─────────────┘ └─────────────┘ └─────────────┘
```

## Module Responsibilities

### Core (`app/core/`)
- Configuration management (Pydantic Settings)
- Database connection pool (SQLAlchemy async)
- Structured logging (structlog, secret scrubbing)
- Application lifespan (startup/shutdown)

### API (`app/api/`)
- Versioned routes (`/api/v1`)
- Shared dependencies (DB session, pagination, idempotency)
- Global exception handlers (consistent error responses)
- Health endpoints (liveness, readiness)

### Optimization (`app/optimization/`)
- **Read-only** against inventory/request snapshots
- OR-Tools CP-SAT solver for allocation proposals
- Never reserves or mutates stock
- Outputs: allocation proposals requiring human approval

### Allocations (`app/allocations/`)
- Human approval workflow for optimizer proposals
- Revalidation: stock, request state, eligibility, permissions
- Idempotent reservation with transactional guarantees
- Inventory balance protection (no negative stock)

### Volunteers (`app/volunteers/`)
- Volunteer eligibility verification
- Task assignment and scheduling
- Availability and skill matching

### Deliveries (`app/deliveries/`)
- Pickup: reserved → in-transit
- Transit tracking
- Delivery: in-transit → delivered (no double subtraction)
- Partial delivery, failure, discrepancy handling

### Audit (`app/audit/`)
- Append-only event log
- Actor/action/resource/timestamp
- Organization-scoped
- Immutable, tamper-evident

### Analytics (`app/analytics/`)
- Organization-scoped read models
- Reporting and dashboards
- Materialized views for performance

### Storage (`app/storage/`)
- S3 adapter (production)
- Local filesystem/MinIO adapter (development)
- Presigned URLs for upload/download

### Shared (`app/shared/`)
- **Interfaces only** - actual models owned by Rudra
- User, Organization, Membership type definitions
- Permission/enum contracts
- API contract types

## Data Flow: Allocation Lifecycle

```
1. Request Created
       │
       ▼
2. Optimizer Runs (read-only snapshot)
       │
       ▼
3. Proposal Generated ──▶ Human Review/Approve
       │                      │
       │                  Revalidate:
       │                  - Stock available
       │                  - Request still open
       │                  - Permissions valid
       ▼                      │
4. Reservation (transactional) ◀───┘
       │
       ▼
5. Volunteer Assigned
       │
       ▼
6. Pickup (reserved → in-transit)
       │
       ▼
7. Delivery (in-transit → delivered)
       │
       ▼
8. Audit Events Recorded (each step)
```

## Safety Invariants (Enforced by Architecture)

| Invariant | Enforcement |
|-----------|-------------|
| Optimizer never mutates stock | Separate module, read-only DB transactions |
| Human approval required | Allocation API requires approval before reservation |
| Revalidation before reservation | Transactional check in allocations module |
| No negative inventory | DB constraints + application validation |
| No duplicate reservations | Idempotency keys + unique constraints |
| No double subtraction | Pickup moves to in-transit; delivery confirms only |
| Org-scoped authorization | Every endpoint validates org context |
| Audit trail | Append-only events for all state changes |

## Deployment Architecture (Production)

```
┌────────────────────────────────────────────────────────────────┐
│                         AWS Account                            │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────┐   │
│  │  CloudFront  │  │     S3       │  │   Route 53         │   │
│  │  (Frontend)  │  │  (Static)    │  │   (DNS)            │   │
│  └──────────────┘  └──────────────┘  └────────────────────┘   │
│         │                                       │              │
│         ▼                                       ▼              │
│  ┌────────────────────────────────────────────────────────┐   │
│  │                    VPC (Private)                        │   │
│  │  ┌──────────┐  ┌──────────┐  ┌────────────────────┐   │   │
│  │  │   ALB    │  │  ECS     │  │    RDS PostgreSQL  │   │   │
│  │  │ (Public) │──▶│ Fargate  │──▶│    (Private)       │   │   │
│  │  └──────────┘  └──────────┘  └────────────────────┘   │   │
│  │         │                    │                          │   │
│  │         ▼                    ▼                          │   │
│  │  ┌──────────┐          ┌──────────┐                    │   │
│  │  │  Cognito │          │   S3     │                    │   │
│  │  │  (Auth)  │          │ (Private)│                    │   │
│  │  └──────────┘          └──────────┘                    │   │
│  └────────────────────────────────────────────────────────┘   │
└────────────────────────────────────────────────────────────────┘
```

## Technology Decisions

| Area | Choice | Rationale |
|------|--------|-----------|
| API Framework | FastAPI | Async, type-safe, OpenAPI, performance |
| ORM | SQLAlchemy 2.0 async | Mature, flexible, async support |
| Migrations | Alembic | Standard with SQLAlchemy |
| Optimization | OR-Tools CP-SAT | Industrial-grade, open-source |
| Auth | AWS Cognito | Managed, scalable, OIDC |
| Object Storage | S3 (private) | Durable, scalable, presigned URLs |
| Compute | ECS Fargate | Serverless containers, no EC2 management |
| Database | RDS PostgreSQL | Managed, HA, backup, scaling |
| Frontend Hosting | S3 + CloudFront | Static, global CDN, cheap |
| IaC | AWS CDK (TypeScript) | Type-safe, construct library, team familiarity |
| Logging | structlog | Structured, JSON, context vars |
| Testing | pytest + httpx | Async support, fixtures, ecosystem |

## Non-Goals (Explicitly Out of Scope)

- Microservices (modular monolith only)
- Real-time messaging (WebSockets) - Phase 2+
- Multi-tenancy beyond organization isolation
- Custom ML models (use OR-Tools optimization)
- Blockchain/crypto integration
- Mobile apps (responsive web first)

## Future Extensibility

The modular structure allows:
- Swapping optimizer algorithms
- Adding new delivery modes (drone, locker)
- Integrating with external logistics providers
- Extending audit for compliance (SOC2, etc.)
- Adding analytics warehouses (Athena, Redshift)