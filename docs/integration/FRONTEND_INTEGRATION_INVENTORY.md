# Frontend Integration Inventory

**Frontend Branch**: `frontend` (commit `874a8b0`)
**Fetched**: From `https://github.com/NotepicgamerXD/Blanket-Run.git`
**Integration Branch**: `integration/full-stack-frontend`

## Frontend Commit

**SHA**: `874a8b059ca66ed8228499d75dcc6983d0e6c77d`
**Message**: `feat: Complete Blanket Run frontend`

## Frontend Package Configuration

- **Name**: `frontend`
- **Version**: `0.0.0`
- **Type**: Module
- **Build Tool**: Vite 8.4.3
- **Framework**: React 19.3.1
- **Language**: TypeScript 7.0.2
- **Styling**: Tailwind CSS 4.3.5
- **Testing**: Vitest 5.1.2
- **Linting**: oxlint 1.97.0

### Key Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `@aws-sdk/client-cognito-identity-provider` | ^3.1194.0 | Cognito auth SDK |
| `@aws-sdk/client-s3` | ^3.1194.0 | S3 client |
| `@tanstack/react-query` | ^5.108.9 | Server state management |
| `axios` | ^1.22.0 | HTTP client |
| `react-router-dom` | ^7.18.8 | Client-side routing |
| `react-hook-form` | ^7.94.0 | Form management |
| `zod` | ^4.6.7 | Schema validation |
| `zustand` | ^5.1.0 | Client state (auth store) |
| `lucide-react` | ^1.94.0 | Icons |
| `@headlessui/react` | ^2.2.10 | UI primitives |

### Scripts

| Script | Command |
|--------|---------|
| `dev` | `vite` |
| `build` | `vite build` |
| `typecheck` | `tsc --noEmit` |
| `test` | `vitest run` |
| `lint` | `oxlint` |
| `preview` | `vite preview` |

## Frontend Source Structure

```
frontend/
├── src/
│   ├── App.tsx                  # Main app with RouterProvider
│   ├── index.css                # Tailwind styles
│   ├── main.tsx                 # Entry point
│   ├── app/
│   │   ├── App.tsx              # RouterProvider wrapper
│   │   ├── providers.tsx        # QueryClient, Auth, Toast providers
│   │   └── routes.tsx           # Route configuration with role guards
│   ├── assets/
│   │   ├── hero.png
│   │   ├── react.svg
│   │   └── vite.svg
│   ├── features/
│   │   ├── admin/
│   │   │   ├── index.ts
│   │   │   └── pages/           # AdminDashboard, AnalyticsPage, AuditLogsPage, LocationsManagementPage, MembersManagementPage, OrganizationManagementPage
│   │   ├── allocation/
│   │   │   ├── index.ts
│   │   │   └── pages/           # AllocationPlanDetailPage, AllocationRunDetailPage, AllocationRunsPage
│   │   ├── auth/
│   │   │   ├── index.ts
│   │   │   ├── components/      # CallbackPage, LoginPage
│   │   │   ├── hooks/           # useAuth.ts
│   │   │   ├── services/        # cognito.ts, pkce.ts
│   │   │   └── store/           # authStore.ts, authStore.test.ts
│   │   ├── collection-centre/
│   │   │   ├── index.ts
│   │   │   └── pages/           # CollectionCentreDashboard, DonationReceiptsPage, InventoryBatchDetailPage, InventoryDashboardPage, VerificationHistoryPage, VerificationPage
│   │   ├── donor/
│   │   │   ├── index.ts
│   │   │   └── pages/           # CreateDonationPage, DonationDetailPage, DonorDashboard
│   │   ├── shelter/
│   │   │   ├── index.ts
│   │   │   └── pages/           # AllocationHistoryPage, CreateRequestPage, RequestDetailPage, ShelterDashboard, ShelterRequestsPage
│   │   └── volunteer/
│   │       ├── index.ts
│   │       └── pages/           # VolunteerDashboard, VolunteerHistoryPage, VolunteerTaskDetailPage, VolunteerTasksPage
│   ├── layouts/
│   │   ├── AuthLayout.tsx
│   │   ├── MainLayout.tsx       # Sidebar navigation with role-based items
│   │   └── index.ts
│   ├── shared/
│   │   ├── api/
│   │   │   ├── client.ts        # Centralized axios client with auth interceptors
│   │   │   ├── client.test.ts
│   │   │   ├── endpoints.ts     # Typed API services for all domains
│   │   │   └── index.ts
│   │   ├── components/          # Badge, Button, Card, Dialog, EmptyState, Input, Spinner, Table, Toast
│   │   ├── constants/
│   │   │   └── enums.ts         # All enums matching backend specs + status color mapping
│   │   ├── hooks/
│   │   │   └── useApi.ts        # React Query hooks, polling, form submit
│   │   ├── types/
│   │   │   └── api.ts           # Complete TypeScript types matching backend schemas
│   │   └── utils/
│   │       ├── cn.ts
│   │       ├── format.ts
│   │       └── validation.ts
│   ├── tests/
│   │   └── setup.ts
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   ├── vite.config.ts           # Vite config with /api proxy to localhost:8000
│   └── vitest.config.ts
```

## API Client Architecture

**File**: `src/shared/api/client.ts`

- Uses `axios` with baseURL from `VITE_API_BASE_URL` (defaults to `/api/v1`)
- Request interceptor: Adds `Authorization: Bearer <accessToken>` header
- Response interceptor: Handles 401 with token refresh, retry queue for failed requests
- Token refresh: Calls `POST /auth/refresh` with refresh token
- File upload: Supports presigned URL uploads with progress tracking
- Health check: `GET /health`
- Paginated GET helper
- Singleton export: `apiClient`

**File**: `src/shared/api/endpoints.ts`

Typed API services organized by domain:
- `authApi`: me, refresh
- `organizationsApi`: list, get, create, update, delete, members CRUD
- `locationsApi`: list, get, create, update, delete
- `itemsApi`: listCategories, getCategory, listItems, getItem
- `donationsApi`: list, get, create, submit, items CRUD, upload intent, confirm upload, receive, verify, cancel
- `inventoryApi`: listBatches, getBatch, getBatchMovements, getSummary, adjustQuantity
- `requestsApi`: list, get, create, update, submit, cancel, getAllocations, getItems
- `optimizationApi`: createRun, getRun, getResult, listRuns
- `allocationsApi`: list, get, approve, reject, getAllocations
- `deliveryApi`: listTasks, getTask, getTaskEvents, accept, pickup, complete, fail
- `filesApi`: getDownloadUrl
- `analyticsApi`: getOverview, getInventory, getRequests, getAllocations, getDeliveries, getAuditLogs

## Cognito Authentication

**Files**: `src/features/auth/services/cognito.ts`, `pkce.ts`

- Authorization Code flow with PKCE
- Uses `@aws-sdk/client-cognito-identity-provider`
- PKCE code verifier/state stored in sessionStorage
- Tokens stored in localStorage via Zustand persist
- Login URL: `https://{AUTH_DOMAIN}/login?...`
- Logout URL: `https://{AUTH_DOMAIN}/logout?...`
- Token exchange: `InitiateAuthCommand` with `AUTHORIZATION_CODE` flow
- Token refresh: `InitiateAuthCommand` with `REFRESH_TOKEN_AUTH` flow
- Global sign out: `GlobalSignOutCommand`
- Callback parsing: Extracts `code`, `error`, `state` from URL

**File**: `src/features/auth/store/authStore.ts`

- Zustand store with localStorage persistence
- Stores: accessToken, refreshToken, idToken, user, activeMembership, permissions
- Methods: setTokens, setUser, setActiveMembership, setLoading, logout, hasRole, hasPermission, getOrganizationId, getOrganizationType

## Routes and Role-Based Access

**File**: `src/app/routes.tsx`

Route structure with `ProtectedRoute` and `RoleRoute` wrappers:

| Path | Component | Allowed Roles |
|------|-----------|---------------|
| `/login` | LoginPage | (public) |
| `/auth/callback` | CallbackPage | (public) |
| `/donor` | DonorDashboard | donor |
| `/donor/donations` | PlaceholderPage | donor |
| `/donor/create` | CreateDonationPage | donor |
| `/donor/donations/:id` | DonationDetailPage | donor |
| `/collection-centre` | CollectionCentreDashboard | collection_centre_operator |
| `/collection-centre/receipts` | DonationReceiptsPage | collection_centre_operator |
| `/collection-centre/verification/:donationId` | VerificationPage | collection_centre_operator |
| `/collection-centre/inventory` | InventoryDashboardPage | collection_centre_operator, org_admin, platform_admin |
| `/collection-centre/inventory/:batchId` | InventoryBatchDetailPage | collection_centre_operator, org_admin, platform_admin |
| `/collection-centre/history` | VerificationHistoryPage | collection_centre_operator |
| `/shelter` | ShelterDashboard | shelter_coordinator |
| `/shelter/requests` | ShelterRequestsPage | shelter_coordinator |
| `/shelter/create-request` | CreateRequestPage | shelter_coordinator |
| `/shelter/requests/:id` | RequestDetailPage | shelter_coordinator |
| `/shelter/allocations` | AllocationHistoryPage | shelter_coordinator |
| `/allocations/runs` | AllocationRunsPage | collection_centre_operator, shelter_coordinator, org_admin, platform_admin |
| `/allocations/runs/:runId` | AllocationRunDetailPage | collection_centre_operator, shelter_coordinator, org_admin, platform_admin |
| `/allocations/plans/:planId` | AllocationPlanDetailPage | collection_centre_operator, shelter_coordinator, org_admin, platform_admin |
| `/volunteer` | VolunteerDashboard | volunteer |
| `/volunteer/tasks` | VolunteerTasksPage | volunteer |
| `/volunteer/tasks/:taskId` | VolunteerTaskDetailPage | volunteer |
| `/volunteer/history` | VolunteerHistoryPage | volunteer |
| `/admin` | AdminDashboard | org_admin, platform_admin |
| `/admin/organization` | OrganizationManagementPage | org_admin |
| `/admin/organizations` | OrganizationManagementPage | platform_admin |
| `/admin/members` | MembersManagementPage | org_admin, platform_admin |
| `/admin/locations` | LocationsManagementPage | org_admin, platform_admin |
| `/admin/analytics` | AnalyticsPage | org_admin, platform_admin |
| `/admin/audit` | AuditLogsPage | platform_admin |

## Environment Variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `VITE_API_BASE_URL` | `/api/v1` | API base URL |
| `VITE_COGNITO_REGION` | `us-east-1` | Cognito region |
| `VITE_COGNITO_USER_POOL_ID` | (required) | Cognito User Pool ID |
| `VITE_COGNITO_APP_CLIENT_ID` | (required) | Cognito App Client ID |
| `VITE_COGNITO_AUTH_DOMAIN` | (required) | Cognito auth domain |
| `VITE_COGNITO_REDIRECT_URI` | `${window.location.origin}/auth/callback` | Callback URL |
| `VITE_COGNITO_LOGOUT_URI` | `window.location.origin` | Logout URL |
| `VITE_ENABLE_MOCK_API` | `false` | Mock API flag |
| `VITE_ENABLE_ANALYTICS` | `false` | Analytics flag |

## Tests

**Test Files**:
- `src/features/auth/store/authStore.test.ts`
- `src/shared/api/client.test.ts`
- `src/shared/components/Badge.test.tsx`
- `src/shared/components/Button.test.tsx`
- `src/shared/constants/enums.test.ts`
- `src/shared/utils/format.test.ts`
- `src/shared/utils/validation.test.ts`

**Test Runner**: Vitest 5.1.2

## Documentation

- `docs/abhinav-frontend.md` - Frontend branch documentation

## Vite Configuration

- Port: 5173
- Proxy: `/api` → `http://localhost:8000`
- Alias: `@` → `./src`
- Build output: `dist/`
- Sourcemaps: enabled
