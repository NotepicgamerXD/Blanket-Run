// Application routes configuration

import React, { Suspense } from 'react';
import { createBrowserRouter, Navigate } from 'react-router-dom';
import { Providers } from './providers';
import { MainLayout, AuthLayout } from '@/layouts';
import { LoginPage, CallbackPage } from '@/features/auth';
import { useRequireAuth, useRequireRole } from '@/features/auth/hooks/useAuth';
import { Spinner, PlaceholderPage } from '@/shared/components';

// Helper for code-splitting lazy imports
function lazyImport(modulePath: string, exportName: string) {
  return React.lazy(() =>
    import(modulePath).then((mod) => ({ default: mod[exportName] }))
  );
}

// Lazy-loaded route components for code splitting
const DonorDashboard = lazyImport('@/features/donor/pages/DonorDashboard', 'DonorDashboard');
const CreateDonationPage = lazyImport('@/features/donor/pages/CreateDonationPage', 'CreateDonationPage');
const DonationDetailPage = lazyImport('@/features/donor/pages/DonationDetailPage', 'DonationDetailPage');

const CollectionCentreDashboard = lazyImport('@/features/collection-centre/pages/CollectionCentreDashboard', 'CollectionCentreDashboard');
const DonationReceiptsPage = lazyImport('@/features/collection-centre/pages/DonationReceiptsPage', 'DonationReceiptsPage');
const VerificationPage = lazyImport('@/features/collection-centre/pages/VerificationPage', 'VerificationPage');
const InventoryDashboardPage = lazyImport('@/features/collection-centre/pages/InventoryDashboardPage', 'InventoryDashboardPage');
const InventoryBatchDetailPage = lazyImport('@/features/collection-centre/pages/InventoryBatchDetailPage', 'InventoryBatchDetailPage');
const VerificationHistoryPage = lazyImport('@/features/collection-centre/pages/VerificationHistoryPage', 'VerificationHistoryPage');

const ShelterDashboard = lazyImport('@/features/shelter/pages/ShelterDashboard', 'ShelterDashboard');
const ShelterRequestsPage = lazyImport('@/features/shelter/pages/ShelterRequestsPage', 'ShelterRequestsPage');
const CreateRequestPage = lazyImport('@/features/shelter/pages/CreateRequestPage', 'CreateRequestPage');
const RequestDetailPage = lazyImport('@/features/shelter/pages/RequestDetailPage', 'RequestDetailPage');
const AllocationHistoryPage = lazyImport('@/features/shelter/pages/AllocationHistoryPage', 'AllocationHistoryPage');

const AllocationRunsPage = lazyImport('@/features/allocation/pages/AllocationRunsPage', 'AllocationRunsPage');
const AllocationRunDetailPage = lazyImport('@/features/allocation/pages/AllocationRunDetailPage', 'AllocationRunDetailPage');
const AllocationPlanDetailPage = lazyImport('@/features/allocation/pages/AllocationPlanDetailPage', 'AllocationPlanDetailPage');

const VolunteerDashboard = lazyImport('@/features/volunteer/pages/VolunteerDashboard', 'VolunteerDashboard');
const VolunteerTasksPage = lazyImport('@/features/volunteer/pages/VolunteerTasksPage', 'VolunteerTasksPage');
const VolunteerTaskDetailPage = lazyImport('@/features/volunteer/pages/VolunteerTaskDetailPage', 'VolunteerTaskDetailPage');
const VolunteerHistoryPage = lazyImport('@/features/volunteer/pages/VolunteerHistoryPage', 'VolunteerHistoryPage');

const AdminDashboard = lazyImport('@/features/admin/pages/AdminDashboard', 'AdminDashboard');
const OrganizationManagementPage = lazyImport('@/features/admin/pages/OrganizationManagementPage', 'OrganizationManagementPage');
const MembersManagementPage = lazyImport('@/features/admin/pages/MembersManagementPage', 'MembersManagementPage');
const LocationsManagementPage = lazyImport('@/features/admin/pages/LocationsManagementPage', 'LocationsManagementPage');
const AnalyticsPage = lazyImport('@/features/admin/pages/AnalyticsPage', 'AnalyticsPage');
const AuditLogsPage = lazyImport('@/features/admin/pages/AuditLogsPage', 'AuditLogsPage');

// Loading fallback for lazy components
const LoadingFallback = () => (
  <div className="min-h-screen flex items-center justify-center">
    <div className="text-center">
      <Spinner size="lg" />
      <p className="text-neutral-500 mt-4">Loading...</p>
    </div>
  </div>
);

// Route wrapper components
function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useRequireAuth();

  if (isLoading) {
    return <LoadingFallback />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return <>{children}</>;
}

function RoleRoute({ allowedRoles, element }: { allowedRoles: string[]; element: React.ReactNode }) {
  const { isAuthenticated, isLoading, hasAccess } = useRequireRole(allowedRoles);

  if (isLoading) {
    return <LoadingFallback />;
  }

  if (!isAuthenticated || !hasAccess) {
    return <Navigate to="/" replace />;
  }

  return element;
}

function withSuspense(Component: React.ComponentType<any>) {
  return function WithSuspense(props: any) {
    return (
      <Suspense fallback={<LoadingFallback />}>
        <Component {...props} />
      </Suspense>
    );
  };
}

// Create router
export const router = createBrowserRouter([
  {
    element: <Providers><AuthLayout /></Providers>,
    children: [
      {
        path: '/login',
        element: <LoginPage />,
      },
      {
        path: '/auth/callback',
        element: <CallbackPage />,
      },
    ],
  },
  {
    element: <Providers><ProtectedRoute><MainLayout /></ProtectedRoute></Providers>,
    children: [
      {
        path: '/',
        element: <Navigate to="/dashboard" replace />,
      },
      {
        path: '/dashboard',
        element: <Navigate to="/dashboard" replace />,
      },

      // Donor routes
      {
        path: '/donor',
        element: (
          <RoleRoute allowedRoles={['donor']} element={<withSuspense(DonorDashboard) />} />
        ),
      },
      {
        path: '/donor/donations',
        element: (
          <RoleRoute allowedRoles={['donor']} element={<PlaceholderPage title="My Donations" description="View and manage your donations" />} />
        ),
      },
      {
        path: '/donor/create',
        element: (
          <RoleRoute allowedRoles={['donor']} element={<withSuspense(CreateDonationPage) />} />
        ),
      },
      {
        path: '/donor/donations/:id',
        element: (
          <RoleRoute allowedRoles={['donor']} element={<withSuspense(DonationDetailPage) />} />
        ),
      },

      // Collection Centre routes
      {
        path: '/collection-centre',
        element: (
          <RoleRoute allowedRoles={['collection_centre_operator']} element={<withSuspense(CollectionCentreDashboard) />} />
        ),
      },
      {
        path: '/collection-centre/receipts',
        element: (
          <RoleRoute allowedRoles={['collection_centre_operator']} element={<withSuspense(DonationReceiptsPage) />} />
        ),
      },
      {
        path: '/collection-centre/verification/:donationId',
        element: (
          <RoleRoute allowedRoles={['collection_centre_operator']} element={<withSuspense(VerificationPage) />} />
        ),
      },
      {
        path: '/collection-centre/inventory',
        element: (
          <RoleRoute allowedRoles={['collection_centre_operator', 'org_admin', 'platform_admin']} element={<withSuspense(InventoryDashboardPage) />} />
        ),
      },
      {
        path: '/collection-centre/inventory/:batchId',
        element: (
          <RoleRoute allowedRoles={['collection_centre_operator', 'org_admin', 'platform_admin']} element={<withSuspense(InventoryBatchDetailPage) />} />
        ),
      },
      {
        path: '/collection-centre/history',
        element: (
          <RoleRoute allowedRoles={['collection_centre_operator']} element={<withSuspense(VerificationHistoryPage) />} />
        ),
      },

      // Shelter/NGO routes
      {
        path: '/shelter',
        element: (
          <RoleRoute allowedRoles={['shelter_coordinator']} element={<withSuspense(ShelterDashboard) />} />
        ),
      },
      {
        path: '/shelter/requests',
        element: (
          <RoleRoute allowedRoles={['shelter_coordinator']} element={<withSuspense(ShelterRequestsPage) />} />
        ),
      },
      {
        path: '/shelter/create-request',
        element: (
          <RoleRoute allowedRoles={['shelter_coordinator']} element={<withSuspense(CreateRequestPage) />} />
        ),
      },
      {
        path: '/shelter/requests/:id',
        element: (
          <RoleRoute allowedRoles={['shelter_coordinator']} element={<withSuspense(RequestDetailPage) />} />
        ),
      },
      {
        path: '/shelter/allocations',
        element: (
          <RoleRoute allowedRoles={['shelter_coordinator']} element={<withSuspense(AllocationHistoryPage) />} />
        ),
      },

      // Allocation routes
      {
        path: '/allocations/runs',
        element: (
          <RoleRoute allowedRoles={['collection_centre_operator', 'shelter_coordinator', 'org_admin', 'platform_admin']} element={<withSuspense(AllocationRunsPage) />} />
        ),
      },
      {
        path: '/allocations/runs/:runId',
        element: (
          <RoleRoute allowedRoles={['collection_centre_operator', 'shelter_coordinator', 'org_admin', 'platform_admin']} element={<withSuspense(AllocationRunDetailPage) />} />
        ),
      },
      {
        path: '/allocations/plans/:planId',
        element: (
          <RoleRoute allowedRoles={['collection_centre_operator', 'shelter_coordinator', 'org_admin', 'platform_admin']} element={<withSuspense(AllocationPlanDetailPage) />} />
        ),
      },

      // Volunteer routes
      {
        path: '/volunteer',
        element: (
          <RoleRoute allowedRoles={['volunteer']} element={<withSuspense(VolunteerDashboard) />} />
        ),
      },
      {
        path: '/volunteer/tasks',
        element: (
          <RoleRoute allowedRoles={['volunteer']} element={<withSuspense(VolunteerTasksPage) />} />
        ),
      },
      {
        path: '/volunteer/tasks/:taskId',
        element: (
          <RoleRoute allowedRoles={['volunteer']} element={<withSuspense(VolunteerTaskDetailPage) />} />
        ),
      },
      {
        path: '/volunteer/history',
        element: (
          <RoleRoute allowedRoles={['volunteer']} element={<withSuspense(VolunteerHistoryPage) />} />
        ),
      },

      // Admin routes
      {
        path: '/admin',
        element: (
          <RoleRoute allowedRoles={['org_admin', 'platform_admin']} element={<withSuspense(AdminDashboard) />} />
        ),
      },
      {
        path: '/admin/organization',
        element: (
          <RoleRoute allowedRoles={['org_admin']} element={<withSuspense(OrganizationManagementPage) />} />
        ),
      },
      {
        path: '/admin/organizations',
        element: (
          <RoleRoute allowedRoles={['platform_admin']} element={<withSuspense(OrganizationManagementPage) />} />
        ),
      },
      {
        path: '/admin/members',
        element: (
          <RoleRoute allowedRoles={['org_admin', 'platform_admin']} element={<withSuspense(MembersManagementPage) />} />
        ),
      },
      {
        path: '/admin/locations',
        element: (
          <RoleRoute allowedRoles={['org_admin', 'platform_admin']} element={<withSuspense(LocationsManagementPage) />} />
        ),
      },
      {
        path: '/admin/analytics',
        element: (
          <RoleRoute allowedRoles={['org_admin', 'platform_admin']} element={<withSuspense(AnalyticsPage) />} />
        ),
      },
      {
        path: '/admin/audit',
        element: (
          <RoleRoute allowedRoles={['platform_admin']} element={<withSuspense(AuditLogsPage) />} />
        ),
      },

      // 404 catch-all
      {
        path: '*',
        element: <PlaceholderPage title="Page Not Found" description="The page you are looking for does not exist" />,
      },
    ],
  },
]);
