import { useMemo, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, Plus } from 'lucide-react';
import { deliveriesApi } from '@/shared/api/endpoints';
import { DeliveryStatus, UnitOfMeasure } from '@/shared/constants/enums';
import {
  Button,
  DataTable,
  Field,
  FilterBar,
  Input,
  Modal,
  PageHeader,
  Select,
  StatusBadge,
  useToast,
  type Column,
} from '@/shared/components';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { DeliveryTaskListItem } from '@/shared/types/api';
import { formatDateTime, formatNumber, shortUuid } from '@/shared/utils/format';
import { PREVIEW_DELIVERIES_LIST } from '@/shared/preview/previewData';

const EXCEPTION_STATUSES = new Set<string>([
  DeliveryStatus.FAILED,
  DeliveryStatus.DISCREPANCY_REPORTED,
  DeliveryStatus.REASSIGNMENT_REQUIRED,
  DeliveryStatus.ASSIGNMENT_REJECTED,
  DeliveryStatus.RETURN_INITIATED,
]);

export function DeliveriesPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { activeOrganizationId, isPreviewMode } = useAuth();

  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [createOpen, setCreateOpen] = useState(false);

  const [allocationId, setAllocationId] = useState('');
  const [quantity, setQuantity] = useState('10');
  const [uom, setUom] = useState<string>(UnitOfMeasure.EACH);
  const [pickupLocation, setPickupLocation] = useState('');
  const [deliveryAddress, setDeliveryAddress] = useState('');
  const [deliveryContactName, setDeliveryContactName] = useState('');
  const [deliveryContactPhone, setDeliveryContactPhone] = useState('');

  const listQuery = useQuery({
    queryKey: ['deliveries', activeOrganizationId, page, statusFilter],
    queryFn: () =>
      deliveriesApi.list({
        page,
        page_size: 20,
        status: statusFilter || undefined,
      }),
    enabled: !isPreviewMode,
  });

  const visibleDeliveries = useMemo(
    () =>
      isPreviewMode
        ? PREVIEW_DELIVERIES_LIST.filter((t) => !statusFilter || t.status === statusFilter)
        : (listQuery.data?.items ?? []),
    [isPreviewMode, listQuery.data, statusFilter],
  );

  const exceptionCount = useMemo(
    () => visibleDeliveries.filter((t) => EXCEPTION_STATUSES.has(t.status)).length,
    [visibleDeliveries],
  );

  const createMutation = useMutation({
    mutationFn: () =>
      deliveriesApi.create({
        allocation_id: allocationId.trim(),
        quantity: Number(quantity),
        unit_of_measure: uom,
        pickup_location: pickupLocation.trim() || undefined,
        delivery_address: deliveryAddress.trim(),
        delivery_contact_name: deliveryContactName.trim() || undefined,
        delivery_contact_phone: deliveryContactPhone.trim() || undefined,
      }),
    onSuccess: (res) => {
      toast.success('Delivery task created');
      setCreateOpen(false);
      queryClient.invalidateQueries({ queryKey: ['deliveries'] });
      navigate(`/deliveries/${res.task_id}`);
    },
    onError: (err) => toast.error('Creation failed', err instanceof Error ? err.message : undefined),
  });

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    if (!allocationId.trim() || !deliveryAddress.trim()) return;
    createMutation.mutate();
  };

  const columns: Column<DeliveryTaskListItem>[] = [
    {
      key: 'id',
      header: 'Task ID',
      render: (t) => <span className="font-mono text-xs font-medium">{shortUuid(t.id)}</span>,
    },
    {
      key: 'allocation',
      header: 'Allocation',
      render: (t) => <span className="font-mono text-xs">{shortUuid(t.allocation_id)}</span>,
    },
    {
      key: 'volunteer',
      header: 'Assigned Volunteer',
      render: (t) => (
        <span className="font-mono text-xs text-ink-muted">
          {t.assigned_volunteer_id ? shortUuid(t.assigned_volunteer_id) : 'Unassigned'}
        </span>
      ),
    },
    {
      key: 'qty',
      header: 'Quantity',
      align: 'right',
      render: (t) => (
        <span className="font-mono text-xs">
          {formatNumber(t.quantity)} {t.unit_of_measure}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (t) => <StatusBadge value={t.status} />,
    },
    {
      key: 'updated_at',
      header: 'Updated',
      align: 'right',
      render: (t) => <span className="text-xs text-ink-muted">{formatDateTime(t.updated_at)}</span>,
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Delivery Tasks"
        description="Dispatch eligible volunteers, track custody handoffs, and resolve delivery exceptions or returns."
        breadcrumbs={[
          { label: 'Operations', to: '/' },
          { label: 'Field Logistics' },
          { label: 'Deliveries' },
        ]}
        actions={
          <Button
            onClick={() => setCreateOpen(true)}
            disabled={isPreviewMode}
            icon={<Plus className="h-4 w-4" />}
          >
            New Delivery Task
          </Button>
        }
      />

      {exceptionCount > 0 && (
        <div
          role="alert"
          className="flex items-center gap-2.5 rounded-xl border border-warning-100 bg-warning-50 px-4 py-3 text-xs text-warning-800"
        >
          <AlertTriangle className="h-4 w-4 shrink-0 text-warning-600" />
          <span>
            <strong>{exceptionCount}</strong> delivery task(s) on this page require attention (failed,
            discrepancy reported, reassignment required, or return initiated).
          </span>
        </div>
      )}

      <FilterBar>
        <div className="w-56">
          <Select
            aria-label="Filter deliveries by status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All statuses</option>
            {Object.values(DeliveryStatus).map((st) => (
              <option key={st} value={st}>
                {st.replace(/_/g, ' ')}
              </option>
            ))}
          </Select>
        </div>
      </FilterBar>

      <DataTable
        columns={columns}
        rows={visibleDeliveries}
        rowKey={(t) => t.id}
        isLoading={!isPreviewMode && listQuery.isLoading}
        error={listQuery.error instanceof Error ? listQuery.error.message : null}
        onRetry={() => listQuery.refetch()}
        emptyTitle="No delivery tasks"
        emptyDescription="Create a delivery task from a reserved allocation to dispatch a volunteer."
        onRowClick={(t) => navigate(`/deliveries/${t.id}`)}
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

      <Modal open={createOpen} title="Create Delivery Task" onClose={() => setCreateOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-4">
          <Field label="Reserved Allocation ID (UUID)" required>
            <Input
              required
              value={allocationId}
              onChange={(e) => setAllocationId(e.target.value)}
              placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
              className="font-mono text-xs"
            />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Quantity" required>
              <Input
                required
                type="number"
                min={1}
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
              />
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
          </div>
          <Field label="Pickup Location">
            <Input value={pickupLocation} onChange={(e) => setPickupLocation(e.target.value)} />
          </Field>
          <Field label="Delivery Address" required>
            <Input
              required
              value={deliveryAddress}
              onChange={(e) => setDeliveryAddress(e.target.value)}
            />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Recipient Name">
              <Input
                value={deliveryContactName}
                onChange={(e) => setDeliveryContactName(e.target.value)}
              />
            </Field>
            <Field label="Recipient Phone">
              <Input
                value={deliveryContactPhone}
                onChange={(e) => setDeliveryContactPhone(e.target.value)}
              />
            </Field>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={createMutation.isPending}>
              Create Task
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
