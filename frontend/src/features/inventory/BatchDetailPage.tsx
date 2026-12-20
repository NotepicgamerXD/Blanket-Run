import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useParams } from 'react-router-dom';
import { inventoryApi } from '@/shared/api/endpoints';
import {
  Button,
  ConfirmDialog,
  DataTable,
  DetailPanel,
  ErrorState,
  Field,
  Input,
  LoadingSkeleton,
  PageHeader,
  SectionPanel,
  Select,
  StackedQuantityBar,
  StatusBadge,
  useToast,
  type Column,
} from '@/shared/components';
import type { InventoryMovement } from '@/shared/types/api';
import { formatDate, formatDateTime, formatNumber } from '@/shared/utils/format';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { PREVIEW_BATCHES_DETAIL, PREVIEW_MOVEMENTS } from '@/shared/preview/previewData';

type StockOperation = 'reserve' | 'release' | 'pickup' | 'deliver' | 'return' | 'adjust';

export function BatchDetailPage() {
  const { id = '' } = useParams();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { isPreviewMode } = useAuth();

  const [operation, setOperation] = useState<StockOperation>('reserve');
  const [quantity, setQuantity] = useState('5');
  const [adjustment, setAdjustment] = useState('0');
  const [reason, setReason] = useState('');
  const [condition, setCondition] = useState<'good' | 'damaged' | 'expired'>('good');
  const [confirmOpen, setConfirmOpen] = useState(false);

  const batchQuery = useQuery({
    queryKey: ['inventory', 'batch', id],
    queryFn: () => inventoryApi.getBatch(id),
    enabled: Boolean(id) && !isPreviewMode,
  });

  const movementsQuery = useQuery({
    queryKey: ['inventory', 'batch', id, 'movements'],
    queryFn: () => inventoryApi.getBatchMovements(id, 100),
    enabled: Boolean(id) && !isPreviewMode,
  });

  const opMutation = useMutation({
    mutationFn: async () => {
      const qty = Number(quantity);
      switch (operation) {
        case 'reserve':
          return inventoryApi.reserve(id, { quantity: qty });
        case 'release':
          return inventoryApi.release(id, { quantity: qty });
        case 'pickup':
          return inventoryApi.pickup(id, { quantity: qty });
        case 'deliver':
          return inventoryApi.deliver(id, { quantity: qty });
        case 'return':
          return inventoryApi.returnStock(id, { quantity: qty, condition });
        case 'adjust':
          return inventoryApi.adjust(id, { adjustment: Number(adjustment), reason: reason.trim() });
      }
    },
    onSuccess: (res) => {
      toast.success('Batch updated', res.message);
      setConfirmOpen(false);
      queryClient.invalidateQueries({ queryKey: ['inventory'] });
    },
    onError: (err) => toast.error('Operation failed', err instanceof Error ? err.message : undefined),
  });

  const needsConfirmation = operation === 'adjust' || operation === 'release' || operation === 'return';

  const handleOperation = (e: FormEvent) => {
    e.preventDefault();
    if (needsConfirmation) {
      setConfirmOpen(true);
    } else {
      opMutation.mutate();
    }
  };

  const previewBatch = isPreviewMode
    ? PREVIEW_BATCHES_DETAIL.find((b) => b.id === id) ?? PREVIEW_BATCHES_DETAIL[0]
    : undefined;
  const batchData = isPreviewMode ? previewBatch : batchQuery.data;

  if (!isPreviewMode && batchQuery.isLoading) {
    return <LoadingSkeleton rows={6} />;
  }

  if (!batchData || (!isPreviewMode && batchQuery.isError)) {
    return (
      <ErrorState
        message={batchQuery.error instanceof Error ? batchQuery.error.message : 'Batch not found.'}
        onRetry={() => batchQuery.refetch()}
      />
    );
  }

  const batch = batchData;

  const movementColumns: Column<InventoryMovement>[] = [
    {
      key: 'type',
      header: 'Type',
      render: (m) => <StatusBadge value={m.type} />,
    },
    {
      key: 'qty',
      header: 'Quantity',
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
      key: 'created_at',
      header: 'Recorded',
      align: 'right',
      render: (m) => <span className="text-xs text-ink-muted">{formatDateTime(m.created_at)}</span>,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${batch.name} (${batch.sku})`}
        description={`Category: ${batch.category} · Unit: ${batch.unit_of_measure} · Location: ${batch.location || 'Unassigned'}`}
        breadcrumbs={[
          { label: 'Operations', to: '/' },
          { label: 'Inventory', to: '/inventory' },
          { label: batch.sku },
        ]}
        actions={<StatusBadge value={batch.status} />}
      />

      <SectionPanel title="Quantity Allocation Breakdown">
        <StackedQuantityBar
          total={batch.quantity_total}
          unit={batch.unit_of_measure}
          segments={[
            { label: 'Available', value: batch.quantity_available, colorClass: 'bg-teal-600' },
            { label: 'Reserved', value: batch.quantity_reserved, colorClass: 'bg-primary-600' },
            { label: 'In Transit', value: batch.quantity_in_transit, colorClass: 'bg-warning-600' },
            { label: 'Delivered', value: batch.quantity_delivered, colorClass: 'bg-success-600' },
          ]}
        />
      </SectionPanel>

      <div className="grid gap-6 lg:grid-cols-3">
        <DetailPanel
          title="Batch Traceability"
          rows={[
            { label: 'Total Received', value: <span className="font-mono">{formatNumber(batch.quantity_total)}</span> },
            { label: 'Available', value: <span className="font-mono text-teal-700 font-semibold">{formatNumber(batch.quantity_available)}</span> },
            { label: 'Reserved', value: <span className="font-mono text-primary-700 font-semibold">{formatNumber(batch.quantity_reserved)}</span> },
            { label: 'In Transit', value: <span className="font-mono">{formatNumber(batch.quantity_in_transit)}</span> },
            { label: 'Delivered', value: <span className="font-mono">{formatNumber(batch.quantity_delivered)}</span> },
            { label: 'Received Date', value: formatDate(batch.received_date) },
            { label: 'Expiration Date', value: formatDate(batch.expiration_date) },
          ]}
        />

        <div className="lg:col-span-2">
          <SectionPanel
            title="Stock Movement Operation"
            description="Execute an atomic batch state transition. Sensitive actions require confirmation."
          >
            <form onSubmit={handleOperation} className="grid gap-4 sm:grid-cols-2">
              <Field label="Operation">
                <Select
                  value={operation}
                  onChange={(e) => setOperation(e.target.value as StockOperation)}
                >
                  <option value="reserve">Reserve (available → reserved)</option>
                  <option value="release">Release Reservation (reserved → available)</option>
                  <option value="pickup">Record Pickup (reserved → in transit)</option>
                  <option value="deliver">Record Delivery (in transit → delivered)</option>
                  <option value="return">Record Return</option>
                  <option value="adjust">Manual Adjustment</option>
                </Select>
              </Field>

              {operation === 'adjust' ? (
                <Field label="Adjustment Delta (+ or -)" required>
                  <Input
                    required
                    type="number"
                    value={adjustment}
                    onChange={(e) => setAdjustment(e.target.value)}
                  />
                </Field>
              ) : (
                <Field label="Quantity" required>
                  <Input
                    required
                    type="number"
                    min={1}
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                  />
                </Field>
              )}

              {operation === 'return' && (
                <Field label="Returned Condition">
                  <Select
                    value={condition}
                    onChange={(e) => setCondition(e.target.value as 'good' | 'damaged' | 'expired')}
                  >
                    <option value="good">Good (restock available)</option>
                    <option value="damaged">Damaged</option>
                    <option value="expired">Expired</option>
                  </Select>
                </Field>
              )}

              {operation === 'adjust' && (
                <Field label="Reason" required className="sm:col-span-2">
                  <Input
                    required
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="Cycle count reconciliation"
                  />
                </Field>
              )}

              <div className="sm:col-span-2 flex justify-end">
                <Button
                  type="submit"
                  variant={needsConfirmation ? 'secondary' : 'primary'}
                  disabled={isPreviewMode}
                  isLoading={opMutation.isPending}
                >
                  Execute Operation
                </Button>
              </div>
            </form>
          </SectionPanel>
        </div>
      </div>

      <SectionPanel title="Batch Movement History">
        <DataTable
          columns={movementColumns}
          rows={
            isPreviewMode
              ? PREVIEW_MOVEMENTS.filter((m) => m.batch_id === batch.id)
              : (movementsQuery.data ?? [])
          }
          rowKey={(m) => m.id}
          isLoading={!isPreviewMode && movementsQuery.isLoading}
          emptyTitle="No movements yet"
          emptyDescription="Operations performed on this batch will appear in chronological order."
        />
      </SectionPanel>

      <ConfirmDialog
        open={confirmOpen}
        title={`Confirm ${operation === 'adjust' ? 'Inventory Adjustment' : operation === 'release' ? 'Reservation Release' : 'Return Processing'}`}
        description={
          operation === 'adjust'
            ? `Adjust batch ${batch.sku} by ${adjustment} units (${reason}).`
            : operation === 'release'
              ? `Release ${quantity} reserved units back to available stock.`
              : `Record return of ${quantity} units as ${condition}.`
        }
        confirmLabel="Confirm Stock Operation"
        variant={operation === 'adjust' ? 'danger' : 'primary'}
        isLoading={opMutation.isPending}
        onConfirm={() => opMutation.mutate()}
        onCancel={() => setConfirmOpen(false)}
      />
    </div>
  );
}
