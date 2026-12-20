import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Plus, Search } from 'lucide-react';
import { requestsApi } from '@/shared/api/endpoints';
import { RequestPriority, RequestStatus } from '@/shared/constants/enums';
import {
  Button,
  DataTable,
  Field,
  FilterBar,
  Input,
  Modal,
  PageHeader,
  PriorityIndicator,
  Select,
  StatusBadge,
  Textarea,
  useToast,
  type Column,
} from '@/shared/components';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { RequestDetail } from '@/shared/types/api';
import { formatDate, shortUuid } from '@/shared/utils/format';
import { PREVIEW_REQUESTS } from '@/shared/preview/previewData';

const RECENT_REQUESTS_KEY = 'blanket_run_recent_requests';

interface RecentRequestRef {
  id: string;
  request_number: string;
  title: string;
  status: string;
}

function loadRecentRequests(): RecentRequestRef[] {
  try {
    const raw = localStorage.getItem(RECENT_REQUESTS_KEY);
    return raw ? (JSON.parse(raw) as RecentRequestRef[]) : [];
  } catch {
    return [];
  }
}

function saveRecentRequest(entry: RecentRequestRef) {
  const existing = loadRecentRequests().filter((item) => item.id !== entry.id);
  localStorage.setItem(RECENT_REQUESTS_KEY, JSON.stringify([entry, ...existing].slice(0, 20)));
}

export function RequestsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { activeOrganizationId, isPreviewMode } = useAuth();

  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');
  const [lookupId, setLookupId] = useState('');
  const [createOpen, setCreateOpen] = useState(false);

  const [requestNumber, setRequestNumber] = useState(() => `REQ-${Date.now().toString().slice(-6)}`);
  const [title, setTitle] = useState('');
  const [priority, setPriority] = useState<RequestPriority>(RequestPriority.NORMAL);
  const [neededBy, setNeededBy] = useState('');
  const [description, setDescription] = useState('');
  const [deliveryAddress, setDeliveryAddress] = useState('');
  const [deliveryInstructions, setDeliveryInstructions] = useState('');
  const [contactName, setContactName] = useState('');
  const [contactPhone, setContactPhone] = useState('');
  const [contactEmail, setContactEmail] = useState('');

  const [recentRefs, setRecentRefs] = useState<RecentRequestRef[]>(() => loadRecentRequests());

  const listQuery = useQuery({
    queryKey: ['requests', activeOrganizationId, page, statusFilter, priorityFilter],
    queryFn: () =>
      requestsApi.list({
        page,
        page_size: 20,
        status: statusFilter || undefined,
        priority: priorityFilter || undefined,
      }),
    enabled: !isPreviewMode,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      requestsApi.create({
        request_number: requestNumber.trim(),
        title: title.trim(),
        description: description.trim() || undefined,
        priority,
        needed_by: neededBy || undefined,
        delivery_address: deliveryAddress.trim() || undefined,
        delivery_instructions: deliveryInstructions.trim() || undefined,
        contact_name: contactName.trim() || undefined,
        contact_phone: contactPhone.trim() || undefined,
        contact_email: contactEmail.trim() || undefined,
      }),
    onSuccess: (res) => {
      saveRecentRequest({
        id: res.request_id,
        request_number: res.request_number,
        title: title.trim(),
        status: res.status,
      });
      setRecentRefs(loadRecentRequests());
      toast.success('Request created', res.request_number);
      setCreateOpen(false);
      queryClient.invalidateQueries({ queryKey: ['requests'] });
      navigate(`/requests/${res.request_id}`);
    },
    onError: (err) => toast.error('Could not create request', err instanceof Error ? err.message : undefined),
  });

  const handleLookup = (e: FormEvent) => {
    e.preventDefault();
    if (!lookupId.trim()) return;
    navigate(`/requests/${lookupId.trim()}`);
  };

  const columns: Column<RequestDetail>[] = [
    {
      key: 'number',
      header: 'Request #',
      render: (r) => <span className="font-mono text-xs font-medium">{r.request_number}</span>,
    },
    {
      key: 'title',
      header: 'Title',
      render: (r) => <span className="font-medium text-ink">{r.title}</span>,
    },
    {
      key: 'priority',
      header: 'Priority',
      render: (r) => <PriorityIndicator priority={r.priority} />,
    },
    {
      key: 'status',
      header: 'Status',
      render: (r) => <StatusBadge value={r.status} />,
    },
    {
      key: 'needed_by',
      header: 'Required By',
      align: 'right',
      render: (r) => <span className="text-xs text-ink-muted">{formatDate(r.needed_by)}</span>,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Shelter Resource Requests"
        description="Submit shelter needs, track required-by deadlines, and monitor partial or full fulfillment."
        breadcrumbs={[{ label: 'Operations', to: '/' }, { label: 'Shelter Requests' }]}
        actions={
          <Button
            onClick={() => {
              setRequestNumber(`REQ-${Date.now().toString().slice(-6)}`);
              setCreateOpen(true);
            }}
            disabled={isPreviewMode}
            icon={<Plus className="h-4 w-4" />}
          >
            New Request
          </Button>
        }
      />

      <FilterBar
        actions={
          <form onSubmit={handleLookup} className="flex items-center gap-2">
            <Input
              aria-label="Open request by UUID"
              value={lookupId}
              onChange={(e) => setLookupId(e.target.value)}
              placeholder="Open request by UUID…"
              className="w-60 font-mono text-xs"
            />
            <Button type="submit" variant="outline" size="sm" icon={<Search className="h-3.5 w-3.5" />}>
              Open
            </Button>
          </form>
        }
      >
        <div className="w-48">
          <Select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All statuses</option>
            {Object.values(RequestStatus).map((st) => (
              <option key={st} value={st}>
                {st.replace(/_/g, ' ')}
              </option>
            ))}
          </Select>
        </div>
        <div className="w-44">
          <Select
            aria-label="Filter by priority"
            value={priorityFilter}
            onChange={(e) => {
              setPriorityFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All priorities</option>
            {Object.values(RequestPriority).map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </Select>
        </div>
      </FilterBar>

      <DataTable
        columns={columns}
        rows={
          isPreviewMode
            ? PREVIEW_REQUESTS.filter((r) => {
                if (statusFilter && r.status !== statusFilter) return false;
                if (priorityFilter && r.priority !== priorityFilter) return false;
                return true;
              })
            : (listQuery.data?.items ?? [])
        }
        rowKey={(r) => r.id}
        isLoading={!isPreviewMode && listQuery.isLoading}
        error={listQuery.error instanceof Error ? listQuery.error.message : null}
        onRetry={() => listQuery.refetch()}
        emptyTitle="No shelter requests yet"
        emptyDescription="Create a shelter request or open an existing request by UUID."
        onRowClick={(r) => navigate(`/requests/${r.id}`)}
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

      {recentRefs.length > 0 && (
        <div className="rounded-xl border border-border bg-surface p-5 shadow-xs">
          <h2 className="text-section-heading">Recently Created Requests (This Browser)</h2>
          <p className="mt-0.5 text-xs text-ink-muted">
            Direct shortcuts to requests created from this workspace.
          </p>
          <div className="mt-3 divide-y divide-border">
            {recentRefs.map((ref) => (
              <button
                key={ref.id}
                type="button"
                onClick={() => navigate(`/requests/${ref.id}`)}
                className="flex w-full items-center justify-between py-2.5 text-left hover:bg-surface-subtle px-2 rounded-md cursor-pointer"
              >
                <div>
                  <span className="font-mono text-xs font-medium text-ink mr-2">
                    {ref.request_number}
                  </span>
                  <span className="text-sm text-ink">{ref.title}</span>
                </div>
                <span className="font-mono text-xs text-ink-muted">{shortUuid(ref.id)}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      <Modal open={createOpen} title="Create Shelter Request" onClose={() => setCreateOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!requestNumber.trim() || !title.trim()) return;
            createMutation.mutate();
          }}
          className="space-y-4"
        >
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Request Number" required>
              <Input
                required
                value={requestNumber}
                onChange={(e) => setRequestNumber(e.target.value)}
                className="font-mono"
              />
            </Field>
            <Field label="Priority">
              <Select
                value={priority}
                onChange={(e) => setPriority(e.target.value as RequestPriority)}
              >
                {Object.values(RequestPriority).map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
          <Field label="Title" required>
            <Input
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Emergency Winter Blankets for Ward 4 Shelter"
            />
          </Field>
          <Field label="Needed By">
            <Input type="date" value={neededBy} onChange={(e) => setNeededBy(e.target.value)} />
          </Field>
          <Field label="Description">
            <Textarea value={description} onChange={(e) => setDescription(e.target.value)} />
          </Field>
          <Field label="Delivery Address">
            <Input value={deliveryAddress} onChange={(e) => setDeliveryAddress(e.target.value)} />
          </Field>
          <Field label="Delivery Instructions">
            <Input
              value={deliveryInstructions}
              onChange={(e) => setDeliveryInstructions(e.target.value)}
            />
          </Field>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Contact Name">
              <Input value={contactName} onChange={(e) => setContactName(e.target.value)} />
            </Field>
            <Field label="Contact Phone">
              <Input value={contactPhone} onChange={(e) => setContactPhone(e.target.value)} />
            </Field>
            <Field label="Contact Email">
              <Input type="email" value={contactEmail} onChange={(e) => setContactEmail(e.target.value)} />
            </Field>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={createMutation.isPending}>
              Create Request
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
