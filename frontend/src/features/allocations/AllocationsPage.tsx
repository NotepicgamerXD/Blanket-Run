import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Clock } from 'lucide-react';
import { allocationsApi } from '@/shared/api/endpoints';
import { AllocationStatus } from '@/shared/constants/enums';
import {
  Button,
  DataTable,
  FilterBar,
  PageHeader,
  Select,
  StatusBadge,
  useToast,
  type Column,
} from '@/shared/components';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { AllocationListItem } from '@/shared/types/api';
import { formatDateTime, formatNumber, shortUuid } from '@/shared/utils/format';
import { PREVIEW_ALLOCATIONS_LIST } from '@/shared/preview/previewData';

export function AllocationsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { activeOrganizationId, isPreviewMode } = useAuth();

  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');

  const listQuery = useQuery({
    queryKey: ['allocations', activeOrganizationId, page, statusFilter],
    queryFn: () =>
      allocationsApi.list({
        page,
        page_size: 20,
        status: statusFilter || undefined,
      }),
    enabled: !isPreviewMode,
  });

  const expireMutation = useMutation({
    mutationFn: allocationsApi.expireReservations,
    onSuccess: (res) => {
      toast.info('Expired reservations processed', res.message);
      queryClient.invalidateQueries({ queryKey: ['allocations'] });
    },
    onError: (err) => toast.error('Job failed', err instanceof Error ? err.message : undefined),
  });

  const staleMutation = useMutation({
    mutationFn: allocationsApi.markStaleProposals,
    onSuccess: (res) => {
      toast.info('Stale proposals processed', res.message);
      queryClient.invalidateQueries({ queryKey: ['allocations'] });
    },
    onError: (err) => toast.error('Job failed', err instanceof Error ? err.message : undefined),
  });

  const columns: Column<AllocationListItem>[] = [
    {
      key: 'id',
      header: 'Allocation ID',
      render: (a) => <span className="font-mono text-xs font-medium">{shortUuid(a.id)}</span>,
    },
    {
      key: 'batch',
      header: 'Inventory Batch',
      render: (a) => <span className="font-mono text-xs">{shortUuid(a.batch_id)}</span>,
    },
    {
      key: 'request',
      header: 'Request',
      render: (a) => <span className="font-mono text-xs">{shortUuid(a.request_id)}</span>,
    },
    {
      key: 'quantity',
      header: 'Quantity',
      align: 'right',
      render: (a) => (
        <span className="font-mono text-xs">
          {formatNumber(a.quantity)} {a.unit_of_measure}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (a) => <StatusBadge value={a.status} />,
    },
    {
      key: 'updated_at',
      header: 'Updated',
      align: 'right',
      render: (a) => <span className="text-xs text-ink-muted">{formatDateTime(a.updated_at)}</span>,
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Allocations & Proposals"
        description="Advance approved optimizer proposals through inventory reservation, delivery creation, and fulfillment."
        breadcrumbs={[
          { label: 'Operations', to: '/' },
          { label: 'Allocation Intelligence', to: '/optimization' },
          { label: 'Allocations' },
        ]}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              variant="outline"
              disabled={isPreviewMode}
              isLoading={staleMutation.isPending}
              onClick={() => staleMutation.mutate()}
              icon={<Clock className="h-3.5 w-3.5" />}
            >
              Mark Stale Proposals
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={isPreviewMode}
              isLoading={expireMutation.isPending}
              onClick={() => expireMutation.mutate()}
              icon={<Clock className="h-3.5 w-3.5" />}
            >
              Expire Reservations
            </Button>
          </div>
        }
      />

      <FilterBar>
        <div className="w-52">
          <Select
            aria-label="Filter allocations by status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All statuses</option>
            {Object.values(AllocationStatus).map((st) => (
              <option key={st} value={st}>
                {st.replace(/_/g, ' ')}
              </option>
            ))}
          </Select>
        </div>
      </FilterBar>

      <DataTable
        columns={columns}
        rows={
          isPreviewMode
            ? PREVIEW_ALLOCATIONS_LIST.filter((a) => !statusFilter || a.status === statusFilter)
            : (listQuery.data?.items ?? [])
        }
        rowKey={(a) => a.id}
        isLoading={!isPreviewMode && listQuery.isLoading}
        error={listQuery.error instanceof Error ? listQuery.error.message : null}
        onRetry={() => listQuery.refetch()}
        emptyTitle="No allocations"
        emptyDescription="Approve a proposal from an optimization run to create an allocation."
        onRowClick={(a) => navigate(`/allocations/${a.id}`)}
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
    </div>
  );
}
