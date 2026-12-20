import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useParams } from 'react-router-dom';
import { Check, PauseCircle, ShieldCheck, XCircle } from 'lucide-react';
import { volunteersApi } from '@/shared/api/endpoints';
import { VolunteerStatus } from '@/shared/constants/enums';
import {
  Button,
  ConfirmDialog,
  DetailPanel,
  ErrorState,
  Field,
  Input,
  LoadingSkeleton,
  PageHeader,
  SectionPanel,
  StatusBadge,
  Timeline,
  useToast,
} from '@/shared/components';
import { formatDateTime } from '@/shared/utils/format';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { PREVIEW_VOLUNTEERS_DETAIL } from '@/shared/preview/previewData';

export function VolunteerDetailPage() {
  const { id = '' } = useParams();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { isPreviewMode } = useAuth();

  const [reasonModal, setReasonModal] = useState<'suspend' | 'deactivate' | null>(null);
  const [availabilityNotes, setAvailabilityNotes] = useState('');
  const [checkQty, setCheckQty] = useState('10');
  const [checkDistance, setCheckDistance] = useState('15');
  const [eligibilityResult, setEligibilityResult] = useState<{
    eligible: boolean;
    reasons?: string[];
  } | null>(null);

  const detailQuery = useQuery({
    queryKey: ['volunteers', 'detail', id],
    queryFn: () => volunteersApi.get(id),
    enabled: Boolean(id) && !isPreviewMode,
  });

  const refresh = () => queryClient.invalidateQueries({ queryKey: ['volunteers'] });

  const activateMutation = useMutation({
    mutationFn: () => volunteersApi.activate(id),
    onSuccess: (res) => {
      toast.success('Volunteer activated', res.message);
      refresh();
    },
    onError: (err) => toast.error('Activation failed', err instanceof Error ? err.message : undefined),
  });

  const availabilityMutation = useMutation({
    mutationFn: (isAvailable: boolean) =>
      volunteersApi.setAvailability(id, isAvailable, availabilityNotes.trim() || undefined),
    onSuccess: (res) => {
      toast.success('Availability updated', res.message);
      refresh();
    },
    onError: (err) => toast.error('Update failed', err instanceof Error ? err.message : undefined),
  });

  const reasonMutation = useMutation<unknown, Error, string>({
    mutationFn: async (reason: string) => {
      if (reasonModal === 'suspend') {
        await volunteersApi.suspend(id, reason);
      } else {
        await volunteersApi.deactivate(id, reason);
      }
    },
    onSuccess: () => {
      toast.success('Volunteer status updated');
      setReasonModal(null);
      refresh();
    },
    onError: (err) => toast.error('Action failed', err.message),
  });

  const eligibilityMutation = useMutation({
    mutationFn: () =>
      volunteersApi.checkEligibility(id, {
        task_quantity: Number(checkQty) || 0,
        delivery_distance_km: Number(checkDistance) || undefined,
      }),
    onSuccess: (res) => setEligibilityResult(res),
    onError: (err) => toast.error('Eligibility check failed', err instanceof Error ? err.message : undefined),
  });

  const previewVol = isPreviewMode
    ? PREVIEW_VOLUNTEERS_DETAIL.find((v) => v.id === id) ?? PREVIEW_VOLUNTEERS_DETAIL[0]
    : undefined;
  const volData = isPreviewMode ? previewVol : detailQuery.data;

  if (!isPreviewMode && detailQuery.isLoading) {
    return <LoadingSkeleton rows={6} />;
  }

  if (!volData || (!isPreviewMode && detailQuery.isError)) {
    return (
      <ErrorState
        message={detailQuery.error instanceof Error ? detailQuery.error.message : 'Volunteer not found.'}
        onRetry={() => detailQuery.refetch()}
      />
    );
  }

  const v = volData;

  return (
    <div className="space-y-6">
      <PageHeader
        title={v.full_name}
        description={`Service Area: ${v.service_area || 'Unspecified'} · ${v.email || 'No email'}`}
        breadcrumbs={[
          { label: 'Operations', to: '/' },
          { label: 'Volunteers', to: '/volunteers' },
          { label: v.full_name },
        ]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge value={v.is_available ? 'available' : 'inactive'} />
            <StatusBadge value={v.status} />
            {(v.status === VolunteerStatus.PENDING ||
              v.status === VolunteerStatus.INACTIVE ||
              v.status === VolunteerStatus.SUSPENDED) && (
              <Button
                size="sm"
                isLoading={activateMutation.isPending}
                onClick={() => activateMutation.mutate()}
                icon={<Check className="h-3.5 w-3.5" />}
              >
                Activate
              </Button>
            )}
            {v.status === VolunteerStatus.ACTIVE && (
              <Button
                size="sm"
                variant="outline"
                onClick={() => setReasonModal('suspend')}
                icon={<PauseCircle className="h-3.5 w-3.5" />}
              >
                Suspend
              </Button>
            )}
            {v.status !== VolunteerStatus.DEACTIVATED && (
              <Button
                size="sm"
                variant="danger"
                onClick={() => setReasonModal('deactivate')}
                icon={<XCircle className="h-3.5 w-3.5" />}
              >
                Deactivate
              </Button>
            )}
          </div>
        }
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <DetailPanel
          title="Profile & Capabilities"
          rows={[
            { label: 'Phone', value: v.phone || '—' },
            {
              label: 'Vehicle',
              value: v.has_vehicle
                ? `${v.vehicle_type || 'Yes'} (${v.vehicle_capacity_kg ?? '—'} kg)`
                : 'None',
            },
            { label: 'Max Distance', value: v.max_distance_km ? `${v.max_distance_km} km` : '—' },
            { label: 'Skills', value: v.skills.length ? v.skills.join(', ') : '—' },
            { label: 'Certifications', value: v.certifications.length ? v.certifications.join(', ') : '—' },
            { label: 'Activated At', value: formatDateTime(v.activated_at) },
          ]}
        />

        <div className="lg:col-span-2 space-y-6">
          {v.status === VolunteerStatus.ACTIVE && (
            <SectionPanel title="Availability Control">
              <div className="flex flex-wrap items-end gap-3">
                <div className="flex-1 min-w-[220px]">
                  <Field label="Availability Notes">
                    <Input
                      value={availabilityNotes}
                      onChange={(e) => setAvailabilityNotes(e.target.value)}
                      placeholder="Available weekdays 9am–6pm"
                    />
                  </Field>
                </div>
                <Button
                  variant={v.is_available ? 'outline' : 'primary'}
                  isLoading={availabilityMutation.isPending}
                  onClick={() => availabilityMutation.mutate(!v.is_available)}
                >
                  {v.is_available ? 'Mark Unavailable' : 'Mark Available'}
                </Button>
              </div>
            </SectionPanel>
          )}

          <SectionPanel title="Task Eligibility Check" description="Verify whether this volunteer qualifies for a specific task.">
            <form
              onSubmit={(e: FormEvent) => {
                e.preventDefault();
                eligibilityMutation.mutate();
              }}
              className="flex flex-wrap items-end gap-3"
            >
              <div className="w-32">
                <Field label="Task Qty">
                  <Input
                    type="number"
                    min={0}
                    value={checkQty}
                    onChange={(e) => setCheckQty(e.target.value)}
                  />
                </Field>
              </div>
              <div className="w-36">
                <Field label="Distance (km)">
                  <Input
                    type="number"
                    min={0}
                    value={checkDistance}
                    onChange={(e) => setCheckDistance(e.target.value)}
                  />
                </Field>
              </div>
              <Button
                type="submit"
                variant="outline"
                isLoading={eligibilityMutation.isPending}
                icon={<ShieldCheck className="h-3.5 w-3.5" />}
              >
                Check Eligibility
              </Button>
            </form>

            {eligibilityResult && (
              <div className="mt-4 flex flex-wrap items-center gap-2 text-xs">
                <StatusBadge value={eligibilityResult.eligible ? 'active' : 'rejected'} />
                <span className="text-ink-muted">
                  {eligibilityResult.reasons?.length
                    ? eligibilityResult.reasons.join('; ')
                    : eligibilityResult.eligible
                      ? 'Volunteer satisfies all active task constraints.'
                      : 'Not eligible.'}
                </span>
              </div>
            )}
          </SectionPanel>

          <SectionPanel title="Status Transition History">
            <Timeline entries={v.status_history} />
          </SectionPanel>
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(reasonModal)}
        title={reasonModal === 'suspend' ? 'Suspend Volunteer' : 'Deactivate Volunteer'}
        description={`Provide a reason to ${reasonModal} ${v.full_name}.`}
        confirmLabel="Confirm"
        requireReason
        isLoading={reasonMutation.isPending}
        onConfirm={(reason) => reasonMutation.mutate(reason)}
        onCancel={() => setReasonModal(null)}
      />
    </div>
  );
}
