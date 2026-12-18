# Frontend Integration Boundary

**Frontend Owner**: Abhinav
**Backend Owner**: You
**Status**: Foundation phase - API contracts being established

## API Base URL

| Environment | URL |
|-------------|-----|
| Local Development | `http://localhost:8000/api/v1` |
| Docker Compose | `http://localhost:8000/api/v1` |
| Staging | `https://api-staging.blanketrun.org/api/v1` |
| Production | `https://api.blanketrun.org/api/v1` |

### Frontend Configuration

```bash
# frontend/.env.local
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

```typescript
// frontend/src/config/api.ts
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

export const api = {
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
};
```

## Authentication Headers

All API requests require:

```typescript
const headers = {
  'Authorization': `Bearer ${accessToken}`,  // From Cognito
  'X-Organization-ID': currentOrgId,         // From user's active org
  'Idempotency-Key': generateIdempotencyKey(), // For POST/PUT/PATCH
};
```

## Current API Endpoints (Phase 0)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | API root info |
| GET | `/api/v1/health/live` | Liveness probe |
| GET | `/api/v1/health/ready` | Readiness probe |
| GET | `/api/v1/health` | Detailed health |

## Planned API Endpoints (Phase 1+)

### Optimization
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/optimization/proposals` | Generate allocation proposal |
| GET | `/api/v1/optimization/proposals/{id}` | Get proposal details |
| GET | `/api/v1/optimization/proposals` | List proposals (org-scoped) |

### Allocations
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/allocations/approve` | Approve proposal → create reservation |
| GET | `/api/v1/allocations/{id}` | Get allocation status |
| GET | `/api/v1/allocations` | List allocations (org-scoped) |
| POST | `/api/v1/allocations/{id}/release` | Release reservation |

### Volunteers
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/volunteers/eligible` | List eligible volunteers for task |
| POST | `/api/v1/volunteers/tasks` | Assign volunteer to task |
| GET | `/api/v1/volunteers/tasks/{id}` | Get task details |
| PATCH | `/api/v1/volunteers/tasks/{id}` | Update task status |

### Deliveries
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/deliveries` | Create delivery from allocation |
| GET | `/api/v1/deliveries/{id}` | Get delivery details |
| POST | `/api/v1/deliveries/{id}/pickup` | Record pickup (reserved → in-transit) |
| POST | `/api/v1/deliveries/{id}/deliver` | Record delivery (in-transit → delivered) |
| POST | `/api/v1/deliveries/{id}/discrepancy` | Report discrepancy |

### Audit
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/audit/events` | Query audit events (org-scoped) |
| GET | `/api/v1/audit/events/{id}` | Get event details |

### Analytics
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/analytics/summary` | Organization summary stats |
| GET | `/api/v1/analytics/inventory` | Inventory analytics |
| GET | `/api/v1/analytics/deliveries` | Delivery performance |
| GET | `/api/v1/analytics/volunteers` | Volunteer utilization |

## Error Handling

All errors follow consistent format:

```typescript
interface APIError {
  code: string;
  message: string;
  details?: Record<string, unknown>;
  request_id?: string;
}

// Handle in frontend
try {
  const response = await fetch(`${API_BASE_URL}/allocations`, { ... });
  if (!response.ok) {
    const error: APIError = await response.json();
    throw new ApiError(error.code, error.message, error.details);
  }
  return response.json();
} catch (error) {
  if (error instanceof ApiError) {
    // Handle known error codes
    switch (error.code) {
      case 'UNAUTHORIZED': redirectToLogin(); break;
      case 'FORBIDDEN': showPermissionError(); break;
      case 'CONFLICT': showConflictError(error.details); break;
      case 'VALIDATION_ERROR': showValidationErrors(error.details); break;
      default: showGenericError(error.message);
    }
  }
}
```

## Idempotency

For all mutating endpoints (POST, PUT, PATCH, DELETE):

```typescript
function generateIdempotencyKey(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 11)}`;
}

// Include in every mutating request
const response = await fetch(`${API_BASE_URL}/allocations/approve`, {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`,
    'X-Organization-ID': orgId,
    'Idempotency-Key': generateIdempotencyKey(),
    'Content-Type': 'application/json',
  },
  body: JSON.stringify(payload),
});
```

## Pagination

List endpoints use cursor-based pagination:

```typescript
interface PaginatedResponse<T> {
  items: T[];
  next_cursor: string | null;
  has_more: boolean;
  total_count: number;
}

// Request
GET /api/v1/allocations?cursor=abc123&limit=20
```

## WebSocket (Future)

Real-time updates for:
- Delivery tracking
- Allocation status changes
- Volunteer task assignments

```typescript
// Future: WebSocket endpoint
const ws = new WebSocket('wss://api.blanketrun.org/ws');
ws.onmessage = (event) => {
  const update = JSON.parse(event.data);
  // Handle real-time updates
};
```

## Development Workflow

1. **Backend adds endpoint** → Updates OpenAPI spec (`/docs`)
2. **Frontend consumes** → Generates TypeScript types from OpenAPI
3. **Integration test** → Verify contract in staging

### Generate TypeScript Types

```bash
cd frontend
npx openapi-typescript http://localhost:8000/openapi.json -o src/types/api.ts
```

## CORS Configuration

Backend allows:
- `http://localhost:5173` (development)
- `https://app.blanketrun.org` (production)
- Configured via `FRONTEND_ORIGIN` env var

## Rate Limits (Future)

| Tier | Requests/minute |
|------|-----------------|
| Anonymous | 60 |
| Authenticated | 300 |
| Premium | 1000 |

Headers returned:
- `X-RateLimit-Limit`
- `X-RateLimit-Remaining`
- `X-RateLimit-Reset`

## Contact

- **Backend API questions**: You (Backend/Infra)
- **Auth/Org questions**: Rudra
- **UI/UX questions**: Abhinav