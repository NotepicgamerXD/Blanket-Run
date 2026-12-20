import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Play } from 'lucide-react';
import { optimizationApi } from '@/shared/api/endpoints';
import { ItemCategory, RequestPriority } from '@/shared/constants/enums';
import {
  Button,
  DataTable,
  Field,
  Input,
  PageHeader,
  SectionPanel,
  StatusBadge,
  useToast,
  type Column,
} from '@/shared/components';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { OptimizationRunSummary } from '@/shared/types/api';
import { formatDateTime, shortUuid } from '@/shared/utils/format';
import { PREVIEW_OPT_RUNS } from '@/shared/preview/previewData';

export function OptimizationPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { activeOrganizationId, isPreviewMode } = useAuth();

  const [timeLimit, setTimeLimit] = useState('30');
  const [minFillRate, setMinFillRate] = useState('0');
  const [locationFilter, setLocationFilter] = useState('');
  const [neededByBefore, setNeededByBefore] = useState('');
  const [selectedCategories, setSelectedCategories] = useState<string[]>([]);
  const [selectedPriorities, setSelectedPriorities] = useState<RequestPriority[]>([]);
  const [respectPriority, setRespectPriority] = useState(true);
  const [respectExpiration, setRespectExpiration] = useState(true);
  const [respectLocation, setRespectLocation] = useState(false);

  const runsQuery = useQuery({
    queryKey: ['optimization', 'runs', activeOrganizationId],
    queryFn: () => optimizationApi.listRuns({ page: 1, page_size: 50 }),
    enabled: !isPreviewMode,
  });

  const runMutation = useMutation({
    mutationFn: () =>
      optimizationApi.createRun({
        category_filter: selectedCategories.length ? selectedCategories : null,
        location_filter: locationFilter.trim() || null,
        priority_filter: selectedPriorities.length ? selectedPriorities : null,
        needed_by_before: neededByBefore || null,
        time_limit_seconds: Number(timeLimit) || 30,
        min_fill_rate: Number(minFillRate) || 0,
        respect_priority: respectPriority,
        respect_expiration: respectExpiration,
        respect_location: respectLocation,
      }),
    onSuccess: (res) => {
      toast.success('Optimization run completed', `Status: ${res.status}`);
      queryClient.invalidateQueries({ queryKey: ['optimization'] });
      navigate(`/optimization/${res.run_id}`);
    },
    onError: (err) => toast.error('Optimization failed', err instanceof Error ? err.message : undefined),
  });

  const toggleItem = <T extends string>(list: T[], value: T, setter: (next: T[]) => void) => {
    setter(list.includes(value) ? list.filter((x) => x !== value) : [...list, value]);
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    runMutation.mutate();
  };

  const columns: Column<OptimizationRunSummary>[] = [
    {
      key: 'id',
      header: 'Run ID',
      render: (r) => <span className="font-mono text-xs font-medium">{shortUuid(r.id)}</span>,
    },
    {
      key: 'status',
      header: 'Run Status',
      render: (r) => <StatusBadge value={r.status} />,
    },
    {
      key: 'solver',
      header: 'Solver Status',
      render: (r) => <StatusBadge value={r.solver_status} />,
    },
    {
      key: 'objective',
      header: 'Objective Value',
      align: 'right',
      render: (r) => (
        <span className="font-mono text-xs">
          {r.objective_value !== null ? r.objective_value.toFixed(2) : '—'}
        </span>
      ),
    },
    {
      key: 'created_at',
      header: 'Triggered',
      align: 'right',
      render: (r) => <span className="text-xs text-ink-muted">{formatDateTime(r.created_at)}</span>,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="CP-SAT Optimization Engine"
        description="Configure constraints and run Google OR-Tools CP-SAT matching across eligible batches and requests."
        breadcrumbs={[
          { label: 'Operations', to: '/' },
          { label: 'Allocation Intelligence' },
          { label: 'CP-SAT Optimizer' },
        ]}
      />

      <SectionPanel
        title="Trigger Optimization Run"
        description="Executes synchronously via POST /api/v1/optimization/runs and persists a reproducible input snapshot."
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-4">
            <Field label="Time Limit (sec)">
              <Input
                type="number"
                min={1}
                max={300}
                value={timeLimit}
                onChange={(e) => setTimeLimit(e.target.value)}
              />
            </Field>
            <Field label="Min Fill Rate (0–1)">
              <Input
                type="number"
                step="0.05"
                min={0}
                max={1}
                value={minFillRate}
                onChange={(e) => setMinFillRate(e.target.value)}
              />
            </Field>
            <Field label="Location Filter">
              <Input
                value={locationFilter}
                onChange={(e) => setLocationFilter(e.target.value)}
                placeholder="Optional bay/hub"
              />
            </Field>
            <Field label="Needed By Before">
              <Input
                type="date"
                value={neededByBefore}
                onChange={(e) => setNeededByBefore(e.target.value)}
              />
            </Field>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <span className="block text-xs font-medium text-ink mb-1.5">Category Filter</span>
              <div className="flex flex-wrap gap-1.5">
                {Object.values(ItemCategory).map((cat) => {
                  const active = selectedCategories.includes(cat);
                  return (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => toggleItem(selectedCategories, cat, setSelectedCategories)}
                      className={`rounded-md border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                        active
                          ? 'border-primary-600 bg-primary-50 text-primary-800'
                          : 'border-border bg-surface-subtle text-ink-muted hover:text-ink'
                      }`}
                    >
                      {cat}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <span className="block text-xs font-medium text-ink mb-1.5">Priority Filter</span>
              <div className="flex flex-wrap gap-1.5">
                {Object.values(RequestPriority).map((p) => {
                  const active = selectedPriorities.includes(p);
                  return (
                    <button
                      key={p}
                      type="button"
                      onClick={() => toggleItem(selectedPriorities, p, setSelectedPriorities)}
                      className={`rounded-md border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                        active
                          ? 'border-primary-600 bg-primary-50 text-primary-800'
                          : 'border-border bg-surface-subtle text-ink-muted hover:text-ink'
                      }`}
                    >
                      {p}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4 border-t border-border pt-3">
            <div className="flex flex-wrap items-center gap-5 text-xs text-ink">
              <label className="inline-flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={respectPriority}
                  onChange={(e) => setRespectPriority(e.target.checked)}
                />
                Respect priority weights
              </label>
              <label className="inline-flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={respectExpiration}
                  onChange={(e) => setRespectExpiration(e.target.checked)}
                />
                Prefer earlier expiration (FEFO)
              </label>
              <label className="inline-flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={respectLocation}
                  onChange={(e) => setRespectLocation(e.target.checked)}
                />
                Consider location proximity
              </label>
            </div>

            <Button
              type="submit"
              disabled={isPreviewMode}
              isLoading={runMutation.isPending}
              icon={<Play className="h-4 w-4" />}
            >
              Run Optimizer
            </Button>
          </div>
        </form>
      </SectionPanel>

      <DataTable
        columns={columns}
        rows={isPreviewMode ? PREVIEW_OPT_RUNS : (runsQuery.data ?? [])}
        rowKey={(r) => r.id}
        isLoading={!isPreviewMode && runsQuery.isLoading}
        error={runsQuery.error instanceof Error ? runsQuery.error.message : null}
        onRetry={() => runsQuery.refetch()}
        emptyTitle="No optimization runs yet"
        emptyDescription="Trigger a solver run above to generate proposed allocations."
        onRowClick={(r) => navigate(`/optimization/${r.id}`)}
      />
    </div>
  );
}
