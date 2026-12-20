import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useParams } from 'react-router-dom';
import { Check, Plus, Send, Trash2, XCircle } from 'lucide-react';
import { requestsApi } from '@/shared/api/endpoints';
import { ItemCategory, RequestStatus, UnitOfMeasure } from '@/shared/constants/enums';
import {
  Button,
  ConfirmDialog,
  DetailPanel,
  ErrorState,
  Field,
  Input,
  LoadingSkeleton,
  PageHeader,
  PriorityIndicator,
  ProgressIndicator,
  SectionPanel,
  Select,
  StatusBadge,
  useToast,
} from '@/shared/components';
import { formatDate, formatDateTime, formatNumber } from '@/shared/utils/format';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { PREVIEW_REQUESTS } from '@/shared/preview/previewData';

export function RequestDetailPage() {
  const { id = '' } = useParams();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { isPreviewMode } = useAuth();

  const [sku, setSku] = useState('');
  const [name, setName] = useState('');
  const [category, setCategory] = useState<string>(ItemCategory.BLANKETS);
  const [uom, setUom] = useState<string>(UnitOfMeasure.EACH);
  const [qtyRequested, setQtyRequested] = useState('25');

  const [cancelOpen, setCancelOpen] = useState(false);

  const detailQuery = useQuery({
    queryKey: ['requests', 'detail', id],
    queryFn: () => requestsApi.get(id),
    enabled: Boolean(id) && !isPreviewMode,
  });

  const refresh = () => queryClient.invalidateQueries({ queryKey: ['requests'] });

  const submitMutation = useMutation({
    mutationFn: () => requestsApi.submit(id),
    onSuccess: (res) => {
      toast.success('Request submitted', res.message);
      refresh();
    },
    onError: (err) => toast.error('Submit failed', err instanceof Error ? err.message : undefined),
  });

  const approveMutation = useMutation({
    mutationFn: () => requestsApi.approve(id),
    onSuccess: (res) => {
      toast.success('Request approved', res.message);
      refresh();
    },
    onError: (err) => toast.error('Approval failed', err instanceof Error ? err.message : undefined),
  });

  const cancelMutation = useMutation({
    mutationFn: (reason: string) => requestsApi.cancel(id, reason),
    onSuccess: () => {
      toast.success('Request cancelled');
      setCancelOpen(false);
      refresh();
    },
    onError: (err) => toast.error('Cancel failed', err instanceof Error ? err.message : undefined),
  });

  const addItemMutation = useMutation({
    mutationFn: () =>
      requestsApi.addItem(id, {
        sku: sku.trim(),
        name: name.trim(),
        unit_of_measure: uom,
        quantity_requested: Number(qtyRequested),
        category,
      }),
    onSuccess: () => {
      toast.success('Request item added');
      setSku('');
      setName('');
      setQtyRequested('25');
      refresh();
    },
    onError: (err) => toast.error('Failed to add item', err instanceof Error ? err.message : undefined),
  });

  const removeItemMutation = useMutation({
    mutationFn: (itemId: string) => requestsApi.removeItem(itemId),
    onSuccess: () => {
      toast.success('Item removed');
      refresh();
    },
    onError: (err) => toast.error('Remove failed', err instanceof Error ? err.message : undefined),
  });

  const handleAddItem = (e: FormEvent) => {
    e.preventDefault();
    if (!sku.trim() || !name.trim() || Number(qtyRequested) <= 0) return;
    addItemMutation.mutate();
  };

  const previewReq = isPreviewMode
    ? PREVIEW_REQUESTS.find((r) => r.id === id) ?? PREVIEW_REQUESTS[0]
    : undefined;
  const requestData = isPreviewMode ? previewReq : detailQuery.data;

  if (!isPreviewMode && detailQuery.isLoading) {
    return <LoadingSkeleton rows={6} />;
  }

  if (!requestData || (!isPreviewMode && detailQuery.isError)) {
    return (
      <ErrorState
        message={detailQuery.error instanceof Error ? detailQuery.error.message : 'Request not found.'}
        onRetry={() => detailQuery.refetch()}
      />
    );
  }

  const req = requestData;
  const totalRequested = req.items.reduce((s, i) => s + i.quantity_requested, 0);
  const totalFulfilled = req.items.reduce((s, i) => s + i.quantity_fulfilled, 0);

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${req.title} (${req.request_number})`}
        description={`Required by ${formatDate(req.needed_by)} · Created ${formatDateTime(req.created_at)}`}
        breadcrumbs={[
          { label: 'Operations', to: '/' },
          { label: 'Shelter Requests', to: '/requests' },
          { label: req.request_number },
        ]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <PriorityIndicator priority={req.priority} />
            <StatusBadge value={req.status} />
            {req.status === RequestStatus.DRAFT && (
              <Button
                size="sm"
                isLoading={submitMutation.isPending}
                onClick={() => submitMutation.mutate()}
                icon={<Send className="h-3.5 w-3.5" />}
              >
                Submit
              </Button>
            )}
            {req.status === RequestStatus.SUBMITTED && (
              <Button
                size="sm"
                isLoading={approveMutation.isPending}
                onClick={() => approveMutation.mutate()}
                icon={<Check className="h-3.5 w-3.5" />}
              >
                Approve
              </Button>
            )}
            {req.status !== RequestStatus.CANCELLED && req.status !== RequestStatus.FULFILLED && (
              <Button
                size="sm"
                variant="danger"
                onClick={() => setCancelOpen(true)}
                icon={<XCircle className="h-3.5 w-3.5" />}
              >
                Cancel
              </Button>
            )}
          </div>
        }
      />

      {totalRequested > 0 && (
        <SectionPanel title="Overall Request Fulfillment">
          <ProgressIndicator
            value={totalFulfilled}
            max={totalRequested}
            tone="teal"
            label={`${formatNumber(totalFulfilled)} of ${formatNumber(totalRequested)} requested units fulfilled (${formatNumber(Math.max(0, totalRequested - totalFulfilled))} outstanding)`}
          />
        </SectionPanel>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <DetailPanel
          title="Delivery & Contact"
          rows={[
            { label: 'Contact', value: req.contact_name || '—' },
            { label: 'Phone', value: req.contact_phone || '—' },
            { label: 'Email', value: req.contact_email || '—' },
            { label: 'Delivery Address', value: req.delivery_address || '—' },
            { label: 'Instructions', value: req.delivery_instructions || '—' },
            { label: 'Approved At', value: formatDateTime(req.approved_at) },
          ]}
        />

        <div className="lg:col-span-2">
          <SectionPanel title="Add Requested Item">
            <form onSubmit={handleAddItem} className="grid gap-3 sm:grid-cols-5 items-end">
              <Field label="SKU" required>
                <Input
                  required
                  value={sku}
                  onChange={(e) => setSku(e.target.value)}
                  placeholder="BLK-WOOL-01"
                  className="font-mono"
                />
              </Field>
              <Field label="Item Name" required className="sm:col-span-2">
                <Input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Thermal Wool Blanket"
                />
              </Field>
              <Field label="Category">
                <Select value={category} onChange={(e) => setCategory(e.target.value)}>
                  {Object.values(ItemCategory).map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </Select>
              </Field>
              <div className="grid grid-cols-2 gap-2">
                <Field label="Qty" required>
                  <Input
                    required
                    type="number"
                    min={1}
                    value={qtyRequested}
                    onChange={(e) => setQtyRequested(e.target.value)}
                  />
                </Field>
                <Field label="Unit">
                  <Select value={uom} onChange={(e) => setUom(e.target.value)}>
                    {Object.values(UnitOfMeasure).map((u) => (
                      <option key={u} value={u}>
                        {u}
                      </option>
                    ))}
                  </Select>
                </Field>
              </div>
              <div className="sm:col-span-5 flex justify-end">
                <Button
                  type="submit"
                  size="sm"
                  isLoading={addItemMutation.isPending}
                  icon={<Plus className="h-3.5 w-3.5" />}
                >
                  Add Item
                </Button>
              </div>
            </form>
          </SectionPanel>
        </div>
      </div>

      <SectionPanel title={`Requested Line Items (${req.items.length})`}>
        {req.items.length === 0 ? (
          <p className="text-sm text-ink-muted">No items on this request yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-border text-xs text-ink-muted">
                  <th className="py-2 pr-4">SKU</th>
                  <th className="py-2 pr-4">Item</th>
                  <th className="py-2 pr-4 text-right">Requested</th>
                  <th className="py-2 pr-4 text-right">Allocated</th>
                  <th className="py-2 pr-4 text-right">Fulfilled</th>
                  <th className="py-2 pr-4 text-right">Outstanding</th>
                  <th className="py-2 pr-4 w-40">Progress</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {req.items.map((item) => {
                  const outstanding = Math.max(0, item.quantity_requested - item.quantity_fulfilled);
                  return (
                    <tr key={item.id}>
                      <td className="py-2.5 pr-4 font-mono text-xs">{item.sku}</td>
                      <td className="py-2.5 pr-4">
                        <p className="font-medium text-ink">{item.name}</p>
                        <p className="text-xs text-ink-muted">
                          {item.category || 'uncategorized'} · {item.unit_of_measure}
                        </p>
                      </td>
                      <td className="py-2.5 pr-4 text-right tabular-nums">
                        {formatNumber(item.quantity_requested)}
                      </td>
                      <td className="py-2.5 pr-4 text-right tabular-nums text-primary-700">
                        {formatNumber(item.quantity_allocated)}
                      </td>
                      <td className="py-2.5 pr-4 text-right tabular-nums text-success-700 font-medium">
                        {formatNumber(item.quantity_fulfilled)}
                      </td>
                      <td className="py-2.5 pr-4 text-right tabular-nums">
                        {formatNumber(outstanding)}
                      </td>
                      <td className="py-2.5 pr-4">
                        <ProgressIndicator
                          value={item.quantity_fulfilled}
                          max={item.quantity_requested}
                          tone={item.is_fulfilled ? 'success' : 'primary'}
                        />
                      </td>
                      <td className="py-2.5 text-right">
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={req.status !== RequestStatus.DRAFT || removeItemMutation.isPending}
                          onClick={() => removeItemMutation.mutate(item.id)}
                          icon={<Trash2 className="h-3.5 w-3.5" />}
                        >
                          Remove
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </SectionPanel>

      <ConfirmDialog
        open={cancelOpen}
        title="Cancel Request"
        description={`Cancel shelter request ${req.request_number}.`}
        confirmLabel="Confirm Cancellation"
        requireReason
        reasonLabel="Cancellation Reason"
        isLoading={cancelMutation.isPending}
        onConfirm={(reason) => cancelMutation.mutate(reason)}
        onCancel={() => setCancelOpen(false)}
      />
    </div>
  );
}
