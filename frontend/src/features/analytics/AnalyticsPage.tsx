import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import {
  allocationsApi,
  deliveriesApi,
  donationsApi,
  inventoryApi,
  optimizationApi,
  volunteersApi,
} from '@/shared/api/endpoints';
import {
  Button,
  DataTable,
  HorizontalBarChart,
  MetricCard,
  PageHeader,
  SectionPanel,
  StatusBadge,
  type Column,
} from '@/shared/components';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { InventoryMovement } from '@/shared/types/api';
import { formatDateTime, formatNumber, formatPercent, shortUuid } from '@/shared/utils/format';

export function AnalyticsPage() {
  const { activeOrganizationId, isPreviewMode } = useAuth();

  const donationsQuery = useQuery({
    queryKey: ['analytics', 'donations', activeOrganizationId],
    queryFn: () => donationsApi.list({ page: 1, page_size: 100 }),
    enabled: !isPreviewMode,
  });

  const batchesQuery = useQuery({
    queryKey: ['analytics', 'batches', activeOrganizationId],
    queryFn: () => inventoryApi.listBatches({ page: 1, page_size: 100 }),
    enabled: !isPreviewMode,
  });

  const movementsQuery = useQuery({
    queryKey: ['analytics', 'movements', activeOrganizationId],
    queryFn: () => inventoryApi.listMovements(50),
    enabled: !isPreviewMode,
  });

  const allocationsQuery = useQuery({
    queryKey: ['analytics', 'allocations', activeOrganizationId],
    queryFn: () => allocationsApi.list({ page: 1, page_size: 100 }),
    enabled: !isPreviewMode,
  });

  const deliveriesQuery = useQuery({
    queryKey: ['analytics', 'deliveries', activeOrganizationId],
    queryFn: () => deliveriesApi.list({ page: 1, page_size: 100 }),
    enabled: !isPreviewMode,
  });

  const volunteersQuery = useQuery({
    queryKey: ['analytics', 'volunteers', activeOrganizationId],
    queryFn: () => volunteersApi.list({ page: 1, page_size: 100 }),
    enabled: !isPreviewMode,
  });

  const runsQuery = useQuery({
    queryKey: ['analytics', 'runs', activeOrganizationId],
    queryFn: () => optimizationApi.listRuns({ page: 1, page_size: 50 }),
    enabled: !isPreviewMode,
  });

  const derived = useMemo(() => {
    const donations = donationsQuery.data?.items ?? [];
    const batches = batchesQuery.data?.items ?? [];
    const allocations = allocationsQuery.data?.items ?? [];
    const deliveries = deliveriesQuery.data?.items ?? [];

    const totalStock = batches.reduce((s, b) => s + b.quantity_total, 0);
    const allocatedOrMoved = batches.reduce(
      (s, b) => s + b.quantity_reserved + b.quantity_in_transit + b.quantity_delivered,
      0,
    );
    const utilizationRate = totalStock > 0 ? allocatedOrMoved / totalStock : 0;

    const verifiedDonations = donations.filter((d) => d.status === 'verified').length;
    const deliveredTasks = deliveries.filter((d) => d.status === 'delivered').length;
    const deliveryCompletionRate = deliveries.length > 0 ? deliveredTasks / deliveries.length : 0;

    const countBy = (items: Array<{ status: string }>, colorFn?: (s: string) => string) => {
      const map = new Map<string, number>();
      for (const item of items) {
        map.set(item.status, (map.get(item.status) ?? 0) + 1);
      }
      return Array.from(map.entries()).map(([label, value]) => ({
        label: label.replace(/_/g, ' '),
        value,
        color: colorFn ? colorFn(label) : '#356AE6',
      }));
    };

    return {
      totalStock,
      utilizationRate,
      verifiedDonations,
      deliveryCompletionRate,
      donationBreakdown: countBy(donations, (s) => (s === 'verified' ? '#079455' : '#356AE6')),
      allocationBreakdown: countBy(allocations, (s) =>
        s === 'fulfilled' ? '#079455' : s === 'reserved' ? '#0D9488' : '#DC6803',
      ),
      deliveryBreakdown: countBy(deliveries, (s) =>
        s === 'delivered'
          ? '#079455'
          : s === 'failed' || s === 'discrepancy_reported'
            ? '#D92D20'
            : '#356AE6',
      ),
    };
  }, [allocationsQuery.data, batchesQuery.data, deliveriesQuery.data, donationsQuery.data]);

  const movementColumns: Column<InventoryMovement>[] = [
    {
      key: 'batch',
      header: 'Batch',
      render: (m) => <span className="font-mono text-xs">{shortUuid(m.batch_id)}</span>,
    },
    {
      key: 'type',
      header: 'Movement',
      render: (m) => <StatusBadge value={m.type} />,
    },
    {
      key: 'qty',
      header: 'Qty',
      align: 'right',
      render: (m) => <span className="font-mono text-xs">{formatNumber(m.quantity)}</span>,
    },
    {
      key: 'actor',
      header: 'Actor',
      render: (m) => <span className="font-mono text-xs text-ink-muted">{shortUuid(m.actor_id)}</span>,
    },
    {
      key: 'notes',
      header: 'Notes / Ref',
      render: (m) => <span className="text-xs text-ink-muted">{m.notes || m.reference_type || '—'}</span>,
    },
    {
      key: 'time',
      header: 'Timestamp',
      align: 'right',
      render: (m) => <span className="text-xs text-ink-muted">{formatDateTime(m.created_at)}</span>,
    },
  ];

  const refreshAll = () => {
    if (isPreviewMode) return;
    donationsQuery.refetch();
    batchesQuery.refetch();
    movementsQuery.refetch();
    allocationsQuery.refetch();
    deliveriesQuery.refetch();
    volunteersQuery.refetch();
    runsQuery.refetch();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Analytics & Audit"
        description="Operational performance derived exclusively from live domain endpoints (no synthetic metrics)."
        actions={
          <Button
            size="sm"
            variant="outline"
            onClick={refreshAll}
            disabled={isPreviewMode}
            icon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            Refresh Data
          </Button>
        }
      />

      <div className="rounded-xl border border-primary-200 bg-primary-50 px-4 py-3 text-xs text-primary-900">
        <strong>Backend Transparency:</strong> Dedicated <code className="font-mono">/analytics/*</code> and{' '}
        <code className="font-mono">/audit/*</code> backend routers are not yet implemented, and{' '}
        <code className="font-mono">GET /requests/</code> returns an empty stub. Metrics below are derived strictly
        from fetched pages of live domain endpoints, while inventory movements provide the audit ledger.
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          label="Verified Donations"
          value={formatNumber(derived.verifiedDonations)}
          tone="success"
          isLoading={!isPreviewMode && donationsQuery.isLoading}
          unavailable={isPreviewMode}
          hint={`Out of ${formatNumber(donationsQuery.data?.total ?? 0)} total donations`}
        />
        <MetricCard
          label="Inventory Utilization (Derived)"
          value={formatPercent(derived.utilizationRate)}
          tone="teal"
          isLoading={!isPreviewMode && batchesQuery.isLoading}
          unavailable={isPreviewMode}
          hint={`Reserved + Transit + Delivered / ${formatNumber(derived.totalStock)} units`}
        />
        <MetricCard
          label="Delivery Completion (Derived)"
          value={formatPercent(derived.deliveryCompletionRate)}
          tone="primary"
          isLoading={!isPreviewMode && deliveriesQuery.isLoading}
          unavailable={isPreviewMode}
          hint={`Out of ${formatNumber(deliveriesQuery.data?.total ?? 0)} total tasks`}
        />
        <MetricCard
          label="Request Fulfillment Rate"
          value="—"
          unavailable
          hint="Unavailable until backend GET /requests/ returns live records."
        />
      </div>

      {!isPreviewMode && (
        <div className="grid gap-6 lg:grid-cols-3">
          <SectionPanel title="Donation Throughput">
            <HorizontalBarChart
              title="Donations by status"
              unit="donations"
              data={derived.donationBreakdown}
              isLoading={donationsQuery.isLoading}
            />
          </SectionPanel>
          <SectionPanel title="Allocation Lifecycle">
            <HorizontalBarChart
              title="Allocations by status"
              unit="allocations"
              data={derived.allocationBreakdown}
              isLoading={allocationsQuery.isLoading}
            />
          </SectionPanel>
          <SectionPanel title="Delivery Outcomes">
            <HorizontalBarChart
              title="Tasks by status"
              unit="tasks"
              data={derived.deliveryBreakdown}
              isLoading={deliveriesQuery.isLoading}
            />
          </SectionPanel>
        </div>
      )}

      <SectionPanel
        title="Inventory Movement Audit Ledger"
        description="Chronological stock movements recorded via GET /api/v1/inventory/movements."
      >
        <DataTable
          columns={movementColumns}
          rows={isPreviewMode ? [] : movementsQuery.data ?? []}
          rowKey={(m) => m.id}
          isLoading={!isPreviewMode && movementsQuery.isLoading}
          emptyTitle={isPreviewMode ? 'Preview Mode Active' : 'No movement records'}
          emptyDescription="Verified receipts, reservations, pickups, deliveries, and adjustments are logged here."
        />
      </SectionPanel>
    </div>
  );
}
