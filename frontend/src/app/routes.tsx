import { lazy } from 'react';
import { createBrowserRouter, Navigate } from 'react-router-dom';
import { MainLayout } from '@/layouts/MainLayout';
import { LoginPage } from '@/features/auth/pages/LoginPage';
import { CallbackPage } from '@/features/auth/pages/CallbackPage';
import { LazyBoundary, RequireSession } from './RouteGuards';

const OperationsPage = lazy(() =>
  import('@/features/operations/OperationsPage').then((m) => ({ default: m.OperationsPage })),
);
const DonationsPage = lazy(() =>
  import('@/features/donations/DonationsPage').then((m) => ({ default: m.DonationsPage })),
);
const DonationDetailPage = lazy(() =>
  import('@/features/donations/DonationDetailPage').then((m) => ({
    default: m.DonationDetailPage,
  })),
);
const InventoryPage = lazy(() =>
  import('@/features/inventory/InventoryPage').then((m) => ({ default: m.InventoryPage })),
);
const BatchDetailPage = lazy(() =>
  import('@/features/inventory/BatchDetailPage').then((m) => ({ default: m.BatchDetailPage })),
);
const RequestsPage = lazy(() =>
  import('@/features/requests/RequestsPage').then((m) => ({ default: m.RequestsPage })),
);
const RequestDetailPage = lazy(() =>
  import('@/features/requests/RequestDetailPage').then((m) => ({ default: m.RequestDetailPage })),
);
const OptimizationPage = lazy(() =>
  import('@/features/optimization/OptimizationPage').then((m) => ({
    default: m.OptimizationPage,
  })),
);
const OptimizationRunDetailPage = lazy(() =>
  import('@/features/optimization/OptimizationRunDetailPage').then((m) => ({
    default: m.OptimizationRunDetailPage,
  })),
);
const AllocationsPage = lazy(() =>
  import('@/features/allocations/AllocationsPage').then((m) => ({ default: m.AllocationsPage })),
);
const AllocationDetailPage = lazy(() =>
  import('@/features/allocations/AllocationDetailPage').then((m) => ({
    default: m.AllocationDetailPage,
  })),
);
const DeliveriesPage = lazy(() =>
  import('@/features/deliveries/DeliveriesPage').then((m) => ({ default: m.DeliveriesPage })),
);
const DeliveryDetailPage = lazy(() =>
  import('@/features/deliveries/DeliveryDetailPage').then((m) => ({
    default: m.DeliveryDetailPage,
  })),
);
const VolunteersPage = lazy(() =>
  import('@/features/volunteers/VolunteersPage').then((m) => ({ default: m.VolunteersPage })),
);
const VolunteerDetailPage = lazy(() =>
  import('@/features/volunteers/VolunteerDetailPage').then((m) => ({
    default: m.VolunteerDetailPage,
  })),
);
const StoragePage = lazy(() =>
  import('@/features/storage/StoragePage').then((m) => ({ default: m.StoragePage })),
);
const AnalyticsPage = lazy(() =>
  import('@/features/analytics/AnalyticsPage').then((m) => ({ default: m.AnalyticsPage })),
);

export const router = createBrowserRouter([
  {
    path: '/login',
    element: <LoginPage />,
  },
  {
    path: '/auth/callback',
    element: <CallbackPage />,
  },
  {
    path: '/',
    element: (
      <RequireSession>
        <MainLayout />
      </RequireSession>
    ),
    children: [
      {
        index: true,
        element: (
          <LazyBoundary>
            <OperationsPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'donations',
        element: (
          <LazyBoundary>
            <DonationsPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'donations/:id',
        element: (
          <LazyBoundary>
            <DonationDetailPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'inventory',
        element: (
          <LazyBoundary>
            <InventoryPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'inventory/:id',
        element: (
          <LazyBoundary>
            <BatchDetailPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'requests',
        element: (
          <LazyBoundary>
            <RequestsPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'requests/:id',
        element: (
          <LazyBoundary>
            <RequestDetailPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'optimization',
        element: (
          <LazyBoundary>
            <OptimizationPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'optimization/:runId',
        element: (
          <LazyBoundary>
            <OptimizationRunDetailPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'allocations',
        element: (
          <LazyBoundary>
            <AllocationsPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'allocations/:id',
        element: (
          <LazyBoundary>
            <AllocationDetailPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'deliveries',
        element: (
          <LazyBoundary>
            <DeliveriesPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'deliveries/:id',
        element: (
          <LazyBoundary>
            <DeliveryDetailPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'volunteers',
        element: (
          <LazyBoundary>
            <VolunteersPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'volunteers/:id',
        element: (
          <LazyBoundary>
            <VolunteerDetailPage />
          </LazyBoundary>
        ),
      },
      {
        path: 'storage',
        element: (
          <LazyBoundary>
            <StoragePage />
          </LazyBoundary>
        ),
      },
      {
        path: 'analytics',
        element: (
          <LazyBoundary>
            <AnalyticsPage />
          </LazyBoundary>
        ),
      },
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
]);
