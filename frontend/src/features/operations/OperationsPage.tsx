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

export function OperationsPage() {
  const { user, activeOrganizationId, isPreviewMode } = useAuth();
  const [nowMs] = useState(() => Date.now());

  const healthQuery = useQuery({
    queryKey: ['health'],
    queryFn: healthApi.get,
    retry: false,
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

  const metrics = useMemo(() => {
    const batches = batchesQuery.data?.items ?? [];
    const donations = donationsQuery.data?.items ?? [];
    const allocations = allocationsQuery.data?.items ?? [];
    const deliveries = deliveriesQuery.data?.items ?? [];
    const volunteers = volunteersQuery.data?.items ?? [];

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
    nowMs,
    volunteersQuery.data,
  ]);

  const refreshAll = () => {
    healthQuery.refetch();
    if (!isPreviewMode) {
      donationsQuery.refetch();
      batchesQuery.refetch();
      allocationsQuery.refetch();
      deliveriesQuery.refetch();
      volunteersQuery.refetch();
      runsQuery.refetch();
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
            {healthQuery.isLoading ? (
              <span className="text-ink-muted">Checking…</span>
            ) : healthQuery.isError ? (
              <StatusBadge value="failed" />
            ) : (
              <StatusBadge value={healthQuery.data?.status === 'healthy' ? 'active' : 'pending'} />
            )}
          </div>
          <div className="flex items-center gap-1.5">
            <span className="text-ink-muted">Database:</span>
            <span className="font-mono font-medium text-ink">
              {healthQuery.data?.database ?? (healthQuery.isError ? 'unreachable' : '—')}
            </span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="text-ink-muted">Active Volunteers Ready:</span>
            <span className="font-mono font-semibold text-ink">
              {isPreviewMode ? '—' : formatNumber(metrics.activeVolunteers)}
            </span>
          </div>
        </div>
        <span className="text-xs text-ink-muted">
          {isPreviewMode
            ? 'Preview mode: metrics disabled until authenticated with Cognito JWT.'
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
          unavailable={isPreviewMode}
          hint={`${formatNumber(batchesQuery.data?.total ?? 0)} total batches`}
          icon={<Boxes className="h-4 w-4" />}
        />
        <MetricCard
          label="Pending Donations"
          value={formatNumber(metrics.pendingDonations.length)}
          tone="primary"
          isLoading={!isPreviewMode && donationsQuery.isLoading}
          unavailable={isPreviewMode}
          hint="Pending, scheduled, or in-transit"
          icon={<HeartHandshake className="h-4 w-4" />}
        />
        <MetricCard
          label="Pending Approvals"
          value={formatNumber(metrics.pendingApprovals.length)}
          tone="warning"
          isLoading={!isPreviewMode && allocationsQuery.isLoading}
          unavailable={isPreviewMode}
          hint="Proposed or awaiting reservation"
          icon={<GitPullRequest className="h-4 w-4" />}
        />
        <MetricCard
          label="Active Deliveries"
          value={formatNumber(metrics.activeDeliveries.length)}
          tone="primary"
          isLoading={!isPreviewMode && deliveriesQuery.isLoading}
          unavailable={isPreviewMode}
          hint={
            metrics.deliveryExceptions.length > 0
              ? `${metrics.deliveryExceptions.length} require attention`
              : 'No delivery exceptions'
          }
          icon={<Truck className="h-4 w-4" />}
        />
        <MetricCard
          label="Active Shelter Requests"
          value="—"
          unavailable
          hint="Backend GET /requests/ currently returns an empty stub; use Requests lookup by ID."
          icon={<ClipboardList className="h-4 w-4" />}
        />
      </div>

      {/* Warehouse Allocation Posture */}
      {!isPreviewMode && (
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
      )}

      {/* Charts Row */}
      {!isPreviewMode && (
        <div className="grid gap-6 lg:grid-cols-2">
          <SectionPanel title="Available Stock by Category">
            <HorizontalBarChart
              title="Available inventory units"
              unit="units"
              data={metrics.availableByCategory}
              isLoading={batchesQuery.isLoading}
              emptyMessage="No available inventory batches recorded."
            />
          </SectionPanel>
          <SectionPanel title="Delivery Task Status Breakdown">
            <HorizontalBarChart
              title="Tasks by lifecycle state"
              unit="tasks"
              data={metrics.deliveryBreakdown}
              isLoading={deliveriesQuery.isLoading}
              emptyMessage="No delivery tasks recorded."
            />
          </SectionPanel>
        </div>
      )}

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
          {isPreviewMode ? (
            <p className="text-xs text-ink-muted">Sign in with Cognito JWT to inspect live queues.</p>
          ) : metrics.deliveryExceptions.length === 0 && metrics.attentionBatches.length === 0 ? (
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
          {isPreviewMode ? (
            <p className="text-xs text-ink-muted">Sign in with Cognito JWT to inspect live queues.</p>
          ) : metrics.pendingDonations.length === 0 && (runsQuery.data?.length ?? 0) === 0 ? (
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
              {(runsQuery.data ?? []).slice(0, 3).map((r) => (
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
