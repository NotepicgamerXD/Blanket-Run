import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { deliveriesApi, volunteersApi } from '@/shared/api/endpoints';
import { DeliveryStatus } from '@/shared/constants/enums';
import {
  Button,
  ConfirmDialog,
  DetailPanel,
  ErrorState,
  Field,
  Input,
  LoadingSkeleton,
  PageHeader,
  ProgressIndicator,
  SectionPanel,
  Select,
  StatusBadge,
  Timeline,
  useToast,
} from '@/shared/components';
import { formatDateTime, formatNumber, shortUuid } from '@/shared/utils/format';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { PREVIEW_DELIVERIES_DETAIL, PREVIEW_VOLUNTEERS_LIST } from '@/shared/preview/previewData';

type DeliveryAction =
  | 'assign'
  | 'accept'
  | 'reject_assignment'
  | 'pickup'
  | 'deliver'
  | 'fail'
  | 'discrepancy'
  | 'return'
  | 'confirm_return'
  | 'reassign'
  | 'cancel';

export function DeliveryDetailPage() {
  const { id = '' } = useParams();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { isPreviewMode } = useAuth();

  const [action, setAction] = useState<DeliveryAction>('assign');
  const [volunteerId, setVolunteerId] = useState('');
  const [quantity, setQuantity] = useState('1');
  const [reason, setReason] = useState('');
  const [returnCondition, setReturnCondition] = useState<'good' | 'damaged' | 'expired'>('good');
  const [confirmOpen, setConfirmOpen] = useState(false);

  const taskQuery = useQuery({
    queryKey: ['deliveries', 'detail', id],
    queryFn: () => deliveriesApi.get(id),
    enabled: Boolean(id) && !isPreviewMode,
  });

  const volunteersQuery = useQuery({
    queryKey: ['volunteers', 'for-assign'],
    queryFn: () => volunteersApi.list({ page: 1, page_size: 100 }),
    enabled: !isPreviewMode,
  });

  const actionMutation = useMutation({
    mutationFn: async () => {
      const qty = Number(quantity);
      switch (action) {
        case 'assign':
          return deliveriesApi.assign(id, volunteerId.trim());
        case 'accept':
          return deliveriesApi.acceptReject(id, true);
        case 'reject_assignment':
          return deliveriesApi.acceptReject(id, false, reason.trim());
        case 'pickup':
          return deliveriesApi.pickup(id, qty);
        case 'deliver':
          return deliveriesApi.deliver(id, qty);
        case 'fail':
          return deliveriesApi.fail(id, reason.trim(), qty);
        case 'discrepancy':
          return deliveriesApi.discrepancy(id, reason.trim(), qty);
        case 'return':
          return deliveriesApi.initiateReturn(id, qty, reason.trim());
        case 'confirm_return':
          return deliveriesApi.confirmReturn(id, qty, returnCondition);
        case 'reassign':
          return deliveriesApi.reassign(id, volunteerId.trim(), reason.trim());
        case 'cancel':
          return deliveriesApi.cancel(id, reason.trim());
      }
    },
    onSuccess: (res) => {
      toast.success('Delivery task updated', res.message);
      setConfirmOpen(false);
      setReason('');
      queryClient.invalidateQueries({ queryKey: ['deliveries'] });
      queryClient.invalidateQueries({ queryKey: ['inventory'] });
    },
    onError: (err) => toast.error('Action failed', err instanceof Error ? err.message : undefined),
  });

  const isSensitiveAction =
    action === 'fail' ||
    action === 'cancel' ||
    action === 'return' ||
    action === 'confirm_return';

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (isSensitiveAction) {
      setConfirmOpen(true);
    } else {
      actionMutation.mutate();
    }
  };

  const previewTask = isPreviewMode
    ? PREVIEW_DELIVERIES_DETAIL.find((t) => t.id === id) ?? PREVIEW_DELIVERIES_DETAIL[0]
    : undefined;
  const taskData = isPreviewMode ? previewTask : taskQuery.data;

  if (!isPreviewMode && taskQuery.isLoading) {
    return <LoadingSkeleton rows={6} />;
  }

  if (!taskData || (!isPreviewMode && taskQuery.isError)) {
    return (
      <ErrorState
        message={taskQuery.error instanceof Error ? taskQuery.error.message : 'Delivery task not found.'}
        onRetry={() => taskQuery.refetch()}
      />
    );
  }

  const t = taskData;
  const needsVolunteer = action === 'assign' || action === 'reassign';
  const needsQty =
    action === 'pickup' ||
    action === 'deliver' ||
    action === 'fail' ||
    action === 'discrepancy' ||
    action === 'return' ||
    action === 'confirm_return';
  const needsReason =
    action === 'reject_assignment' ||
    action === 'fail' ||
    action === 'discrepancy' ||
    action === 'return' ||
    action === 'reassign' ||
    action === 'cancel';

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Delivery Task ${shortUuid(t.id)}`}
        description={`Allocation ${shortUuid(t.allocation_id)} · ${formatNumber(t.quantity)} ${t.unit_of_measure}`}
        breadcrumbs={[
          { label: 'Operations', to: '/' },
          { label: 'Deliveries', to: '/deliveries' },
          { label: shortUuid(t.id) },
        ]}
        actions={<StatusBadge value={t.status} />}
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <DetailPanel
          title="Custody & Route Metadata"
          rows={[
            {
              label: 'Allocation',
              value: (
                <Link to={`/allocations/${t.allocation_id}`} className="font-mono text-xs text-primary-700 hover:underline">
                  {shortUuid(t.allocation_id)}
                </Link>
              ),
            },
            { label: 'Pickup Location', value: t.pickup_location || '—' },
            { label: 'Delivery Address', value: t.delivery_address },
            { label: 'Assigned Volunteer', value: <span className="font-mono text-xs">{shortUuid(t.assigned_volunteer_id)}</span> },
            { label: 'Picked Up', value: <span className="font-mono">{formatNumber(t.quantity_picked_up)}</span> },
            { label: 'Delivered', value: <span className="font-mono text-success-700 font-semibold">{formatNumber(t.quantity_delivered)}</span> },
            { label: 'Returned', value: <span className="font-mono">{formatNumber(t.quantity_returned)}</span> },
            { label: 'Failed', value: <span className="font-mono text-danger-700">{formatNumber(t.quantity_failed)}</span> },
            { label: 'Picked Up At', value: formatDateTime(t.picked_up_at) },
            { label: 'Delivered At', value: formatDateTime(t.delivered_at) },
          ]}
          footer={
            <div className="space-y-2">
              <ProgressIndicator
                value={t.quantity_picked_up}
                max={t.quantity}
                tone="primary"
                label="Pickup progress"
              />
              <ProgressIndicator
                value={t.quantity_delivered}
                max={t.quantity}
                tone="success"
                label="Delivery progress"
              />
            </div>
          }
        />

        <div className="lg:col-span-2 space-y-6">
          {t.status !== DeliveryStatus.DELIVERED &&
            t.status !== DeliveryStatus.CANCELLED &&
            t.status !== DeliveryStatus.RETURNED && (
              <SectionPanel title="Dispatch & Field Actions">
                <form onSubmit={handleSubmit} className="grid gap-4 sm:grid-cols-2">
                  <Field label="Action">
                    <Select
                      value={action}
                      onChange={(e) => setAction(e.target.value as DeliveryAction)}
                    >
                      <option value="assign">Assign Volunteer</option>
                      <option value="accept">Volunteer: Accept Task</option>
                      <option value="reject_assignment">Volunteer: Reject Assignment</option>
                      <option value="pickup">Confirm Pickup</option>
                      <option value="deliver">Confirm Delivery</option>
                      <option value="discrepancy">Report Discrepancy</option>
                      <option value="fail">Report Failure</option>
                      <option value="return">Initiate Return</option>
                      <option value="confirm_return">Confirm Return</option>
                      <option value="reassign">Reassign Volunteer</option>
                      <option value="cancel">Cancel Task</option>
                    </Select>
                  </Field>

                  {needsVolunteer && (
                    <Field label="Volunteer" required>
                      <Select
                        required
                        value={volunteerId}
                        onChange={(e) => setVolunteerId(e.target.value)}
                      >
                        <option value="">Select volunteer…</option>
                        {(isPreviewMode ? PREVIEW_VOLUNTEERS_LIST : (volunteersQuery.data?.items ?? [])).map((v) => (
                          <option key={v.id} value={v.user_id}>
                            {v.full_name} ({v.status})
                          </option>
                        ))}
                      </Select>
                    </Field>
                  )}

                  {needsQty && (
                    <Field label="Quantity" required>
                      <Input
                        required
                        type="number"
                        min={action === 'fail' ? 0 : 1}
                        max={t.quantity}
                        value={quantity}
                        onChange={(e) => setQuantity(e.target.value)}
                      />
                    </Field>
                  )}

                  {action === 'confirm_return' && (
                    <Field label="Returned Condition">
                      <Select
                        value={returnCondition}
                        onChange={(e) =>
                          setReturnCondition(e.target.value as 'good' | 'damaged' | 'expired')
                        }
                      >
                        <option value="good">Good (restock available)</option>
                        <option value="damaged">Damaged</option>
                        <option value="expired">Expired</option>
                      </Select>
                    </Field>
                  )}

                  {needsReason && (
                    <Field label="Reason" required className="sm:col-span-2">
                      <Input
                        required
                        value={reason}
                        onChange={(e) => setReason(e.target.value)}
                        placeholder="Provide operational context"
                      />
                    </Field>
                  )}

                  <div className="sm:col-span-2 flex justify-end">
                    <Button
                      type="submit"
                      variant={isSensitiveAction ? 'danger' : 'primary'}
                      disabled={isPreviewMode}
                      isLoading={actionMutation.isPending}
                    >
                      Execute Action
                    </Button>
                  </div>
                </form>
              </SectionPanel>
            )}

          <SectionPanel title="Custody & Handover History">
            <Timeline entries={t.status_history} />
          </SectionPanel>
        </div>
      </div>

      <ConfirmDialog
        open={confirmOpen}
        title={`Confirm ${action.replace(/_/g, ' ')}`}
        description={`Apply '${action.replace(/_/g, ' ')}' to delivery task ${shortUuid(t.id)}${reason ? ` (${reason})` : ''}.`}
        confirmLabel="Confirm Action"
        isLoading={actionMutation.isPending}
        onConfirm={() => actionMutation.mutate()}
        onCancel={() => setConfirmOpen(false)}
      />
    </div>
  );
}
