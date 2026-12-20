import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Check, X } from 'lucide-react';
import { allocationsApi, optimizationApi } from '@/shared/api/endpoints';
import {
  Button,
  ConfirmDialog,
  DataTable,
  DetailPanel,
  ErrorState,
  LoadingSkeleton,
  MetricCard,
  PageHeader,
  ProgressIndicator,
  SectionPanel,
  StatusBadge,
  useToast,
  type Column,
} from '@/shared/components';
import type { OptimizationProposedAllocation } from '@/shared/types/api';
import { formatDateTime, formatNumber, formatPercent, shortUuid } from '@/shared/utils/format';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { PREVIEW_OPT_RUN_DETAIL, PREVIEW_OPT_RUN_RESULT } from '@/shared/preview/previewData';

export function OptimizationRunDetailPage() {
  const { runId = '' } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { isPreviewMode } = useAuth();

  const [rejectProposalId, setRejectProposalId] = useState<string | null>(null);

  const runQuery = useQuery({
    queryKey: ['optimization', 'run', runId],
    queryFn: () => optimizationApi.getRun(runId),
    enabled: Boolean(runId) && !isPreviewMode,
  });

  const resultQuery = useQuery({
    queryKey: ['optimization', 'result', runId],
    queryFn: () => optimizationApi.getResult(runId),
    enabled: Boolean(runId) && !isPreviewMode,
    retry: false,
  });

  const approveMutation = useMutation({
    mutationFn: (proposalId: string) => allocationsApi.approveProposal(proposalId),
    onSuccess: (res) => {
      toast.success('Proposal approved', 'Allocation created in PROPOSED state');
      queryClient.invalidateQueries({ queryKey: ['optimization'] });
      queryClient.invalidateQueries({ queryKey: ['allocations'] });
      navigate(`/allocations/${res.allocation_id}`);
    },
    onError: (err) => toast.error('Approval failed', err instanceof Error ? err.message : undefined),
  });

  const rejectMutation = useMutation({
    mutationFn: (reason: string) => allocationsApi.rejectProposal(rejectProposalId!, reason),
    onSuccess: () => {
      toast.success('Proposal rejected');
      setRejectProposalId(null);
      queryClient.invalidateQueries({ queryKey: ['optimization'] });
    },
    onError: (err) => toast.error('Reject failed', err instanceof Error ? err.message : undefined),
  });

  const runData = isPreviewMode ? PREVIEW_OPT_RUN_DETAIL : runQuery.data;
  const resultData = isPreviewMode ? PREVIEW_OPT_RUN_RESULT : resultQuery.data;

  if (!isPreviewMode && runQuery.isLoading) {
    return <LoadingSkeleton rows={6} />;
  }

  if (!runData || (!isPreviewMode && runQuery.isError)) {
    return (
      <ErrorState
        message={runQuery.error instanceof Error ? runQuery.error.message : 'Optimization run not found.'}
        onRetry={() => runQuery.refetch()}
      />
    );
  }

  const run = runData;
  const proposals = resultData?.proposed_allocations ?? [];
  const inputSummary = (run.input_summary ?? {}) as Record<string, unknown>;
  const solverConfig = (run.solver_config ?? {}) as Record<string, unknown>;

  const columns: Column<OptimizationProposedAllocation>[] = [
    {
      key: 'id',
      header: 'Proposal',
      render: (p) => <span className="font-mono text-xs">{shortUuid(p.id)}</span>,
    },
    {
      key: 'batch',
      header: 'Inventory Source',
      render: (p) => (
        <Link to={`/inventory/${p.batch_id}`} className="font-mono text-xs text-primary-700 hover:underline">
          {shortUuid(p.batch_id)}
        </Link>
      ),
    },
    {
      key: 'request',
      header: 'Target Request',
      render: (p) => (
        <Link to={`/requests/${p.request_id}`} className="font-mono text-xs text-primary-700 hover:underline">
          {shortUuid(p.request_id)}
        </Link>
      ),
    },
    {
      key: 'qty',
      header: 'Proposed Qty',
      align: 'right',
      render: (p) => (
        <span className="font-mono text-xs">
          {formatNumber(p.quantity)} {p.unit_of_measure}
        </span>
      ),
    },
    {
      key: 'weight',
      header: 'Priority Wt',
      align: 'right',
      render: (p) => <span className="font-mono text-xs">{p.priority_weight.toFixed(2)}</span>,
    },
    {
      key: 'fill',
      header: 'Fill Rate',
      render: (p) => (
        <div className="w-28">
          <ProgressIndicator value={Math.round(p.fill_rate * 100)} max={100} tone="teal" />
          <span className="text-[11px] font-mono text-ink-muted">{formatPercent(p.fill_rate)}</span>
        </div>
      ),
    },
    {
      key: 'explanation',
      header: 'Solver Note',
      render: (p) => (
        <span className="text-xs text-ink-muted">{p.explanation || p.notes || '—'}</span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (p) => <StatusBadge value={p.status} />,
    },
    {
      key: 'actions',
      header: 'Review',
      align: 'right',
      render: (p) =>
        p.id && p.status === 'proposed' ? (
          <div className="flex justify-end gap-1.5" onClick={(e) => e.stopPropagation()}>
            <Button
              size="sm"
              variant="primary"
              disabled={isPreviewMode}
              isLoading={approveMutation.isPending}
              onClick={() => approveMutation.mutate(p.id!)}
              icon={<Check className="h-3.5 w-3.5" />}
            >
              Approve
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={isPreviewMode}
              onClick={() => setRejectProposalId(p.id!)}
              icon={<X className="h-3.5 w-3.5" />}
            >
              Reject
            </Button>
          </div>
        ) : null,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Optimization Run ${shortUuid(run.id)}`}
        description={`Triggered ${formatDateTime(run.created_at)} · Completed ${formatDateTime(run.completed_at)}`}
        breadcrumbs={[
          { label: 'Operations', to: '/' },
          { label: 'Optimizer', to: '/optimization' },
          { label: shortUuid(run.id) },
        ]}
        actions={
          <div className="flex items-center gap-2">
            <StatusBadge value={run.status} />
            <StatusBadge value={run.solver_status} />
          </div>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          label="Objective Value"
          value={run.objective_value !== null ? run.objective_value.toFixed(2) : '—'}
          tone="primary"
        />
        <MetricCard
          label="Total Units Allocated"
          value={formatNumber(resultQuery.data?.total_quantity_allocated ?? 0)}
          unit="units"
          tone="teal"
          isLoading={resultQuery.isLoading}
        />
        <MetricCard
          label="Solver Time"
          value={run.solver_time_seconds !== null ? run.solver_time_seconds.toFixed(3) : '—'}
          unit="sec"
        />
        <MetricCard
          label="Proposals Generated"
          value={formatNumber(proposals.length)}
          isLoading={resultQuery.isLoading}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <DetailPanel
          title="Snapshot Input Summary"
          rows={[
            { label: 'Total Batches', value: String(inputSummary.total_batches ?? '—') },
            { label: 'Eligible Batches', value: String(inputSummary.eligible_batches ?? '—') },
            { label: 'Total Requests', value: String(inputSummary.total_requests ?? '—') },
            { label: 'Eligible Requests', value: String(inputSummary.eligible_requests ?? '—') },
            { label: 'Snapshot ID', value: <span className="font-mono text-xs">{shortUuid(run.snapshot_id)}</span> },
          ]}
        />
        <DetailPanel
          title="Solver Policy Configuration"
          rows={[
            { label: 'Policy Version', value: run.policy_version || '—' },
            { label: 'Time Limit', value: `${String(solverConfig.time_limit_seconds ?? '—')} s` },
            { label: 'Min Fill Rate', value: String(solverConfig.min_fill_rate ?? '—') },
            { label: 'Respect Priority', value: String(solverConfig.respect_priority ?? '—') },
            { label: 'Respect Expiration (FEFO)', value: String(solverConfig.respect_expiration ?? '—') },
          ]}
        />
      </div>

      <SectionPanel
        title={`Proposed Allocations (${proposals.length})`}
        description="Approve a proposal to create an Allocation in PROPOSED state without reserving stock yet."
      >
        <DataTable
          columns={columns}
          rows={proposals}
          rowKey={(p) => p.id || `${p.batch_id}-${p.request_item_id}`}
          isLoading={resultQuery.isLoading}
          error={resultQuery.error instanceof Error ? resultQuery.error.message : null}
          emptyTitle="No proposals generated"
          emptyDescription="This optimization run did not produce any proposed allocations."
        />
      </SectionPanel>

      <ConfirmDialog
        open={Boolean(rejectProposalId)}
        title="Reject Optimization Proposal"
        description="Rejecting this proposal records an audit reason and prevents allocation creation."
        confirmLabel="Reject Proposal"
        requireReason
        reasonLabel="Rejection Reason"
        isLoading={rejectMutation.isPending}
        onConfirm={(reason) => rejectMutation.mutate(reason)}
        onCancel={() => setRejectProposalId(null)}
      />
    </div>
  );
}
