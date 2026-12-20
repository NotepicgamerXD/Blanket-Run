import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Plus, Search } from 'lucide-react';
import { volunteersApi } from '@/shared/api/endpoints';
import { VolunteerStatus } from '@/shared/constants/enums';
import {
  Button,
  DataTable,
  Field,
  FilterBar,
  Input,
  Modal,
  PageHeader,
  SectionPanel,
  Select,
  StatusBadge,
  useToast,
  type Column,
} from '@/shared/components';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { VolunteerListItem } from '@/shared/types/api';
import { formatDateTime } from '@/shared/utils/format';
import { PREVIEW_VOLUNTEERS_LIST } from '@/shared/preview/previewData';

export function VolunteersPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { activeOrganizationId, user, isPreviewMode } = useAuth();

  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [availabilityFilter, setAvailabilityFilter] = useState('');
  const [createOpen, setCreateOpen] = useState(false);

  const [userId, setUserId] = useState(user?.user_id || '');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [serviceArea, setServiceArea] = useState('');
  const [skillsText, setSkillsText] = useState('');
  const [hasVehicle, setHasVehicle] = useState(false);
  const [vehicleType, setVehicleType] = useState('');
  const [vehicleCapacity, setVehicleCapacity] = useState('');

  const [eligibleQty, setEligibleQty] = useState('10');
  const [eligibleResult, setEligibleResult] = useState<Array<Record<string, unknown>> | null>(null);

  const listQuery = useQuery({
    queryKey: ['volunteers', activeOrganizationId, page, statusFilter, availabilityFilter],
    queryFn: () =>
      volunteersApi.list({
        page,
        page_size: 20,
        status: statusFilter || undefined,
        is_available:
          availabilityFilter === '' ? undefined : availabilityFilter === 'true',
      }),
    enabled: !isPreviewMode,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      volunteersApi.create({
        user_id: userId.trim(),
        full_name: fullName.trim(),
        email: email.trim() || undefined,
        phone: phone.trim() || undefined,
        service_area: serviceArea.trim() || undefined,
        skills: skillsText
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        has_vehicle: hasVehicle,
        vehicle_type: hasVehicle && vehicleType.trim() ? vehicleType.trim() : undefined,
        vehicle_capacity_kg:
          hasVehicle && vehicleCapacity ? Number(vehicleCapacity) : undefined,
      }),
    onSuccess: (res) => {
      toast.success('Volunteer profile created');
      setCreateOpen(false);
      queryClient.invalidateQueries({ queryKey: ['volunteers'] });
      navigate(`/volunteers/${res.volunteer_id}`);
    },
    onError: (err) => toast.error('Creation failed', err instanceof Error ? err.message : undefined),
  });

  const findEligibleMutation = useMutation({
    mutationFn: () =>
      volunteersApi.findEligible({ task_quantity: Number(eligibleQty) || 0 }),
    onSuccess: (res) => {
      setEligibleResult(res.eligible_volunteers);
      toast.info(`Found ${res.count} eligible volunteers`);
    },
    onError: (err) => toast.error('Eligibility query failed', err instanceof Error ? err.message : undefined),
  });

  const columns: Column<VolunteerListItem>[] = [
    {
      key: 'name',
      header: 'Volunteer',
      render: (v) => <span className="font-medium text-ink">{v.full_name}</span>,
    },
    {
      key: 'area',
      header: 'Service Area',
      render: (v) => <span className="text-ink-muted">{v.service_area || '—'}</span>,
    },
    {
      key: 'available',
      header: 'Availability',
      render: (v) => <StatusBadge value={v.is_available ? 'available' : 'inactive'} />,
    },
    {
      key: 'status',
      header: 'Status',
      render: (v) => <StatusBadge value={v.status} />,
    },
    {
      key: 'updated_at',
      header: 'Updated',
      align: 'right',
      render: (v) => <span className="text-xs text-ink-muted">{formatDateTime(v.updated_at)}</span>,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Volunteer Roster"
        description="Onboard volunteers, manage active availability, and query task eligibility."
        breadcrumbs={[
          { label: 'Operations', to: '/' },
          { label: 'Field Logistics' },
          { label: 'Volunteers' },
        ]}
        actions={
          <Button
            onClick={() => {
              setUserId(user?.user_id || '');
              setCreateOpen(true);
            }}
            disabled={isPreviewMode}
            icon={<Plus className="h-4 w-4" />}
          >
            New Volunteer
          </Button>
        }
      />

      <FilterBar
        actions={
          <form
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              findEligibleMutation.mutate();
            }}
            className="flex items-center gap-2"
          >
            <Input
              type="number"
              min={0}
              aria-label="Task quantity for eligibility search"
              value={eligibleQty}
              onChange={(e) => setEligibleQty(e.target.value)}
              className="w-24"
            />
            <Button
              type="submit"
              variant="outline"
              size="sm"
              disabled={isPreviewMode}
              isLoading={findEligibleMutation.isPending}
              icon={<Search className="h-3.5 w-3.5" />}
            >
              Find Eligible
            </Button>
          </form>
        }
      >
        <div className="w-44">
          <Select
            aria-label="Filter by volunteer status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All statuses</option>
            {Object.values(VolunteerStatus).map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </Select>
        </div>
        <div className="w-44">
          <Select
            aria-label="Filter by availability"
            value={availabilityFilter}
            onChange={(e) => {
              setAvailabilityFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All availability</option>
            <option value="true">Available</option>
            <option value="false">Unavailable</option>
          </Select>
        </div>
      </FilterBar>

      {eligibleResult && (
        <SectionPanel
          title={`Eligible Volunteers (${eligibleResult.length})`}
          actions={
            <Button size="sm" variant="ghost" onClick={() => setEligibleResult(null)}>
              Dismiss
            </Button>
          }
        >
          <pre className="overflow-x-auto rounded-lg bg-surface-subtle p-3 font-mono text-xs text-ink">
            {JSON.stringify(eligibleResult, null, 2)}
          </pre>
        </SectionPanel>
      )}

      <DataTable
        columns={columns}
        rows={
          isPreviewMode
            ? PREVIEW_VOLUNTEERS_LIST.filter((v) => {
                if (statusFilter && v.status !== statusFilter) return false;
                if (availabilityFilter === 'true' && !v.is_available) return false;
                if (availabilityFilter === 'false' && v.is_available) return false;
                return true;
              })
            : (listQuery.data?.items ?? [])
        }
        rowKey={(v) => v.id}
        isLoading={!isPreviewMode && listQuery.isLoading}
        error={listQuery.error instanceof Error ? listQuery.error.message : null}
        onRetry={() => listQuery.refetch()}
        emptyTitle="No volunteers registered"
        emptyDescription="Create a volunteer profile linked to a user UUID."
        onRowClick={(v) => navigate(`/volunteers/${v.id}`)}
        pagination={
          !isPreviewMode && listQuery.data
            ? {
                page,
                pageSize: listQuery.data.limit,
                total: listQuery.data.total,
                onPageChange: setPage,
              }
            : undefined
        }
      />

      <Modal open={createOpen} title="Create Volunteer Profile" onClose={() => setCreateOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!userId.trim() || !fullName.trim()) return;
            createMutation.mutate();
          }}
          className="space-y-4"
        >
          <Field label="User ID (UUID)" required>
            <Input
              required
              value={userId}
              onChange={(e) => setUserId(e.target.value)}
              className="font-mono text-xs"
            />
          </Field>
          <Field label="Full Name" required>
            <Input required value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Email">
              <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            </Field>
            <Field label="Phone">
              <Input value={phone} onChange={(e) => setPhone(e.target.value)} />
            </Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Service Area">
              <Input value={serviceArea} onChange={(e) => setServiceArea(e.target.value)} />
            </Field>
            <Field label="Skills (comma-separated)">
              <Input
                value={skillsText}
                onChange={(e) => setSkillsText(e.target.value)}
                placeholder="heavy_lifting, medical"
              />
            </Field>
          </div>
          <label className="inline-flex items-center gap-2 text-xs text-ink">
            <input
              type="checkbox"
              checked={hasVehicle}
              onChange={(e) => setHasVehicle(e.target.checked)}
            />
            Has vehicle for deliveries
          </label>
          {hasVehicle && (
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Vehicle Type">
                <Input
                  value={vehicleType}
                  onChange={(e) => setVehicleType(e.target.value)}
                  placeholder="Cargo Van"
                />
              </Field>
              <Field label="Capacity (kg)">
                <Input
                  type="number"
                  min={0}
                  value={vehicleCapacity}
                  onChange={(e) => setVehicleCapacity(e.target.value)}
                />
              </Field>
            </div>
          )}
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={createMutation.isPending}>
              Create Volunteer
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
