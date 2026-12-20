import { useMemo, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Plus } from 'lucide-react';
import { inventoryApi } from '@/shared/api/endpoints';
import { InventoryBatchStatus, ItemCategory, UnitOfMeasure } from '@/shared/constants/enums';
import {
  Button,
  DataTable,
  Field,
  FilterBar,
  Input,
  Modal,
  PageHeader,
  SearchInput,
  SectionPanel,
  Select,
  StackedQuantityBar,
  StatusBadge,
  useToast,
  type Column,
} from '@/shared/components';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { InventoryBatchSummary, InventoryMovement } from '@/shared/types/api';
import { formatDate, formatDateTime, formatNumber, shortUuid } from '@/shared/utils/format';
import { PREVIEW_BATCHES_SUMMARY, PREVIEW_MOVEMENTS } from '@/shared/preview/previewData';

function ExpiryBadge({ dateStr, nowMs }: { dateStr: string | null; nowMs: number }) {
  if (!dateStr) return <span className="text-xs text-ink-muted">No expiry</span>;
  const days = Math.ceil((new Date(dateStr).getTime() - nowMs) / 86400000);
  if (days < 0) return <StatusBadge value="expired" />;
  if (days <= 30) {
    return (
      <span className="inline-flex items-center rounded-md border border-warning-100 bg-warning-50 px-2 py-0.5 text-xs font-medium text-warning-800">
        {days}d left ({formatDate(dateStr)})
      </span>
    );
  }
  return <span className="text-xs text-ink-muted">{formatDate(dateStr)}</span>;
}

export function InventoryPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { activeOrganizationId, isPreviewMode } = useAuth();

  const [nowMs] = useState(() => Date.now());
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [locationFilter, setLocationFilter] = useState('');
  const [search, setSearch] = useState('');
  const [createOpen, setCreateOpen] = useState(false);

  const [sku, setSku] = useState('');
  const [name, setName] = useState('');
  const [category, setCategory] = useState<string>(ItemCategory.BLANKETS);
  const [uom, setUom] = useState<string>(UnitOfMeasure.EACH);
  const [quantityTotal, setQuantityTotal] = useState('50');
  const [location, setLocation] = useState('');
  const [expirationDate, setExpirationDate] = useState('');

  const batchesQuery = useQuery({
    queryKey: ['inventory', 'batches', activeOrganizationId, page, statusFilter, locationFilter],
    queryFn: () =>
      inventoryApi.listBatches({
        page,
        page_size: 20,
        status: statusFilter || undefined,
        location: locationFilter.trim() || undefined,
      }),
    enabled: !isPreviewMode,
  });

  const movementsQuery = useQuery({
    queryKey: ['inventory', 'movements', activeOrganizationId],
    queryFn: () => inventoryApi.listMovements(25),
    enabled: !isPreviewMode,
  });

  const filteredBatches = useMemo(() => {
    const source = isPreviewMode
      ? PREVIEW_BATCHES_SUMMARY.filter((b) => {
          if (statusFilter && b.status !== statusFilter) return false;
          if (
            locationFilter.trim() &&
            !(b.location?.toLowerCase().includes(locationFilter.trim().toLowerCase()) ?? false)
          ) {
            return false;
          }
          return true;
        })
      : (batchesQuery.data?.items ?? []);
    const q = search.trim().toLowerCase();
    if (!q) return source;
    return source.filter(
      (b) =>
        b.sku.toLowerCase().includes(q) ||
        b.name.toLowerCase().includes(q) ||
        b.category.toLowerCase().includes(q),
    );
  }, [batchesQuery.data, isPreviewMode, locationFilter, search, statusFilter]);

  const pageTotals = useMemo(() => {
    const items = isPreviewMode ? PREVIEW_BATCHES_SUMMARY : (batchesQuery.data?.items ?? []);
    return {
      available: items.reduce((s, b) => s + b.quantity_available, 0),
      reserved: items.reduce((s, b) => s + b.quantity_reserved, 0),
      inTransit: items.reduce((s, b) => s + b.quantity_in_transit, 0),
      delivered: items.reduce((s, b) => s + b.quantity_delivered, 0),
    };
  }, [batchesQuery.data, isPreviewMode]);

  const createMutation = useMutation({
    mutationFn: () =>
      inventoryApi.createBatch({
        sku: sku.trim(),
        name: name.trim(),
        category,
        unit_of_measure: uom,
        quantity_total: Number(quantityTotal),
        location: location.trim() || undefined,
        expiration_date: expirationDate || undefined,
      }),
    onSuccess: (res) => {
      toast.success('Inventory batch created');
      setCreateOpen(false);
      queryClient.invalidateQueries({ queryKey: ['inventory'] });
      navigate(`/inventory/${res.batch_id}`);
    },
    onError: (err) => toast.error('Batch creation failed', err instanceof Error ? err.message : undefined),
  });

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    if (!sku.trim() || !name.trim()) return;
    createMutation.mutate();
  };

  const columns: Column<InventoryBatchSummary>[] = [
    {
      key: 'sku',
      header: 'SKU',
      render: (row) => <span className="font-mono text-xs font-medium">{row.sku}</span>,
    },
    {
      key: 'name',
      header: 'Item',
      render: (row) => (
        <div>
          <p className="font-medium text-ink">{row.name}</p>
          <p className="text-xs text-ink-muted">
            {row.category} · {row.unit_of_measure}
          </p>
        </div>
      ),
    },
    {
      key: 'location',
      header: 'Location',
      render: (row) => <span className="text-ink-muted">{row.location || '—'}</span>,
    },
    {
      key: 'available',
      header: 'Avail / Total',
      align: 'right',
      render: (row) => (
        <span className="font-mono text-xs">
          <strong className="text-teal-700">{formatNumber(row.quantity_available)}</strong> /{' '}
          {formatNumber(row.quantity_total)}
        </span>
      ),
    },
    {
      key: 'reserved',
      header: 'Reserved',
      align: 'right',
      render: (row) => <span className="font-mono text-xs">{formatNumber(row.quantity_reserved)}</span>,
    },
    {
      key: 'transit',
      header: 'In Transit',
      align: 'right',
      render: (row) => <span className="font-mono text-xs">{formatNumber(row.quantity_in_transit)}</span>,
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => <StatusBadge value={row.status} />,
    },
    {
      key: 'exp',
      header: 'Expiry',
      align: 'right',
      render: (row) => <ExpiryBadge dateStr={row.expiration_date} nowMs={nowMs} />,
    },
  ];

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
      key: 'delta',
      header: 'Before → After',
      align: 'right',
      render: (m) => (
        <span className="font-mono text-xs text-ink-muted">
          {m.quantity_before} → {m.quantity_after}
        </span>
      ),
    },
    {
      key: 'notes',
      header: 'Notes',
      render: (m) => <span className="text-xs text-ink-muted">{m.notes || m.reference_type || '—'}</span>,
    },
    {
      key: 'at',
      header: 'Time',
      align: 'right',
      render: (m) => <span className="text-xs text-ink-muted">{formatDateTime(m.created_at)}</span>,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Warehouse Inventory"
        description="Batch-level stock accounting across available, reserved, in-transit, and delivered states."
        breadcrumbs={[{ label: 'Operations', to: '/' }, { label: 'Inventory' }]}
        actions={
          <Button
            onClick={() => setCreateOpen(true)}
            disabled={isPreviewMode}
            icon={<Plus className="h-4 w-4" />}
          >
            Create Batch
          </Button>
        }
      />

      {(isPreviewMode || (batchesQuery.data?.items.length ?? 0) > 0) && (
        <SectionPanel title="Current Page Stock Distribution">
          <StackedQuantityBar
            total={
              pageTotals.available + pageTotals.reserved + pageTotals.inTransit + pageTotals.delivered
            }
            unit="units"
            segments={[
              { label: 'Available', value: pageTotals.available, colorClass: 'bg-teal-600' },
              { label: 'Reserved', value: pageTotals.reserved, colorClass: 'bg-primary-600' },
              { label: 'In Transit', value: pageTotals.inTransit, colorClass: 'bg-warning-600' },
              { label: 'Delivered', value: pageTotals.delivered, colorClass: 'bg-success-600' },
            ]}
          />
        </SectionPanel>
      )}

      <FilterBar>
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder="Search SKU, item name, category…"
          ariaLabel="Search inventory batches"
          className="w-60"
        />
        <div className="w-44">
          <Select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All statuses</option>
            {Object.values(InventoryBatchStatus).map((st) => (
              <option key={st} value={st}>
                {st.replace(/_/g, ' ')}
              </option>
            ))}
          </Select>
        </div>
        <div className="w-48">
          <Input
            aria-label="Filter by storage location"
            placeholder="Location…"
            value={locationFilter}
            onChange={(e) => {
              setLocationFilter(e.target.value);
              setPage(1);
            }}
          />
        </div>
      </FilterBar>

      <DataTable
        columns={columns}
        rows={filteredBatches}
        rowKey={(row) => row.id}
        isLoading={!isPreviewMode && batchesQuery.isLoading}
        error={batchesQuery.error instanceof Error ? batchesQuery.error.message : null}
        onRetry={() => batchesQuery.refetch()}
        emptyTitle="No inventory batches"
        emptyDescription="Create a batch directly or verify an incoming donation to populate stock."
        onRowClick={(row) => navigate(`/inventory/${row.id}`)}
        pagination={
          !isPreviewMode && batchesQuery.data
            ? {
                page,
                pageSize: batchesQuery.data.limit,
                total: batchesQuery.data.total,
                onPageChange: setPage,
              }
            : undefined
        }
      />

      <SectionPanel title="Recent Organization Movements" description="Latest stock transitions across all batches.">
        <DataTable
          columns={movementColumns}
          rows={isPreviewMode ? PREVIEW_MOVEMENTS : (movementsQuery.data ?? [])}
          rowKey={(m) => m.id}
          isLoading={!isPreviewMode && movementsQuery.isLoading}
          emptyTitle="No movements recorded"
          emptyDescription="Stock movements appear here whenever inventory is received, reserved, picked up, or adjusted."
        />
      </SectionPanel>

      <Modal open={createOpen} title="Create Inventory Batch" onClose={() => setCreateOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="SKU" required>
              <Input
                required
                value={sku}
                onChange={(e) => setSku(e.target.value)}
                placeholder="BLK-THERMAL-01"
                className="font-mono"
              />
            </Field>
            <Field label="Item Name" required>
              <Input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Thermal Fleece Blanket"
              />
            </Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Category" required>
              <Select value={category} onChange={(e) => setCategory(e.target.value)}>
                {Object.values(ItemCategory).map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Unit" required>
              <Select value={uom} onChange={(e) => setUom(e.target.value)}>
                {Object.values(UnitOfMeasure).map((u) => (
                  <option key={u} value={u}>
                    {u}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Total Quantity" required>
              <Input
                required
                type="number"
                min={0}
                value={quantityTotal}
                onChange={(e) => setQuantityTotal(e.target.value)}
              />
            </Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Warehouse Location">
              <Input
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="Bay A-12"
              />
            </Field>
            <Field label="Expiration Date">
              <Input
                type="date"
                value={expirationDate}
                onChange={(e) => setExpirationDate(e.target.value)}
              />
            </Field>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={createMutation.isPending}>
              Create Batch
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
