import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  Boxes,
  ClipboardList,
  Cpu,
  GitPullRequest,
  HeartHandshake,
  RefreshCw,
  Truck,
} from 'lucide-react';
import {
  allocationsApi,
  deliveriesApi,
  donationsApi,
  healthApi,
  inventoryApi,
  optimizationApi,
  requestsApi,
  volunteersApi,
} from '@/shared/api/endpoints';
import {
  AllocationStatus,
  DeliveryStatus,
  DonationStatus,
  InventoryBatchStatus,
} from '@/shared/constants/enums';
import {
  Button,
  HorizontalBarChart,
  MetricCard,
  PageHeader,
  PriorityIndicator,
  SectionPanel,
  StackedQuantityBar,
  StatusBadge,
} from '@/shared/components';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { formatDate, formatDateTime, formatNumber, shortUuid } from '@/shared/utils/format';
import {
  PREVIEW_ALLOCATIONS_LIST,
  PREVIEW_BATCHES_SUMMARY,
  PREVIEW_DELIVERIES_LIST,
  PREVIEW_DONATIONS_LIST,
  PREVIEW_HEALTH,
  PREVIEW_OPT_RUNS,
  PREVIEW_REQUESTS,
  PREVIEW_VOLUNTEERS_LIST,
} from '@/shared/preview/previewData';

export function OperationsPage() {
  const { user, activeOrganizationId, isPreviewMode } = useAuth();
  const [nowMs] = useState(() => Date.now());

  const healthQuery = useQuery({
    queryKey: ['health'],
    queryFn: healthApi.get,
    retry: false,
    enabled: !isPreviewMode,
  });

  const donationsQuery = useQuery({
    queryKey: ['donations', activeOrganizationId, 'cmd'],
    queryFn: () => donationsApi.list({ page: 1, page_size: 100 }),
    enabled: !isPreviewMode,
  });

  const batchesQuery = useQuery({
    queryKey: ['inventory', activeOrganizationId, 'cmd'],
    queryFn: () => inventoryApi.listBatches({ page: 1, page_size: 100 }),
    enabled: !isPreviewMode,
  });

  const allocationsQuery = useQuery({
    queryKey: ['allocations', activeOrganizationId, 'cmd'],
    queryFn: () => allocationsApi.list({ page: 1, page_size: 100 }),
    enabled: !isPreviewMode,
  });

  const deliveriesQuery = useQuery({
    queryKey: ['deliveries', activeOrganizationId, 'cmd'],
    queryFn: () => deliveriesApi.list({ page: 1, page_size: 100 }),
    enabled: !isPreviewMode,
  });

  const volunteersQuery = useQuery({
    queryKey: ['volunteers', activeOrganizationId, 'cmd'],
    queryFn: () => volunteersApi.list({ page: 1, page_size: 100 }),
    enabled: !isPreviewMode,
  });

  const runsQuery = useQuery({
    queryKey: ['optimization', activeOrganizationId, 'cmd'],
    queryFn: () => optimizationApi.listRuns({ page: 1, page_size: 20 }),
    enabled: !isPreviewMode,
  });

  const requestsQuery = useQuery({
    queryKey: ['requests', activeOrganizationId, 'cmd'],
    queryFn: () => requestsApi.list({ page: 1, page_size: 100 }),
    enabled: !isPreviewMode,
  });

  const metrics = useMemo(() => {
    const batches = isPreviewMode ? PREVIEW_BATCHES_SUMMARY : (batchesQuery.data?.items ?? []);
    const donations = isPreviewMode ? PREVIEW_DONATIONS_LIST : (donationsQuery.data?.items ?? []);
    const allocations = isPreviewMode ? PREVIEW_ALLOCATIONS_LIST : (allocationsQuery.data?.items ?? []);
    const deliveries = isPreviewMode ? PREVIEW_DELIVERIES_LIST : (deliveriesQuery.data?.items ?? []);
    const volunteers = isPreviewMode ? PREVIEW_VOLUNTEERS_LIST : (volunteersQuery.data?.items ?? []);

    const totalAvailable = batches.reduce((s, b) => s + b.quantity_available, 0);
    const totalReserved = batches.reduce((s, b) => s + b.quantity_reserved, 0);
    const totalInTransit = batches.reduce((s, b) => s + b.quantity_in_transit, 0);
    const totalDelivered = batches.reduce((s, b) => s + b.quantity_delivered, 0);

    const pendingDonations = donations.filter(
      (d) =>
        d.status === DonationStatus.PENDING ||
        d.status === DonationStatus.SCHEDULED ||
        d.status === DonationStatus.IN_TRANSIT,
    );

    const pendingApprovals = allocations.filter(
      (a) => a.status === AllocationStatus.PROPOSED || a.status === AllocationStatus.APPROVED,
    );

    const activeDeliveries = deliveries.filter(
      (d) =>
        d.status !== DeliveryStatus.DELIVERED &&
        d.status !== DeliveryStatus.CANCELLED &&
        d.status !== DeliveryStatus.RETURNED,
    );

    const deliveryExceptions = deliveries.filter(
      (d) =>
        d.status === DeliveryStatus.FAILED ||
        d.status === DeliveryStatus.DISCREPANCY_REPORTED ||
        d.status === DeliveryStatus.REASSIGNMENT_REQUIRED ||
        d.status === DeliveryStatus.ASSIGNMENT_REJECTED ||
        d.status === DeliveryStatus.RETURN_INITIATED,
    );

    const attentionBatches = batches.filter((b) => {
      if (b.status === InventoryBatchStatus.EXPIRED || b.status === InventoryBatchStatus.DAMAGED) {
        return true;
      }
      if (b.expiration_date) {
        const diffDays = (new Date(b.expiration_date).getTime() - nowMs) / 86400000;
        return diffDays <= 30;
      }
      return false;
    });

    const categoryTotals = new Map<string, number>();
    for (const b of batches) {
      categoryTotals.set(b.category, (categoryTotals.get(b.category) ?? 0) + b.quantity_available);
    }

    const availableByCategory = Array.from(categoryTotals.entries())
      .map(([label, value]) => ({ label, value, color: '#0D9488' }))
      .sort((a, b) => b.value - a.value);

    const deliveryStatusCounts = new Map<string, number>();
    for (const d of deliveries) {
      deliveryStatusCounts.set(d.status, (deliveryStatusCounts.get(d.status) ?? 0) + 1);
    }
    const deliveryBreakdown = Array.from(deliveryStatusCounts.entries()).map(([label, value]) => ({
      label: label.replace(/_/g, ' '),
      value,
      color:
        label === 'delivered'
          ? '#079455'
          : label === 'failed' || label === 'discrepancy_reported'
            ? '#D92D20'
            : '#356AE6',
    }));

    return {
      totalAvailable,
      totalReserved,
      totalInTransit,
      totalDelivered,
      pendingDonations,
      pendingApprovals,
      activeDeliveries,
      deliveryExceptions,
      attentionBatches,
      availableByCategory,
      deliveryBreakdown,
      activeVolunteers: volunteers.filter((v) => v.status === 'active' && v.is_available).length,
    };
  }, [
    allocationsQuery.data,
    batchesQuery.data,
    deliveriesQuery.data,
    donationsQuery.data,
    isPreviewMode,
    nowMs,
    volunteersQuery.data,
  ]);

  const effectiveHealth = isPreviewMode ? PREVIEW_HEALTH : healthQuery.data;
  const effectiveRuns = isPreviewMode ? PREVIEW_OPT_RUNS : (runsQuery.data ?? []);
  const effectiveRequests = isPreviewMode ? PREVIEW_REQUESTS : (requestsQuery.data?.items ?? []);
  const effectiveBatchTotal = isPreviewMode ? PREVIEW_BATCHES_SUMMARY.length : (batchesQuery.data?.total ?? 0);
  const effectiveRequestTotal = isPreviewMode ? PREVIEW_REQUESTS.length : (requestsQuery.data?.total ?? 0);

  const refreshAll = () => {
    healthQuery.refetch();
    if (!isPreviewMode) {
      donationsQuery.refetch();
      batchesQuery.refetch();
      allocationsQuery.refetch();
      deliveriesQuery.refetch();
      volunteersQuery.refetch();
      runsQuery.refetch();
      requestsQuery.refetch();
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Command Centre"
        description={`Live operational posture for ${user?.organization_name || 'your organization'} (${shortUuid(activeOrganizationId)}).`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link to="/optimization">
              <Button size="sm" variant="outline" icon={<Cpu className="h-3.5 w-3.5" />}>
                Run Optimizer
              </Button>
            </Link>
            <Button
              size="sm"
              variant="outline"
              onClick={refreshAll}
              icon={<RefreshCw className="h-3.5 w-3.5" />}
            >
              Refresh
            </Button>
          </div>
        }
      />

      {/* System Health Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface px-4 py-3 shadow-xs">
        <div className="flex flex-wrap items-center gap-4 text-xs">
          <div className="flex items-center gap-2">
            <span className="font-medium text-ink-muted">API Health</span>
            {!isPreviewMode && healthQuery.isLoading ? (
              <span className="text-ink-muted">Checking…</span>
            ) : !isPreviewMode && healthQuery.isError ? (
              <StatusBadge value="failed" />
            ) : (
              <StatusBadge
                value={effectiveHealth?.status.startsWith('healthy') ? 'active' : 'pending'}
              />
            )}
          </div>
          <div className="flex items-center gap-1.5">
            <span className="text-ink-muted">Database:</span>
            <span className="font-mono font-medium text-ink">
              {effectiveHealth?.database ?? (!isPreviewMode && healthQuery.isError ? 'unreachable' : '—')}
            </span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="text-ink-muted">Active Volunteers Ready:</span>
            <span className="font-mono font-semibold text-ink">
              {formatNumber(metrics.activeVolunteers)}
            </span>
          </div>
        </div>
        <span className="text-xs text-ink-muted">
          {isPreviewMode
            ? 'Offline Preview Mode: displaying sample operational dataset (read-only).'
            : 'Metrics aggregated from live /api/v1 endpoints (up to 100 latest records per domain).'}
        </span>
      </div>

      {/* Primary Operational KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <MetricCard
          label="Available Inventory"
          value={formatNumber(metrics.totalAvailable)}
          unit="units"
          tone="teal"
          isLoading={!isPreviewMode && batchesQuery.isLoading}
          hint={`${formatNumber(effectiveBatchTotal)} total batches`}
          icon={<Boxes className="h-4 w-4" />}
        />
        <MetricCard
          label="Pending Donations"
          value={formatNumber(metrics.pendingDonations.length)}
          tone="primary"
          isLoading={!isPreviewMode && donationsQuery.isLoading}
          hint="Pending, scheduled, or in-transit"
          icon={<HeartHandshake className="h-4 w-4" />}
        />
        <MetricCard
          label="Pending Approvals"
          value={formatNumber(metrics.pendingApprovals.length)}
          tone="warning"
          isLoading={!isPreviewMode && allocationsQuery.isLoading}
          hint="Proposed or awaiting reservation"
          icon={<GitPullRequest className="h-4 w-4" />}
        />
        <MetricCard
          label="Active Deliveries"
          value={formatNumber(metrics.activeDeliveries.length)}
          tone="primary"
          isLoading={!isPreviewMode && deliveriesQuery.isLoading}
          hint={
            metrics.deliveryExceptions.length > 0
              ? `${metrics.deliveryExceptions.length} require attention`
              : 'No delivery exceptions'
          }
          icon={<Truck className="h-4 w-4" />}
        />
        <MetricCard
          label="Active Shelter Requests"
          value={formatNumber(
            effectiveRequests.filter(
              (r) => r.status !== 'fulfilled' && r.status !== 'cancelled' && r.status !== 'expired',
            ).length,
          )}
          tone="primary"
          isLoading={!isPreviewMode && requestsQuery.isLoading}
          hint={`${formatNumber(effectiveRequestTotal)} total shelter requests`}
          icon={<ClipboardList className="h-4 w-4" />}
        />
      </div>

      {/* Warehouse Allocation Posture */}
      <SectionPanel
        title="Warehouse Stock Distribution"
        description="Real-time split across available, reserved, in-transit, and delivered stock."
        actions={
          <Link to="/inventory" className="text-xs font-medium text-primary-600 hover:underline">
            Open Warehouse →
          </Link>
        }
      >
        <StackedQuantityBar
          total={
            metrics.totalAvailable +
            metrics.totalReserved +
            metrics.totalInTransit +
            metrics.totalDelivered
          }
          unit="units"
          segments={[
            { label: 'Available', value: metrics.totalAvailable, colorClass: 'bg-teal-600' },
            { label: 'Reserved', value: metrics.totalReserved, colorClass: 'bg-primary-600' },
            { label: 'In Transit', value: metrics.totalInTransit, colorClass: 'bg-warning-600' },
            { label: 'Delivered', value: metrics.totalDelivered, colorClass: 'bg-success-600' },
          ]}
        />
      </SectionPanel>

      {/* Charts Row */}
      <div className="grid gap-6 lg:grid-cols-2">
        <SectionPanel title="Available Stock by Category">
          <HorizontalBarChart
            title="Available inventory units"
            unit="units"
            data={metrics.availableByCategory}
            isLoading={!isPreviewMode && batchesQuery.isLoading}
            emptyMessage="No available inventory batches recorded."
          />
        </SectionPanel>
        <SectionPanel title="Delivery Task Status Breakdown">
          <HorizontalBarChart
            title="Tasks by lifecycle state"
            unit="tasks"
            data={metrics.deliveryBreakdown}
            isLoading={!isPreviewMode && deliveriesQuery.isLoading}
            emptyMessage="No delivery tasks recorded."
          />
        </SectionPanel>
      </div>

      {/* Action Queues: Exceptions + Pending Intake + Pending Approvals */}
      <div className="grid gap-6 lg:grid-cols-2">
        <SectionPanel
          title="Exceptions & Inventory Requiring Attention"
          description="Failed/discrepancy deliveries and expired or soon-expiring stock (≤30 days)."
          actions={
            <Link to="/deliveries" className="text-xs font-medium text-primary-600 hover:underline">
              Deliveries →
            </Link>
          }
        >
          {metrics.deliveryExceptions.length === 0 && metrics.attentionBatches.length === 0 ? (
            <p className="text-xs text-ink-muted">No delivery exceptions or expiring batches detected.</p>
          ) : (
            <div className="divide-y divide-border -my-2">
              {metrics.deliveryExceptions.slice(0, 4).map((d) => (
                <Link
                  key={d.id}
                  to={`/deliveries/${d.id}`}
                  className="flex items-center justify-between gap-3 py-2.5 hover:bg-surface-subtle px-1 rounded"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-danger-600" />
                    <span className="font-mono text-xs text-ink">Delivery {shortUuid(d.id)}</span>
                  </div>
                  <StatusBadge value={d.status} />
                </Link>
              ))}
              {metrics.attentionBatches.slice(0, 4).map((b) => (
                <Link
                  key={b.id}
                  to={`/inventory/${b.id}`}
                  className="flex items-center justify-between gap-3 py-2.5 hover:bg-surface-subtle px-1 rounded"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-ink truncate">
                      {b.name} ({b.sku})
                    </p>
                    <p className="text-[11px] text-ink-muted">
                      Expires {formatDate(b.expiration_date)}
                    </p>
                  </div>
                  <StatusBadge value={b.status} />
                </Link>
              ))}
            </div>
          )}
        </SectionPanel>

        <SectionPanel
          title="Pending Donations & Optimization Runs"
          actions={
            <Link to="/donations" className="text-xs font-medium text-primary-600 hover:underline">
              Donations →
            </Link>
          }
        >
          {metrics.pendingDonations.length === 0 && effectiveRuns.length === 0 ? (
            <p className="text-xs text-ink-muted">No pending intake donations or recent runs.</p>
          ) : (
            <div className="divide-y divide-border -my-2">
              {metrics.pendingDonations.slice(0, 4).map((d) => (
                <Link
                  key={d.id}
                  to={`/donations/${d.id}`}
                  className="flex items-center justify-between gap-3 py-2.5 hover:bg-surface-subtle px-1 rounded"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-ink truncate">{d.title}</p>
                    <p className="font-mono text-[11px] text-ink-muted">{d.donation_number}</p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <PriorityIndicator priority={d.priority} />
                    <StatusBadge value={d.status} />
                  </div>
                </Link>
              ))}
              {effectiveRuns.slice(0, 3).map((r) => (
                <Link
                  key={r.id}
                  to={`/optimization/${r.id}`}
                  className="flex items-center justify-between gap-3 py-2.5 hover:bg-surface-subtle px-1 rounded"
                >
                  <div className="min-w-0">
                    <p className="font-mono text-xs text-ink">Optimizer Run {shortUuid(r.id)}</p>
                    <p className="text-[11px] text-ink-muted">{formatDateTime(r.created_at)}</p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <StatusBadge value={r.status} />
                    <ArrowRight className="h-3.5 w-3.5 text-ink-muted" />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </SectionPanel>
      </div>
    </div>
  );
}
