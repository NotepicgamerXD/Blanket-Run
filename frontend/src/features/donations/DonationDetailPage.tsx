import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useParams } from 'react-router-dom';
import { CheckCircle2, Plus, XCircle } from 'lucide-react';
import { donationsApi } from '@/shared/api/endpoints';
import { DonationStatus, ItemCategory, UnitOfMeasure } from '@/shared/constants/enums';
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
  SectionPanel,
  Select,
  StatusBadge,
  useToast,
} from '@/shared/components';
import { formatDateTime, formatNumber } from '@/shared/utils/format';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { PREVIEW_DONATIONS_DETAIL } from '@/shared/preview/previewData';

interface ReceiveRowState {
  quantity_received: number;
  condition_notes: string;
  is_damaged: boolean;
  is_expired: boolean;
}

const INTAKE_STAGES = [
  DonationStatus.PENDING,
  DonationStatus.SCHEDULED,
  DonationStatus.IN_TRANSIT,
  DonationStatus.RECEIVED,
  DonationStatus.VERIFIED,
];

export function DonationDetailPage() {
  const { id = '' } = useParams();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { isPreviewMode } = useAuth();

  const [sku, setSku] = useState('');
  const [itemName, setItemName] = useState('');
  const [category, setCategory] = useState<string>(ItemCategory.BLANKETS);
  const [uom, setUom] = useState<string>(UnitOfMeasure.EACH);
  const [qtyPledged, setQtyPledged] = useState('10');

  const [nextStatus, setNextStatus] = useState<string>(DonationStatus.SCHEDULED);
  const [cancelOpen, setCancelOpen] = useState(false);

  const [receiveDraft, setReceiveDraft] = useState<Record<string, ReceiveRowState>>({});

  const detailQuery = useQuery({
    queryKey: ['donations', 'detail', id],
    queryFn: () => donationsApi.get(id),
    enabled: Boolean(id) && !isPreviewMode,
  });

  const refresh = () => queryClient.invalidateQueries({ queryKey: ['donations'] });

  const addItemMutation = useMutation({
    mutationFn: () =>
      donationsApi.addItem(id, {
        sku: sku.trim(),
        name: itemName.trim(),
        unit_of_measure: uom,
        quantity_pledged: Number(qtyPledged),
        category,
      }),
    onSuccess: () => {
      toast.success('Donation item added');
      setSku('');
      setItemName('');
      setQtyPledged('10');
      refresh();
    },
    onError: (err) => toast.error('Could not add item', err instanceof Error ? err.message : undefined),
  });

  const statusMutation = useMutation({
    mutationFn: (status: string) => donationsApi.updateStatus(id, status),
    onSuccess: (res) => {
      toast.success('Status updated', res.message);
      refresh();
    },
    onError: (err) => toast.error('Status update failed', err instanceof Error ? err.message : undefined),
  });

  const cancelMutation = useMutation({
    mutationFn: (reason: string) => donationsApi.cancel(id, reason),
    onSuccess: () => {
      toast.success('Donation cancelled');
      setCancelOpen(false);
      refresh();
    },
    onError: (err) => toast.error('Cancel failed', err instanceof Error ? err.message : undefined),
  });

  const receiveMutation = useMutation({
    mutationFn: () => {
      const items = (detailQuery.data?.items ?? []).map((item) => {
        const draft = receiveDraft[item.id];
        return {
          item_id: item.id,
          quantity_received: draft?.quantity_received ?? item.quantity_pledged,
          condition_notes: draft?.condition_notes || undefined,
          is_damaged: draft?.is_damaged ?? false,
          is_expired: draft?.is_expired ?? false,
        };
      });
      return donationsApi.receive(id, { items });
    },
    onSuccess: (res) => {
      toast.success('Donation verified & inventory batches created', res.message);
      queryClient.invalidateQueries({ queryKey: ['inventory'] });
      refresh();
    },
    onError: (err) => toast.error('Verification failed', err instanceof Error ? err.message : undefined),
  });

  const handleAddItem = (e: FormEvent) => {
    e.preventDefault();
    if (!sku.trim() || !itemName.trim() || Number(qtyPledged) <= 0) return;
    addItemMutation.mutate();
  };

  const previewDonation = isPreviewMode
    ? PREVIEW_DONATIONS_DETAIL.find((d) => d.id === id) ?? PREVIEW_DONATIONS_DETAIL[0]
    : undefined;
  const donationData = isPreviewMode ? previewDonation : detailQuery.data;

  if (!isPreviewMode && detailQuery.isLoading) {
    return <LoadingSkeleton rows={6} />;
  }

  if (!donationData || (!isPreviewMode && detailQuery.isError)) {
    return (
      <ErrorState
        message={detailQuery.error instanceof Error ? detailQuery.error.message : 'Donation not found.'}
        onRetry={() => detailQuery.refetch()}
      />
    );
  }

  const donation = donationData;
  const activeStageIdx = INTAKE_STAGES.indexOf(donation.status as typeof INTAKE_STAGES[number]);

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${donation.title} (${donation.donation_number})`}
        description={`Created ${formatDateTime(donation.created_at)} · Donor: ${donation.donor_name || 'Unspecified'}`}
        breadcrumbs={[
          { label: 'Operations', to: '/' },
          { label: 'Donations', to: '/donations' },
          { label: donation.donation_number },
        ]}
        actions={
          <div className="flex items-center gap-2">
            <PriorityIndicator priority={donation.priority} />
            <StatusBadge value={donation.status} />
            {donation.status !== DonationStatus.CANCELLED &&
              donation.status !== DonationStatus.VERIFIED && (
                <Button
                  variant="danger"
                  size="sm"
                  onClick={() => setCancelOpen(true)}
                  icon={<XCircle className="h-3.5 w-3.5" />}
                >
                  Cancel Donation
                </Button>
              )}
          </div>
        }
      />

      {/* Intake Pipeline Stepper */}
      <div className="rounded-xl border border-border bg-surface px-5 py-3.5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          {INTAKE_STAGES.map((stage, idx) => {
            const reached = activeStageIdx >= idx;
            return (
              <div key={stage} className="flex items-center gap-2">
                <span
                  className={`inline-flex h-5 w-5 items-center justify-center rounded-full text-[11px] font-semibold ${
                    reached
                      ? 'bg-teal-600 text-white'
                      : 'bg-surface-muted text-ink-muted'
                  }`}
                >
                  {idx + 1}
                </span>
                <span className={reached ? 'font-semibold text-ink' : 'text-ink-muted'}>
                  {stage.replace(/_/g, ' ')}
                </span>
                {idx < INTAKE_STAGES.length - 1 && (
                  <span className="hidden sm:inline text-border-strong">——</span>
                )}
              </div>
            );
          })}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <DetailPanel
          title="Donor & Custody Metadata"
          rows={[
            { label: 'Donor', value: donation.donor_name || '—' },
            { label: 'Organization', value: donation.donor_organization || '—' },
            { label: 'Email', value: donation.donor_email || '—' },
            { label: 'Phone', value: donation.donor_phone || '—' },
            { label: 'Pickup Address', value: donation.pickup_address || '—' },
            { label: 'Pickup Contact', value: donation.pickup_contact_name || '—' },
            { label: 'Received At', value: formatDateTime(donation.received_at) },
            { label: 'Verified At', value: formatDateTime(donation.verified_at) },
          ]}
        />

        <div className="lg:col-span-2 space-y-6">
          <SectionPanel title="Workflow Transition" description="Update donation logistics status.">
            <div className="flex flex-wrap items-end gap-3">
              <div className="w-56">
                <Field label="Target Status">
                  <Select value={nextStatus} onChange={(e) => setNextStatus(e.target.value)}>
                    {Object.values(DonationStatus).map((st) => (
                      <option key={st} value={st}>
                        {st.replace(/_/g, ' ')}
                      </option>
                    ))}
                  </Select>
                </Field>
              </div>
              <Button
                variant="secondary"
                isLoading={statusMutation.isPending}
                onClick={() => statusMutation.mutate(nextStatus)}
              >
                Update Status
              </Button>
            </div>
          </SectionPanel>

          <SectionPanel
            title="Add Donation Line Item"
            description="Declare pledged SKUs and quantities before physical receipt."
          >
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
              <Field label="Name" required className="sm:col-span-2">
                <Input
                  required
                  value={itemName}
                  onChange={(e) => setItemName(e.target.value)}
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
                    value={qtyPledged}
                    onChange={(e) => setQtyPledged(e.target.value)}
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

      <SectionPanel
        title={`Line Items & Verification (${donation.items.length})`}
        description="Good, non-expired verified items automatically create Available InventoryBatches in the warehouse."
        actions={
          donation.items.length > 0 &&
          donation.status !== DonationStatus.VERIFIED &&
          donation.status !== DonationStatus.CANCELLED && (
            <Button
              isLoading={receiveMutation.isPending}
              onClick={() => receiveMutation.mutate()}
              icon={<CheckCircle2 className="h-4 w-4" />}
            >
              Receive & Verify Into Inventory
            </Button>
          )
        }
      >
        {donation.items.length === 0 ? (
          <p className="text-sm text-ink-muted">No items added yet. Use the form above to add items.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-border text-xs text-ink-muted">
                  <th className="py-2 pr-4">SKU</th>
                  <th className="py-2 pr-4">Item</th>
                  <th className="py-2 pr-4 text-right">Pledged</th>
                  <th className="py-2 pr-4 text-right">Verified</th>
                  <th className="py-2 pr-4 text-right">Received Input</th>
                  <th className="py-2 pr-4">Inspection Flags</th>
                  <th className="py-2">Condition Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {donation.items.map((item) => {
                  const row = receiveDraft[item.id] ?? {
                    quantity_received: item.quantity_received || item.quantity_pledged,
                    condition_notes: item.condition_notes ?? '',
                    is_damaged: item.is_damaged,
                    is_expired: item.is_expired,
                  };
                  const updateRow = (patch: Partial<ReceiveRowState>) =>
                    setReceiveDraft((prev) => ({
                      ...prev,
                      [item.id]: { ...row, ...patch },
                    }));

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
                        {formatNumber(item.quantity_pledged)}
                      </td>
                      <td className="py-2.5 pr-4 text-right tabular-nums text-success-700 font-medium">
                        {formatNumber(item.quantity_verified)}
                      </td>
                      <td className="py-2.5 pr-4 text-right">
                        <Input
                          type="number"
                          min={0}
                          value={row.quantity_received}
                          onChange={(e) => updateRow({ quantity_received: Number(e.target.value) })}
                          className="w-24 ml-auto text-right tabular-nums"
                        />
                      </td>
                      <td className="py-2.5 pr-4">
                        <div className="flex items-center gap-3 text-xs">
                          <label className="inline-flex items-center gap-1">
                            <input
                              type="checkbox"
                              checked={row.is_damaged}
                              onChange={(e) => updateRow({ is_damaged: e.target.checked })}
                            />
                            Damaged
                          </label>
                          <label className="inline-flex items-center gap-1">
                            <input
                              type="checkbox"
                              checked={row.is_expired}
                              onChange={(e) => updateRow({ is_expired: e.target.checked })}
                            />
                            Expired
                          </label>
                        </div>
                      </td>
                      <td className="py-2.5">
                        <Input
                          value={row.condition_notes}
                          onChange={(e) => updateRow({ condition_notes: e.target.value })}
                          placeholder="Inspection remarks"
                        />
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
        title="Cancel Donation"
        description={`This will cancel donation ${donation.donation_number}. It cannot be undone.`}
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
