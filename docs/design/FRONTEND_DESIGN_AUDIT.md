# Blanket Run — Frontend Product & Design Audit

**Date:** December 20, 2026  
**Scope:** Complete inspection of `frontend/src/` and alignment verification against `backend/app/`

---

## 1. Current Architecture & Integration Baseline

The current `frontend/src/` application is built with React 19, TypeScript, Vite 8, Tailwind CSS v4 (`@tailwindcss/vite`), React Router v7, TanStack Query v5, and Zustand v5.

### Verified Strengths
- **Strict Backend Alignment:** All API endpoints in `src/shared/api/endpoints.ts` and types in `src/shared/types/api.ts` map 1:1 to the 10 FastAPI routers in `backend/app/main.py` (`/health`, `/auth`, `/donations`, `/inventory`, `/requests`, `/optimization`, `/allocations`, `/deliveries`, `/volunteers`, `/storage`).
- **Request Mechanics Preserved:** `src/shared/api/client.ts` injects `Authorization`, `X-Organization-ID`, `X-Actor-ID`, and `Idempotency-Key` headers and handles both `{ code, message }` and `{ detail }` FastAPI error formats.
- **Cognito PKCE & Preview Support:** Web Crypto SHA-256 PKCE + `/oauth2/token` exchange is implemented alongside Bearer JWT sign-in and an offline UI Preview Mode.

### Backend Constraints Observed (Cannot Be Fabricated in UI)
- `backend/app/analytics/__init__.py` and `backend/app/audit/__init__.py` contain no API routers yet.
- `GET /api/v1/requests/` in `backend/app/requests/api.py` currently returns a stub `{ items: [], total: 0 }`, although `POST /requests/`, `GET /requests/{id}`, and item/workflow endpoints are implemented.
- `GET /api/v1/auth/me` returns `{ user_id, email, full_name, organization_id, organization_name }` without a `role` or `permissions` array.

---

## 2. UX, Visual & Structural Audit Findings

### A. Visual Language & Design Tokens (`src/index.css`)
- **Gap:** Current palette uses warm beige (`#F7F6F2`) and single-tone teal without deep operational navigation contrast, dedicated primary action blue (`#356AE6`), structured surface layering, or explicit semantic tokens for typography scale, shadow elevations, transitions, and z-index layers.
- **Impact:** Pages feel uniform and utilitarian rather than an enterprise humanitarian operations suite.

### B. Application Shell (`src/layouts/MainLayout.tsx`)
- **Missing Desktop Collapse/Expand:** The `w-64` sidebar cannot be collapsed on desktop to reclaim horizontal space for dense inventory/allocation tables.
- **Limited Top Bar:** Lacks active route breadcrumbs/context, quick global navigation/command search (`Ctrl+K` / search jump to routes or UUID lookup), and a proper user profile menu (identity, active org, sign-out).
- **Portal / Role Focus Clarity:** The `PortalMode` dropdown exists, but role-oriented workspaces (Donor & Intake, Warehouse Operator, Shelter Coordinator, Allocation Intelligence, Field Logistics, Operations Admin/Analytics) are not surfaced with clear operational grouping or visual cues.

### C. Command Centre (`src/features/operations/OperationsPage.tsx`)
- **Generic Directory Layout:** Currently renders a flat vertical list of 8 module links and 2 basic recent lists.
- **Missing Actionable Intelligence:** Does not aggregate real operational metrics from live endpoints (available vs. reserved vs. in-transit inventory units, pending donations awaiting verification, allocations awaiting approval/reservation, deliveries in exception states such as `failed` / `discrepancy_reported` / `reassignment_required`, expiring batches, or distribution visualizations).

### D. Domain Workspace Gaps
1. **Donations (`DonationsPage.tsx`, `DonationDetailPage.tsx`):**
   - Lacks visual stage tracking (`pending → scheduled → in_transit → received → verified`) showing how receiving/verification creates warehouse `InventoryBatch` records.
   - Cancellation uses a basic modal without structured destructive confirmation; item receiving lacks summary totals (pledged vs. received vs. damaged/expired).
2. **Inventory (`InventoryPage.tsx`, `BatchDetailPage.tsx`):**
   - Missing visual stacked allocation bars (`available` vs. `reserved` vs. `in_transit` vs. `delivered`) and expiration urgency badges (`Expired`, `Expiring ≤14d`, `Expiring ≤30d`).
   - Destructive/sensitive stock mutations (`adjust`, `release`, `return`) execute immediately on form submit without explicit confirmation.
3. **Shelter Requests (`RequestsPage.tsx`, `RequestDetailPage.tsx`):**
   - Line-item fulfillment lacks visual progress indicators (`allocated` vs. `fulfilled` vs. `outstanding` quantities).
   - No clear inline banner explaining `GET /requests/` backend stub behavior alongside UUID lookup and recent requests.
4. **Optimization & Allocations (`OptimizationPage.tsx`, `OptimizationRunDetailPage.tsx`, `AllocationsPage.tsx`, `AllocationDetailPage.tsx`):**
   - Raw JSON `<pre>` dump in `OptimizationRunDetailPage` for `input_summary` and `solver_config` instead of structured operational cards and solver diagnostics.
   - Allocation lifecycle (`PROPOSED → APPROVED → RESERVED → PARTIALLY_FULFILLED → FULFILLED`) lacks a step timeline and direct stock/request cross-links.
   - Rejection and cancellation lack standardized `ConfirmDialog` safeguards.
5. **Deliveries & Volunteers (`DeliveriesPage.tsx`, `DeliveryDetailPage.tsx`, `VolunteersPage.tsx`, `VolunteerDetailPage.tsx`):**
   - Exception states (`failed`, `discrepancy_reported`, `reassignment_required`, `assignment_rejected`, `return_initiated`) are not highlighted at the top of the workspace.
   - Delivery progress (`quantity_picked_up`, `quantity_delivered`, `quantity_returned`, `quantity_failed`) lacks a visual progress bar, and volunteer eligibility checking (`GET /volunteers/{id}/eligibility`) is not exposed on `VolunteerDetailPage`.
6. **Storage (`StoragePage.tsx`):**
   - Lacks file detail drawer/panel showing `storage_key` (masked/non-clickable metadata only, never public URLs), `checksum`, `uploaded_by`, and explicit confirmation before delete.
7. **Analytics & Reporting:**
   - No dedicated `/analytics` view exists yet to visualize real operational distributions from `/donations/`, `/inventory/batches`, `/inventory/movements`, `/allocations/allocations`, `/deliveries/`, `/volunteers/`, and `/optimization/runs`.

### E. Reusable Component & Accessibility Gaps
- **Missing Primitives:** `MetricCard`, `SectionHeader`, `FilterBar`, `SearchInput`, `DateRangeFilter`, `PriorityIndicator`, `EmptyState`, `ErrorState`, `LoadingSkeleton`, `ConfirmDialog`, `DetailPanel`, `Timeline`, `QuantityDisplay`, `ProgressIndicator`, `Pagination`, `ResponsiveDrawer`, and responsive SVG chart components.
- **Color-Only Status Risk:** `StatusBadge` uses color + text, and `PriorityIndicator` does not exist yet with directional/urgency icons.
- **Mobile & Keyboard UX:** Tables need clean horizontal scroll cues/responsive metadata; dialogs and drawers need consistent `Escape` handling, `aria-labelledby`, and high-contrast focus rings (`#356AE6` / `#101B2D`).

---

## 3. Transformation Plan

1. **Phase 2:** Establish Enterprise Operations + Humanitarian Intelligence design tokens (`#101B2D` deep navy, `#192A40` secondary navy, `#356AE6` primary blue, `#0D9488` teal, `#F5F7FA` canvas, `#FFFFFF` surface, `#182230` ink, `#667085` secondary ink, `#E4E8EF` border) in `src/index.css`.
2. **Phase 3:** Rebuild `MainLayout` with collapsible deep-navy sidebar, responsive mobile drawer, breadcrumbs, quick route/UUID search, organization switcher, and user profile menu.
3. **Phase 4 & 5 & 7:** Transform Command Centre (`OperationsPage`), all 8 domain workspaces, and add `/analytics` using real API data and responsive SVG charts.
4. **Phase 6, 8, 9, 10, 11:** Build the full reusable component library, add `ConfirmDialog` for all destructive/sensitive actions, expand Vitest tests, verify `typecheck`, `test`, `lint`, and `build`, and produce `docs/design/FRONTEND_TRANSFORMATION_REPORT.md`.
