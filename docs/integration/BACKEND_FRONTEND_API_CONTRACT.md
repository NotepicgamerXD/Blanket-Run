# Backend-Frontend API Contract

**Generated from**: OpenAPI schema (`docs/integration/openapi-schema.json`)
**Total Endpoints**: 76
**Backend Version**: 0.1.0
**API Prefix**: `/api/v1`

## Authentication

| Method | Path | Summary | Auth Required | Org Scoped |
|--------|------|---------|---------------|------------|
| GET | `/auth/me` | Get current user info | Yes (Bearer) | No |
| GET | `/auth/organizations` | List user's organizations | Yes (Bearer) | No |
| POST | `/auth/organizations/{org_id}/switch` | Switch active organization | Yes (Bearer) | No |
| POST | `/auth/validate-token` | Validate Cognito JWT token | No | No |

**Auth Header**: `Authorization: Bearer <access_token>`
**Org Header**: `X-Organization-ID: <org_uuid>` (optional on some endpoints)

## Health

| Method | Path | Summary | Auth Required | Org Scoped |
|--------|------|---------|---------------|------------|
| GET | `/health` | Detailed health check | No | No |
| GET | `/health/live` | Liveness probe | No | No |
| GET | `/health/ready` | Readiness probe | No | No |

## Donations

| Method | Path | Summary | Auth Required | Org Scoped |
|--------|------|---------|---------------|------------|
| GET | `/donations/` | List donations | Yes (Bearer) | Yes |
| POST | `/donations/` | Create donation | Yes (Bearer) | Yes |
| GET | `/donations/{donation_id}` | Get donation | Yes (Bearer) | Yes |
| POST | `/donations/{donation_id}/cancel` | Cancel donation | Yes (Bearer) | Yes |
| POST | `/donations/{donation_id}/items` | Add donation item | Yes (Bearer) | Yes |
| POST | `/donations/{donation_id}/receive` | Receive donation items | Yes (Bearer) | Yes |
| PATCH | `/donations/{donation_id}/status` | Update donation status | Yes (Bearer) | Yes |

## Inventory

| Method | Path | Summary | Auth Required | Org Scoped |
|--------|------|---------|---------------|------------|
| GET | `/inventory/batches` | List inventory batches | Yes (Bearer) | Yes |
| POST | `/inventory/batches` | Create inventory batch | Yes (Bearer) | Yes |
| GET | `/inventory/batches/{batch_id}` | Get inventory batch | Yes (Bearer) | Yes |
| POST | `/inventory/batches/{batch_id}/adjust` | Adjust quantity | Yes (Bearer) | Yes |
| POST | `/inventory/batches/{batch_id}/deliver` | Record delivery | Yes (Bearer) | Yes |
| GET | `/inventory/batches/{batch_id}/movements` | Get inventory movements | Yes (Bearer) | Yes |
| POST | `/inventory/batches/{batch_id}/pickup` | Record pickup | Yes (Bearer) | Yes |
| POST | `/inventory/batches/{batch_id}/release` | Release reservation | Yes (Bearer) | Yes |
| POST | `/inventory/batches/{batch_id}/reserve` | Reserve inventory | Yes (Bearer) | Yes |
| POST | `/inventory/batches/{batch_id}/return` | Record return | Yes (Bearer) | Yes |
| GET | `/inventory/movements` | List inventory movements | Yes (Bearer) | Yes |

## Shelter Requests

| Method | Path | Summary | Auth Required | Org Scoped |
|--------|------|---------|---------------|------------|
| GET | `/requests/` | List requests | Yes (Bearer) | Yes |
| POST | `/requests/` | Create request | Yes (Bearer) | Yes |
| GET | `/requests/{request_id}` | Get request | Yes (Bearer) | Yes |
| POST | `/requests/{request_id}/approve` | Approve request | Yes (Bearer) | Yes |
| POST | `/requests/{request_id}/cancel` | Cancel request | Yes (Bearer) | Yes |
| POST | `/requests/{request_id}/items` | Add request item | Yes (Bearer) | Yes |
| POST | `/requests/{request_id}/submit` | Submit request | Yes (Bearer) | Yes |
| PATCH | `/requests/items/{item_id}` | Update request item | Yes (Bearer) | Yes |
| DELETE | `/requests/items/{item_id}` | Remove request item | Yes (Bearer) | Yes |
| POST | `/requests/items/{item_id}/allocate` | Allocate quantity | Yes (Bearer) | Yes |
| POST | `/requests/items/{item_id}/fulfill` | Fulfill quantity | Yes (Bearer) | Yes |

## Optimization

| Method | Path | Summary | Auth Required | Org Scoped |
|--------|------|---------|---------------|------------|
| GET | `/optimization/runs` | List optimization runs | Yes (Bearer) | Yes |
| POST | `/optimization/runs` | Create and execute optimization run | Yes (Bearer) | Yes |
| GET | `/optimization/runs/{run_id}` | Get optimization run details | Yes (Bearer) | Yes |
| GET | `/optimization/runs/{run_id}/result` | Get optimization run result | Yes (Bearer) | Yes |

## Allocations

| Method | Path | Summary | Auth Required | Org Scoped |
|--------|------|---------|---------------|------------|
| GET | `/allocations/allocations` | List allocations | Yes (Bearer) | Yes |
| GET | `/allocations/allocations/{allocation_id}` | Get allocation details | Yes (Bearer) | Yes |
| POST | `/allocations/allocations/{allocation_id}/approve` | Approve allocation | Yes (Bearer) | Yes |
| POST | `/allocations/allocations/{allocation_id}/cancel` | Cancel allocation | Yes (Bearer) | Yes |
| POST | `/allocations/allocations/{allocation_id}/fulfill` | Fulfill allocation | Yes (Bearer) | Yes |
| GET | `/allocations/allocations/{allocation_id}/history` | Get allocation history | Yes (Bearer) | Yes |
| POST | `/allocations/allocations/{allocation_id}/reject` | Reject allocation | Yes (Bearer) | Yes |
| POST | `/allocations/allocations/{allocation_id}/reserve` | Reserve inventory | Yes (Bearer) | Yes |
| POST | `/allocations/allocations/{allocation_id}/revalidate` | Revalidate allocation | Yes (Bearer) | Yes |
| GET | `/allocations/proposals/{proposal_id}` | Get proposal details | Yes (Bearer) | Yes |
| POST | `/allocations/proposals/{proposal_id}/approve` | Approve proposal | Yes (Bearer) | Yes |
| POST | `/allocations/proposals/{proposal_id}/reject` | Reject proposal | Yes (Bearer) | Yes |
| POST | `/allocations/admin/expire-reservations` | Process expired reservations | Yes (Bearer) | Yes |
| POST | `/allocations/admin/mark-stale-proposals` | Mark stale proposals | Yes (Bearer) | Yes |

## Delivery Tasks

| Method | Path | Summary | Auth Required | Org Scoped |
|--------|------|---------|---------------|------------|
| GET | `/deliveries/` | List delivery tasks | Yes (Bearer) | Yes |
| POST | `/deliveries/` | Create delivery task | Yes (Bearer) | Yes |
| GET | `/deliveries/{task_id}` | Get delivery task | Yes (Bearer) | Yes |
| POST | `/deliveries/{task_id}/accept-reject` | Accept or reject assignment | Yes (Bearer) | Yes |
| POST | `/deliveries/{task_id}/assign` | Assign volunteer | Yes (Bearer) | Yes |
| POST | `/deliveries/{task_id}/cancel` | Cancel delivery task | Yes (Bearer) | Yes |
| POST | `/deliveries/{task_id}/deliver` | Confirm delivery | Yes (Bearer) | Yes |
| POST | `/deliveries/{task_id}/discrepancy` | Report discrepancy | Yes (Bearer) | Yes |
| POST | `/deliveries/{task_id}/fail` | Report failure | Yes (Bearer) | Yes |
| GET | `/deliveries/{task_id}/history` | Get delivery task history | Yes (Bearer) | Yes |
| POST | `/deliveries/{task_id}/pickup` | Confirm pickup | Yes (Bearer) | Yes |
| POST | `/deliveries/{task_id}/reassign` | Reassign volunteer | Yes (Bearer) | Yes |
| POST | `/deliveries/{task_id}/return` | Initiate return | Yes (Bearer) | Yes |
| POST | `/deliveries/{task_id}/return/confirm` | Confirm return | Yes (Bearer) | Yes |

## Storage

| Method | Path | Summary | Auth Required | Org Scoped |
|--------|------|---------|---------------|------------|
| GET | `/storage/` | List files | Yes (Bearer) | Yes |
| POST | `/storage/upload-url` | Get presigned upload URL | Yes (Bearer) | Yes |
| GET | `/storage/{file_id}` | Get file metadata | Yes (Bearer) | Yes |
| DELETE | `/storage/{file_id}` | Delete file | Yes (Bearer) | Yes |
| POST | `/storage/{file_id}/confirm` | Confirm upload | Yes (Bearer) | Yes |
| GET | `/storage/{file_id}/download-url` | Get download URL | Yes (Bearer) | Yes |

## Volunteers

| Method | Path | Summary | Auth Required | Org Scoped |
|--------|------|---------|---------------|------------|
| GET | `/volunteers/` | List volunteers | Yes (Bearer) | Yes |
| POST | `/volunteers/` | Create volunteer profile | Yes (Bearer) | Yes |
| GET | `/volunteers/eligible` | Find eligible volunteers | Yes (Bearer) | Yes |
| GET | `/volunteers/{volunteer_id}` | Get volunteer profile | Yes (Bearer) | Yes |
| PATCH | `/volunteers/{volunteer_id}` | Update volunteer profile | Yes (Bearer) | Yes |
| POST | `/volunteers/{volunteer_id}/activate` | Activate volunteer | Yes (Bearer) | Yes |
| POST | `/volunteers/{volunteer_id}/availability` | Set volunteer availability | Yes (Bearer) | Yes |
| POST | `/volunteers/{volunteer_id}/deactivate` | Deactivate volunteer | Yes (Bearer) | Yes |
| GET | `/volunteers/{volunteer_id}/eligibility` | Check volunteer eligibility | Yes (Bearer) | Yes |
| POST | `/volunteers/{volunteer_id}/suspend` | Suspend volunteer | Yes (Bearer) | Yes |

## Error Response Format

All API errors follow this structure:

```json
{
  "detail": "Error message",
  "code": "ERROR_CODE",
  "field_errors": null
}
```

Common error codes:
- `UNAUTHORIZED` (401) - Missing or invalid authentication
- `FORBIDDEN` (403) - Insufficient permissions
- `NOT_FOUND` (404) - Resource not found
- `VALIDATION_ERROR` (422) - Request validation failed
- `CONFLICT` (409) - Resource conflict (e.g., idempotency key)
- `INTERNAL_ERROR` (500) - Server error

## Pagination

List endpoints support pagination via query parameters:
- `page` (int, default: 1)
- `page_size` (int, default: 20, max: 100)

Response format:
```json
{
  "items": [...],
  "total": 100,
  "page": 1,
  "page_size": 20,
  "total_pages": 5
}
```

## Idempotency

Mutating endpoints (POST, PUT, PATCH, DELETE) support idempotency via the `Idempotency-Key` header:
```
Idempotency-Key: <unique-key>
```

## CORS

Backend allows CORS from `FRONTEND_ORIGIN` environment variable. Default development origin is `http://localhost:5173`.

## Frontend API Client Mapping

The frontend's centralized API client (`src/shared/api/client.ts`) maps to these endpoints:

| Frontend Service | Backend Endpoints |
|-----------------|-------------------|
| `authApi.me` | `GET /auth/me` |
| `authApi.refresh` | `POST /auth/organizations/{org_id}/switch` (refresh logic via client interceptor) |
| `organizationsApi.list` | `GET /auth/organizations` |
| `organizationsApi.get` | `GET /auth/organizations` (client-side filter) |
| `donationsApi.list` | `GET /donations/` |
| `donationsApi.create` | `POST /donations/` |
| `donationsApi.submit` | `POST /donations/{id}/submit` |
| `donationsApi.receive` | `POST /donations/{id}/receive` |
| `donationsApi.verify` | `POST /donations/{id}/verify` (mapped to PATCH status) |
| `inventoryApi.listBatches` | `GET /inventory/batches` |
| `inventoryApi.getBatch` | `GET /inventory/batches/{id}` |
| `requestsApi.list` | `GET /requests/` |
| `requestsApi.create` | `POST /requests/` |
| `requestsApi.submit` | `POST /requests/{id}/submit` |
| `optimizationApi.createRun` | `POST /optimization/runs` |
| `optimizationApi.getResult` | `GET /optimization/runs/{id}/result` |
| `allocationsApi.approve` | `POST /allocations/allocations/{id}/approve` |
| `allocationsApi.reject` | `POST /allocations/allocations/{id}/reject` |
| `deliveryApi.accept` | `POST /deliveries/{id}/accept-reject` |
| `deliveryApi.pickup` | `POST /deliveries/{id}/pickup` |
| `deliveryApi.complete` | `POST /deliveries/{id}/deliver` |
| `deliveryApi.fail` | `POST /deliveries/{id}/fail` |
| `filesApi.getDownloadUrl` | `GET /storage/{id}/download-url` |
| `analyticsApi.getOverview` | *(not yet implemented in backend)* |

## Notes

1. Some frontend API methods reference endpoints that may not exactly match backend paths. The frontend client uses a proxy to `http://localhost:8000` in development.
2. The backend validates Cognito JWT tokens on all protected endpoints.
3. Organization membership is enforced on org-scoped endpoints via the `X-Organization-ID` header.
4. Idempotency keys are required for mutating operations to prevent duplicate submissions.
5. The frontend uses `@tanstack/react-query` for server state management with 5-minute stale time.
