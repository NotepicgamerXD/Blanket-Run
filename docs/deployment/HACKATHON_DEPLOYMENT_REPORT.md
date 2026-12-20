# Blanket Run — Hackathon Deployment Report

**Date:** 2026-12-20
**Target Event:** SANGYAN Investor Resilience Hackathon
**Deployment Status:** Live and verified on AWS staging

---

## 1. AWS Project & Region

| Attribute | Value |
|---|---|
| AWS Account / Project ID | `470839405355` |
| Selected Region | `ap-southeast-2` |
| Plan Type & Remaining Credits | `FREE` (`ACTIVE`, `$140.00 USD` remaining, expires `2027-06-17T13:55:59Z`) |

---

## 2. Existing Resources Reused

All deployment steps reused the existing staging infrastructure without creating duplicate databases, load balancers, clusters, NAT gateways, or a separate production environment:

- **Frontend (AWS Amplify Gen 3):**
  - Existing CLI preview app `blanket-run` (`arn:aws:amplifygen3:ap-southeast-2:470839405355:app/blanket-run`, `preview`): `https://preview-xbio--blanket-run-tdt0nq.amplify.app`
  - Git-connected app `blanket-runs` (`arn:aws:amplifygen3:ap-southeast-2:470839405355:app/blanket-runs`, `production`, GitHub `NotepicgamerXD/Blanket-Run` `master` → `frontend/`): `https://blanket-runs.amplify.app` (branch alias `https://master-ldop--blanket-runs.amplify.app`)
- **API Edge (Amazon API Gateway HTTP API):** API ID `5rajqyidnl` forwarding to ALB `blanket-run-alb-2084811473.ap-southeast-2.elb.amazonaws.com`
  - URL: `https://5rajqyidnl.execute-api.ap-southeast-2.amazonaws.com`
- **Compute (Amazon ECS Fargate):** Cluster `blanket-run-cluster`, Service `blanket-run-api-svc` (`512` CPU / `1024` MiB, VPC `vpc-00517588ec16c353b`)
- **Container Registry (Amazon ECR):** Repository `470839405355.dkr.ecr.ap-southeast-2.amazonaws.com/blanket-run-api`
- **Database (Amazon RDS PostgreSQL):** `blanket-run-db` (`postgres 16.13`, `db.t4g.micro`, `MultiAZ: false`, `PubliclyAccessible: false`, status `available`)
- **Authentication (Amazon Cognito):** User Pool `ap-southeast-2_6i1twiPvG`, Hosted UI domain `blanket-run-470839405355.auth.ap-southeast-2.amazoncognito.com`, App Client `1sed07f9ep4bbcomgd3s7dgnun` (`blanket-run-web`, public PKCE client with no client secret)
- **Object Storage (Amazon S3):** Private bucket `blanket-run-storage-470839405355-ap-southeast-2`
- **Secrets & IAM:** Secrets Manager secret `blanket-run/app-secrets-JDHzcK` (`DATABASE_URL`, `SECRET_KEY`), execution role `blanket-run-ecs-execution-role`, task role `blanket-run-ecs-task-role`

---

## 3. Deployment Identifiers & Artifacts

| Component | Identifier / Tag | Digest / Details |
|---|---|---|
| Amplify Frontend (CLI Preview) | `blanket-run` (`preview`), Deployment `v4vrn7t5lk` | Status: `SUCCEEDED`, URL `https://preview-xbio--blanket-run-tdt0nq.amplify.app`, JS `index-DGBGZ-iL.js` (`540,156` B), CSS `index-wyJ_zY56.css` (`38,005` B) |
| Amplify Frontend (Git `master`) | `blanket-runs` (`production`), Deployment `0s2jlen3iv` | Status: `SUCCEEDED`, URL `https://blanket-runs.amplify.app` (branch alias `https://master-ldop--blanket-runs.amplify.app`), all 9 SPA routes `HTTP 200`, CORS `200`, Cognito PKCE `302` |
| ECR Backend Image (Active) | `blanket-run-api:v4` | `sha256:df9c8e0755f208716e031e02d951554b76f8bd0ffacc665f8199d39ecfb3f676` (`250,231,908` bytes, pushed `2026-12-20T19:03:47+05:30`) |
| Prior Preserved ECR Tags | `:v1`, `:v2`, `:v3` | Preserved immutably for rollback |
| ECS Task Definition | `arn:aws:ecs:ap-southeast-2:470839405355:task-definition/blanket-run-api:5` | Cloned `:4` (`blanket-run-api:v4`) with `FRONTEND_ORIGIN` covering `blanket-runs.amplify.app`, `master-ldop--blanket-runs.amplify.app`, `preview-xbio--blanket-run-tdt0nq.amplify.app`, and `http://localhost:5173` |
| Alembic Migration Task | `arn:aws:ecs:ap-southeast-2:470839405355:task/blanket-run-cluster/681bcc6a75e24a05ae8d72da5006c2b9` | Ran `alembic upgrade head` against `:3`, `exitCode: 0` |
| Active CloudWatch Log Stream | `/ecs/blanket-run-api` → `ecs/api/0931a61040864325ada923f1173717b1` | `application_starting`, `database_connected`, `production_config_validated`, `allocation_scheduler_started`, `Uvicorn running on http://0.0.0.0:8000`, `0` `ERROR` events |

### Deployment-Blocking Issues Resolved

1. **Packaging & CORS (`backend/pyproject.toml`, `backend/app/main.py`):** Added missing runtime dependencies (`email-validator`, `pyjwt[crypto]`, `requests`, `bcrypt`, `ortools`, `boto3`, `botocore`) and parsed comma-separated `FRONTEND_ORIGIN` values.
2. **Cognito Token & Org Auto-Membership (`backend/app/auth/service.py`):** Validated both Cognito ID tokens (`aud`) and Access tokens (`client_id`) via `token_use`, and provisioned default organization membership on first Cognito sign-in.
3. **Donation Receive & Enum Coercion (`backend/app/common/models.py`, `app/donations/service.py`, `app/inventory/service.py`, `app/requests/service.py`):** Added category/unit enum coercion, made `inventory_service` optional in `receive_donation_items`, and guarded `UUID(item_data["item_id"])` when Pydantic already provides a `UUID` object.
4. **OR-Tools Optimization Pipeline (`app/optimization/repositories/snapshot_builder.py`, `app/optimization/schemas.py`, `app/optimization/orchestration.py`, `app/optimization/solver/input_validator.py`, `app/optimization/repositories/optimization_run_repo.py`):** Fixed `PyEnum` to `StrEnum` `.value` conversion, prevented `.metadata` fallback from hitting SQLAlchemy `DeclarativeBase.metadata`, replaced undefined `start_time` with `orchestration_start`, enabled `APPROVED`/`PARTIALLY_FULFILLED` requests in solver input validation, and persisted `ProposedAllocationStatus.PROPOSED` rather than raw `"proposed"`.
5. **Allocation, Delivery & Inventory Invariant (`app/allocations/service.py`, `app/deliveries/service.py`, `app/inventory/service.py`):** Allowed `approve_proposal` to transition `PROPOSED` → `APPROVED`, fixed stale imports in `DeliveryService`, resolved `Volunteer` by `user_id` or `volunteer.id` while storing `volunteer.user_id` for `delivery_tasks.assigned_volunteer_id`, checked `min(batch.quantity_in_transit, allocation.quantity - allocation.quantity_fulfilled)` on delivery, updated `batch.quantity_total` on delivery/good return to preserve `ck_inventory_batches_invariant`, and propagated `RequestItem.is_fulfilled` and `Request.status`.
6. **S3 Storage Service (`app/storage/service.py`):** Configured regional SigV4 client using ECS Task Role credentials, fixed `create_upload_url` persistence, returned `FileType` enum members in `_guess_file_type`, coerced enum filters in `list_files`, and kept SHA-256 checksums distinct from MD5 `ETag` checks.
7. **Amplify Hosting & Git Build Config ([amplify.jsonc](../../amplify.jsonc), `frontend/amplify.jsonc`, `frontend/package.json`):** Added build/SPA config (`npm ci`, `npm run build`, `dist`, `/index.html`) at both repository root (so Amplify Gen 3 Git builds apply `spa_fallback`) and `frontend/`, aligned `typescript` (`~6.0.3`) with `typescript-eslint@8.76.0` (`>=4.8.4 <6.1.0`) so Amplify Git `npm install` resolves cleanly without `--legacy-peer-deps`, configured `VITE_*` vars on `blanket-runs`, and added `https://blanket-runs.amplify.app` to Cognito callbacks/sign-outs and ECS `FRONTEND_ORIGIN`.

---

## 4. ECS & Amplify Deployment Status

- **ECS Service (`blanket-run-api-svc`):** `ACTIVE`, `taskDefinition: blanket-run-api:4`, `runningCount: 1`, `desiredCount: 1`, `rolloutState: COMPLETED`.
- **Amplify Preview (`preview`):** `SUCCEEDED` (`v4vrn7t5lk`). All 9 tested SPA routes (`/`, `/login`, `/donations`, `/inventory`, `/requests`, `/optimization`, `/deliveries`, `/storage`, `/auth/callback`) and compiled JS/CSS assets returned `HTTP 200`. Bundle inspection confirmed `https://5rajqyidnl.execute-api.ap-southeast-2.amazonaws.com` and Cognito client ID `1sed07f9ep4bbcomgd3s7dgnun` with no embedded AWS access keys or `SECRET_KEY`.

---

## 5. Database Migration Result

- Controlled one-time ECS Fargate task `681bcc6a75e24a05ae8d72da5006c2b9` executed `alembic upgrade head` inside VPC `vpc-00517588ec16c353b` against RDS `blanket-run-db`.
- Result: `STOPPED` (`EssentialContainerExited`), container `exitCode: 0`, CloudWatch migration stream confirmed `Context impl PostgresqlImpl` and transactional DDL up to head.

---

## 6. Authentication Verification

| Check | Endpoint / Method | Result |
|---|---|---|
| Cognito Client Config | `aws cognito-idp describe-user-pool-client` (`1sed07f9ep4bbcomgd3s7dgnun`) | `AllowedOAuthFlows: ["code"]`, public client (`GenerateSecret: null`), callbacks match `https://preview-xbio--blanket-run-tdt0nq.amplify.app/auth/callback` and `http://localhost:5173/auth/callback` |
| Cognito JWKS | `GET https://cognito-idp.ap-southeast-2.amazonaws.com/ap-southeast-2_6i1twiPvG/.well-known/jwks.json` | `HTTP 200` (`2` keys) |
| Cognito PKCE Authorize | `GET https://blanket-run-470839405355.auth.ap-southeast-2.amazoncognito.com/oauth2/authorize?...&code_challenge_method=S256` | `HTTP 302` redirect to Hosted UI login |
| Cognito `IdToken` & `AccessToken` Validation | `USER_SRP_AUTH` against live `/api/v1/auth/me` & `/api/v1/auth/organizations` (on ECS `:4`) | Both tokens returned `HTTP 200` (`count=2` orgs), temporary Cognito verification user deleted immediately after test |
| Email/Password Registration & Login | `POST /api/v1/auth/register` & `POST /api/v1/auth/login` | `HTTP 201` / `HTTP 200` |

---

## 7. API & S3 Storage Verification

- `GET https://5rajqyidnl.execute-api.ap-southeast-2.amazonaws.com/api/v1/health`: `HTTP 200` (`status: "healthy"`, `environment: "staging"`, `database: "connected"`).
- `GET https://5rajqyidnl.execute-api.ap-southeast-2.amazonaws.com/api/v1/health/ready`: `HTTP 200` (`status: "ready"`, `database: "connected"`).
- `OPTIONS /api/v1/health` (Origin: `https://preview-xbio--blanket-run-tdt0nq.amplify.app`): `HTTP 200`, `Access-Control-Allow-Origin` and `Access-Control-Allow-Headers` (`Authorization`, `Content-Type`, `X-Organization-ID`, `Idempotency-Key`, `X-Request-ID`) returned cleanly.
- S3 Roundtrip on ECS `:4` (`blanket-run-storage-470839405355-ap-southeast-2`):
  - `POST /api/v1/storage/upload-url` → `HTTP 201`
  - Direct HTTP `PUT` to S3 presigned URL → `HTTP 200`
  - `POST /api/v1/storage/{file_id}/confirm` → `HTTP 200` (`status: "ready"`)
  - `GET /api/v1/storage/{file_id}/download-url` + HTTP `GET` → `HTTP 200` (exact `41`-byte content match)
  - `DELETE /api/v1/storage/{file_id}?permanent=true` → `HTTP 200`

---

## 8. Core Operational Workflow Verification (Live AWS `:4` + RDS)

Executed end-to-end against `https://5rajqyidnl.execute-api.ap-southeast-2.amazonaws.com/api/v1` and persisted in `blanket-run-db`:

1. **Auth:** `POST /auth/register` (`HTTP 201`), `GET /auth/me` (`HTTP 200`), `GET /auth/organizations` (`HTTP 200`).
2. **Donation & Item:** `POST /donations/` (`HTTP 201`, `6de38f28-9103-4baf-a2b9-e9d2840db637`), `POST /donations/{id}/items` (`HTTP 201`, `20` units).
3. **Receive & Verify:** `PATCH /donations/{id}/status?status=in_transit` (`HTTP 200`), `POST /donations/{id}/receive` (`HTTP 200`, `status: "verified"`).
4. **Inventory Batch:** `GET /inventory/batches` (`HTTP 200`, batch `ea60ff9b-5e69-4d9a-bf53-4a60839a143a`, `avail=20`).
5. **Shelter Request:** `POST /requests/` (`HTTP 201`, `16f35613-3bf1-47f1-a086-455c4ed601f1`), `POST /requests/{id}/items` (`HTTP 201`, `12` units), `POST /requests/{id}/submit` (`HTTP 200`), `POST /requests/{id}/approve` (`HTTP 200`).
6. **OR-Tools Optimization & Proposals:** `POST /optimization/runs` (`HTTP 200`, run `53f41d34-d862-4dfb-8420-fb1feaed7bea`, `solver_status: "OPTIMAL"`), `GET /optimization/runs/{id}/result` (`HTTP 200`, proposal `4011d741-d35f-4c19-be63-02e57e53e9d9`, `qty=12`).
7. **Approvals & Reservation:** `POST /allocations/proposals/{id}/approve` (`HTTP 200`, allocation `51b4de8e-3564-4fed-b345-a952d0e769af`), `POST /allocations/allocations/{id}/approve` (`HTTP 200`), `POST /allocations/allocations/{id}/reserve` (`HTTP 200`, `status: "reserved"`).
8. **Volunteer & Delivery Lifecycle:** `POST /volunteers/` (`HTTP 201`), `POST /volunteers/{id}/activate` (`HTTP 200`), `POST /deliveries/` (`HTTP 201`, task `8870a412-d80a-41ba-9195-a786a60eec92`), `POST /deliveries/{id}/assign` (`HTTP 200`), `POST /deliveries/{id}/accept-reject` (`HTTP 200`), `POST /deliveries/{id}/pickup` (`HTTP 200`), `POST /deliveries/{id}/deliver` (`HTTP 200`).
9. **Persistence & Fulfillment Verification:** Re-authenticated via `POST /auth/login` and verified via fresh `GET` calls: `req_status=fulfilled`, `alloc_status=fulfilled`, `batch(avail=8, delivered=12)`.

---

## 9. Test Suite Results

| Suite | Command | Latest Result |
|---|---|---|
| Backend Unit & Config | `pytest tests/test_config.py tests/unit/ -q` | `164 passed` (`0.95s`, 108 deprecation warnings on `datetime.utcnow()`) |
| Frontend Typecheck | `npm run typecheck` (`tsc --noEmit`) | `0` errors |
| Frontend Tests | `npm run test` (`vitest run`) | `6` files / `14` tests passed (`4.66s`) |
| Frontend Lint | `npm run lint` (`oxlint`) | `0` errors, `18` pre-existing `react(only-export-components)` warnings |
| Frontend Production Build | `npm run build` (`vite build`) | Built cleanly (`574ms`) |

---

## 10. Remaining Limitations

1. **Chrome DevTools Interactive Browser Session:** `chrome_devtools` MCP could not attach on the deployment workstation (`DevToolsActivePort` missing / Chrome remote debugging disabled), so browser-level JavaScript execution and live console inspection could not be run interactively. All SPA routes, bundle URLs/assets, CORS preflight, and real Cognito ID/Access token flows were verified programmatically against the live endpoints instead.
2. **Dual Auth Mode in Staging:** `blanket-run-api:4` runs with `APP_ENV=staging` and `AUTH_PROVIDER=local` while `COGNITO_USER_POOL_ID` and `COGNITO_CLIENT_ID` are set, allowing both Cognito RS256 PKCE JWTs and email/password auth (`/auth/register`, `/auth/login`, `/auth/dev-login`). Before strict production lock-down, switch `AUTH_PROVIDER=cognito` in task definition configuration if local/dev auth endpoints should be disabled.
3. **Ephemeral EC2 Builder Workaround:** Local Docker is absent and the account has `0.0` concurrent CodeBuild build quota (`AccountLimitExceededException`), so Docker images were built using temporary IMDSv2 `t3.micro` builders and deleted immediately after ECR push.
4. **Demo Verification Data in RDS:** The live E2E verification passes created synthetic verification organizations/records (`demo-*@blanketrun-verify.org`) in `blanket-run-db`.
5. **Pre-existing Code Warnings:** `oxlint` reports `18` `react(only-export-components)` warnings (`routes.tsx`, `Toast.tsx`), and `pytest` / `alembic` log `datetime.utcnow()` deprecation warnings and `SAWarning` duplicate-table notices during `alembic upgrade head`.

---

## 11. Cost & Safety Observations

- **Zero New Recurring Resources:** Reused existing RDS (`db.t4g.micro`, single-AZ), ALB, API Gateway, S3 bucket, Cognito pool, Amplify app, and single-task ECS Fargate service (`512` CPU / `1024` MiB).
- **Cleanup Verified:** Temporary builder EC2 instances (`[]` non-terminated instances in `ap-southeast-2`), temporary egress-only security groups, temporary IAM builder roles/instance profiles, temporary Cognito test user (`pkce-verify@blanketrun-verify.org`), and S3 `codebuild/` upload archives were all deleted.
- **Ongoing Burn Notice:** Running `blanket-run-api-svc` (`1` Fargate task), ALB, and `blanket-run-db` incur continuous hourly charges against the `$140.00 USD` Free Tier credits (valid through `2027-06-17`). No spend-blocking limits were triggered; scale ECS desired count to `0` after hackathon judging if cost preservation is desired.
- **GitHub `master` Untouched:** Local fixes deployed to `:v4` have not been pushed to GitHub `master` per safety rules.
