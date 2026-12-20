import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Check, Lock, RefreshCw, Truck, XCircle } from 'lucide-react';
import { allocationsApi, deliveriesApi } from '@/shared/api/endpoints';
import { AllocationStatus } from '@/shared/constants/enums';
import {
  Button,
  ConfirmDialog,
  DetailPanel,
  ErrorState,
  Field,
  Input,
  LoadingSkeleton,
  Modal,
  PageHeader,
  ProgressIndicator,
  SectionPanel,
  StatusBadge,
  Timeline,
  useToast,
} from '@/shared/components';
import { formatDateTime, formatNumber, shortUuid } from '@/shared/utils/format';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { PREVIEW_ALLOCATIONS_DETAIL } from '@/shared/preview/previewData';

const ALLOCATION_STAGES = [
  AllocationStatus.PROPOSED,
  AllocationStatus.APPROVED,
  AllocationStatus.RESERVED,
  AllocationStatus.FULFILLED,
];

export function AllocationDetailPage() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { isPreviewMode } = useAuth();

  const [fulfillQty, setFulfillQty] = useState('1');
  const [reasonModal, setReasonModal] = useState<'reject' | 'cancel' | null>(null);
  const [deliveryModalOpen, setDeliveryModalOpen] = useState(false);
  const [deliveryAddress, setDeliveryAddress] = useState('');
  const [pickupLocation, setPickupLocation] = useState('');

  const detailQuery = useQuery({
    queryKey: ['allocations', 'detail', id],
    queryFn: () => allocationsApi.get(id),
    enabled: Boolean(id) && !isPreviewMode,
  });

  const refresh = () => queryClient.invalidateQueries({ queryKey: ['allocations'] });

  const approveMutation = useMutation({
    mutationFn: () => allocationsApi.approve(id),
    onSuccess: (res) => {
      toast.success('Allocation approved', res.message);
      refresh();
    },
    onError: (err) => toast.error('Approval failed', err instanceof Error ? err.message : undefined),
  });

  const reserveMutation = useMutation({
    mutationFn: () => allocationsApi.reserve(id),
    onSuccess: (res) => {
      toast.success('Inventory reserved', res.message);
      queryClient.invalidateQueries({ queryKey: ['inventory'] });
      refresh();
    },
    onError: (err) => toast.error('Reservation failed', err instanceof Error ? err.message : undefined),
  });

  const revalidateMutation = useMutation({
    mutationFn: () => allocationsApi.revalidate(id),
    onSuccess: (res) => {
      if (res.valid === false) {
        toast.warning('Revalidation found issues', res.issues?.join(', '));
      } else {
        toast.success('Allocation revalidated');
      }
    },
    onError: (err) => toast.error('Revalidation failed', err instanceof Error ? err.message : undefined),
  });

  const fulfillMutation = useMutation({
    mutationFn: () => allocationsApi.fulfill(id, Number(fulfillQty)),
    onSuccess: () => {
      toast.success('Fulfillment recorded');
      refresh();
    },
    onError: (err) => toast.error('Fulfillment failed', err instanceof Error ? err.message : undefined),
  });

  const reasonMutation = useMutation<unknown, Error, string>({
    mutationFn: async (reason: string) => {
      if (reasonModal === 'reject') {
        await allocationsApi.reject(id, reason);
      } else {
        await allocationsApi.cancel(id, reason);
      }
    },
    onSuccess: () => {
      toast.success(reasonModal === 'reject' ? 'Allocation rejected' : 'Allocation cancelled');
      setReasonModal(null);
      refresh();
    },
    onError: (err) => toast.error('Action failed', err.message),
  });

  const createDeliveryMutation = useMutation({
    mutationFn: () =>
      deliveriesApi.create({
        allocation_id: id,
        quantity: detailQuery.data!.quantity - detailQuery.data!.quantity_fulfilled,
        unit_of_measure: detailQuery.data!.unit_of_measure,
        pickup_location: pickupLocation.trim() || undefined,
        delivery_address: deliveryAddress.trim(),
      }),
    onSuccess: (res) => {
      toast.success('Delivery task created');
      setDeliveryModalOpen(false);
      navigate(`/deliveries/${res.task_id}`);
    },
    onError: (err) =>
      toast.error('Could not create delivery task', err instanceof Error ? err.message : undefined),
  });

  const previewAlloc = isPreviewMode
    ? PREVIEW_ALLOCATIONS_DETAIL.find((a) => a.id === id) ?? PREVIEW_ALLOCATIONS_DETAIL[0]
    : undefined;
  const allocData = isPreviewMode ? previewAlloc : detailQuery.data;

  if (!isPreviewMode && detailQuery.isLoading) {
    return <LoadingSkeleton rows={6} />;
  }

  if (!allocData || (!isPreviewMode && detailQuery.isError)) {
    return (
      <ErrorState
        message={detailQuery.error instanceof Error ? detailQuery.error.message : 'Allocation not found.'}
        onRetry={() => detailQuery.refetch()}
      />
    );
  }

  const a = allocData;
  const stageIdx =
    a.status === AllocationStatus.PARTIALLY_FULFILLED
      ? 2
      : ALLOCATION_STAGES.indexOf(a.status as typeof ALLOCATION_STAGES[number]);

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Allocation ${shortUuid(a.id)}`}
        description={`${formatNumber(a.quantity)} ${a.unit_of_measure} · Batch ${shortUuid(a.batch_id)} → Request ${shortUuid(a.request_id)}`}
        breadcrumbs={[
          { label: 'Operations', to: '/' },
          { label: 'Allocations', to: '/allocations' },
          { label: shortUuid(a.id) },
        ]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge value={a.status} />
            <Button
              size="sm"
              variant="outline"
              isLoading={revalidateMutation.isPending}
              onClick={() => revalidateMutation.mutate()}
              icon={<RefreshCw className="h-3.5 w-3.5" />}
            >
              Revalidate
            </Button>
            {a.status === AllocationStatus.PROPOSED && (
              <Button
                size="sm"
                isLoading={approveMutation.isPending}
                onClick={() => approveMutation.mutate()}
                icon={<Check className="h-3.5 w-3.5" />}
              >
                Approve
              </Button>
            )}
            {a.status === AllocationStatus.APPROVED && (
              <Button
                size="sm"
                isLoading={reserveMutation.isPending}
                onClick={() => reserveMutation.mutate()}
                icon={<Lock className="h-3.5 w-3.5" />}
              >
                Reserve Stock
              </Button>
            )}
            {(a.status === AllocationStatus.RESERVED ||
              a.status === AllocationStatus.PARTIALLY_FULFILLED) && (
              <Button
                size="sm"
                onClick={() => setDeliveryModalOpen(true)}
                icon={<Truck className="h-3.5 w-3.5" />}
              >
                Create Delivery Task
              </Button>
            )}
            {(a.status === AllocationStatus.PROPOSED || a.status === AllocationStatus.APPROVED) && (
              <Button size="sm" variant="outline" onClick={() => setReasonModal('reject')}>
                Reject
              </Button>
            )}
            {a.status !== AllocationStatus.FULFILLED &&
              a.status !== AllocationStatus.CANCELLED &&
              a.status !== AllocationStatus.REJECTED && (
                <Button
                  size="sm"
                  variant="danger"
                  onClick={() => setReasonModal('cancel')}
                  icon={<XCircle className="h-3.5 w-3.5" />}
                >
                  Cancel
                </Button>
              )}
          </div>
        }
      />

      <div className="rounded-xl border border-border bg-surface px-5 py-3.5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          {ALLOCATION_STAGES.map((stage, idx) => {
            const reached = stageIdx >= idx;
            return (
              <div key={stage} className="flex items-center gap-2">
                <span
                  className={`inline-flex h-5 w-5 items-center justify-center rounded-full text-[11px] font-semibold ${
                    reached ? 'bg-primary-600 text-white' : 'bg-surface-muted text-ink-muted'
                  }`}
                >
                  {idx + 1}
                </span>
                <span className={reached ? 'font-semibold text-ink' : 'text-ink-muted'}>{stage}</span>
                {idx < ALLOCATION_STAGES.length - 1 && (
                  <span className="hidden sm:inline text-border-strong">——</span>
                )}
              </div>
            );
          })}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <DetailPanel
          title="Allocation Links & Quantities"
          rows={[
            {
              label: 'Inventory Batch',
              value: (
                <Link to={`/inventory/${a.batch_id}`} className="font-mono text-xs text-primary-700 hover:underline">
                  {shortUuid(a.batch_id)}
                </Link>
              ),
            },
            {
              label: 'Shelter Request',
              value: (
                <Link to={`/requests/${a.request_id}`} className="font-mono text-xs text-primary-700 hover:underline">
                  {shortUuid(a.request_id)}
                </Link>
              ),
            },
            { label: 'Proposal ID', value: <span className="font-mono text-xs">{shortUuid(a.proposal_id)}</span> },
            { label: 'Allocated Quantity', value: <span className="font-mono">{formatNumber(a.quantity)} {a.unit_of_measure}</span> },
            { label: 'Fulfilled Quantity', value: <span className="font-mono">{formatNumber(a.quantity_fulfilled)}</span> },
            { label: 'Approved At', value: formatDateTime(a.approved_at) },
            { label: 'Reserved At', value: formatDateTime(a.reserved_at) },
            { label: 'Expires At', value: formatDateTime(a.expires_at) },
          ]}
          footer={
            <ProgressIndicator
              value={a.quantity_fulfilled}
              max={a.quantity}
              tone="success"
              label="Fulfillment progress"
            />
          }
        />

        <div className="lg:col-span-2 space-y-6">
          {(a.status === AllocationStatus.RESERVED ||
            a.status === AllocationStatus.PARTIALLY_FULFILLED) && (
            <SectionPanel
              title="Direct Fulfillment"
              description="Record fulfilled quantity against this reserved allocation."
            >
              <div className="flex items-end gap-3">
                <div className="w-40">
                  <Field label="Quantity Fulfilled">
                    <Input
                      type="number"
                      min={1}
                      max={a.quantity - a.quantity_fulfilled}
                      value={fulfillQty}
                      onChange={(e) => setFulfillQty(e.target.value)}
                    />
                  </Field>
                </div>
                <Button isLoading={fulfillMutation.isPending} onClick={() => fulfillMutation.mutate()}>
                  Record Fulfillment
                </Button>
              </div>
            </SectionPanel>
          )}

          <SectionPanel title="Allocation Lifecycle Timeline">
            <Timeline entries={a.status_history} />
          </SectionPanel>
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(reasonModal)}
        title={reasonModal === 'reject' ? 'Reject Allocation' : 'Cancel Allocation'}
        description={
          reasonModal === 'reject'
            ? 'Rejecting this allocation records the reason in status history.'
            : 'Cancelling a reserved allocation releases unfulfilled stock back to available inventory.'
        }
        confirmLabel={reasonModal === 'reject' ? 'Confirm Rejection' : 'Confirm Cancellation'}
        requireReason
        isLoading={reasonMutation.isPending}
        onConfirm={(reason) => reasonMutation.mutate(reason)}
        onCancel={() => setReasonModal(null)}
      />

      <Modal
        open={deliveryModalOpen}
        title="Create Delivery Task"
        onClose={() => setDeliveryModalOpen(false)}
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!deliveryAddress.trim()) return;
            createDeliveryMutation.mutate();
          }}
          className="space-y-4"
        >
          <Field label="Pickup Location">
            <Input
              value={pickupLocation}
              onChange={(e) => setPickupLocation(e.target.value)}
              placeholder="Central Warehouse Bay 2"
            />
          </Field>
          <Field label="Delivery Address" required>
            <Input
              required
              value={deliveryAddress}
              onChange={(e) => setDeliveryAddress(e.target.value)}
              placeholder="450 Shelter Ave, Ward 4"
            />
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDeliveryModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={createDeliveryMutation.isPending}>
              Create Delivery Task
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
