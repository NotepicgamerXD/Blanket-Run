import { useMemo, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Plus } from 'lucide-react';
import { donationsApi } from '@/shared/api/endpoints';
import { DonationPriority, DonationStatus } from '@/shared/constants/enums';
import {
  Button,
  DataTable,
  Field,
  FilterBar,
  Input,
  Modal,
  PageHeader,
  PriorityIndicator,
  SearchInput,
  Select,
  StatusBadge,
  Textarea,
  useToast,
  type Column,
} from '@/shared/components';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { DonationListItem } from '@/shared/types/api';
import { formatDateTime } from '@/shared/utils/format';
import { PREVIEW_DONATIONS_LIST } from '@/shared/preview/previewData';

export function DonationsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { activeOrganizationId, isPreviewMode } = useAuth();

  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const [createOpen, setCreateOpen] = useState(false);

  const [donationNumber, setDonationNumber] = useState(() => `DON-${Date.now().toString().slice(-6)}`);
  const [title, setTitle] = useState('');
  const [priority, setPriority] = useState<DonationPriority>(DonationPriority.NORMAL);
  const [description, setDescription] = useState('');
  const [donorName, setDonorName] = useState('');
  const [donorEmail, setDonorEmail] = useState('');
  const [donorPhone, setDonorPhone] = useState('');
  const [donorOrganization, setDonorOrganization] = useState('');
  const [pickupAddress, setPickupAddress] = useState('');
  const [pickupContactName, setPickupContactName] = useState('');
  const [pickupContactPhone, setPickupContactPhone] = useState('');

  const listQuery = useQuery({
    queryKey: ['donations', activeOrganizationId, page, statusFilter],
    queryFn: () =>
      donationsApi.list({
        page,
        page_size: 20,
        status: statusFilter || undefined,
      }),
    enabled: !isPreviewMode,
  });

  const filteredItems = useMemo(() => {
    const source = isPreviewMode
      ? PREVIEW_DONATIONS_LIST.filter((d) => !statusFilter || d.status === statusFilter)
      : (listQuery.data?.items ?? []);
    const q = search.trim().toLowerCase();
    if (!q) return source;
    return source.filter(
      (d) =>
        d.donation_number.toLowerCase().includes(q) ||
        d.title.toLowerCase().includes(q) ||
        (d.donor_name?.toLowerCase().includes(q) ?? false),
    );
  }, [isPreviewMode, listQuery.data, search, statusFilter]);

  const createMutation = useMutation({
    mutationFn: () =>
      donationsApi.create({
        donation_number: donationNumber.trim(),
        title: title.trim(),
        description: description.trim() || undefined,
        priority,
        donor_name: donorName.trim() || undefined,
        donor_email: donorEmail.trim() || undefined,
        donor_phone: donorPhone.trim() || undefined,
        donor_organization: donorOrganization.trim() || undefined,
        pickup_address: pickupAddress.trim() || undefined,
        pickup_contact_name: pickupContactName.trim() || undefined,
        pickup_contact_phone: pickupContactPhone.trim() || undefined,
      }),
    onSuccess: (res) => {
      toast.success('Donation created', res.donation_number);
      setCreateOpen(false);
      queryClient.invalidateQueries({ queryKey: ['donations'] });
      navigate(`/donations/${res.donation_id}`);
    },
    onError: (err) => {
      toast.error('Failed to create donation', err instanceof Error ? err.message : undefined);
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!donationNumber.trim() || !title.trim()) return;
    createMutation.mutate();
  };

  const columns: Column<DonationListItem>[] = [
    {
      key: 'number',
      header: 'Donation #',
      render: (row) => <span className="font-mono text-xs font-medium">{row.donation_number}</span>,
    },
    {
      key: 'title',
      header: 'Title',
      render: (row) => <span className="font-medium text-ink">{row.title}</span>,
    },
    {
      key: 'donor',
      header: 'Donor',
      render: (row) => <span className="text-ink-muted">{row.donor_name || '—'}</span>,
    },
    {
      key: 'priority',
      header: 'Priority',
      render: (row) => <PriorityIndicator priority={row.priority} />,
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => <StatusBadge value={row.status} />,
    },
    {
      key: 'created_at',
      header: 'Created',
      align: 'right',
      render: (row) => <span className="text-xs text-ink-muted">{formatDateTime(row.created_at)}</span>,
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Donations & Intake"
        description="Track pledged donations, attach line items, and verify received supplies into warehouse batches."
        breadcrumbs={[{ label: 'Operations', to: '/' }, { label: 'Donations' }]}
        actions={
          <Button
            onClick={() => {
              setDonationNumber(`DON-${Date.now().toString().slice(-6)}`);
              setCreateOpen(true);
            }}
            disabled={isPreviewMode}
            icon={<Plus className="h-4 w-4" />}
          >
            New Donation
          </Button>
        }
      />

      <FilterBar>
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder="Search donation #, title, or donor…"
          ariaLabel="Search donations on page"
          className="w-64"
        />
        <div className="w-48">
          <Select
            aria-label="Filter donations by status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All statuses</option>
            {Object.values(DonationStatus).map((st) => (
              <option key={st} value={st}>
                {st.replace(/_/g, ' ')}
              </option>
            ))}
          </Select>
        </div>
      </FilterBar>

      <DataTable
        columns={columns}
        rows={filteredItems}
        rowKey={(row) => row.id}
        isLoading={!isPreviewMode && listQuery.isLoading}
        error={listQuery.error instanceof Error ? listQuery.error.message : null}
        onRetry={() => listQuery.refetch()}
        emptyTitle="No matching donations"
        emptyDescription="Create a donation record to track incoming supplies and verify them into inventory."
        onRowClick={(row) => navigate(`/donations/${row.id}`)}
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

      <Modal
        open={createOpen}
        title="Create Donation"
        description="Creates a donation record via POST /api/v1/donations/."
        onClose={() => setCreateOpen(false)}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Donation Number" required>
              <Input
                required
                value={donationNumber}
                onChange={(e) => setDonationNumber(e.target.value)}
                className="font-mono"
              />
            </Field>
            <Field label="Priority">
              <Select
                value={priority}
                onChange={(e) => setPriority(e.target.value as DonationPriority)}
              >
                {Object.values(DonationPriority).map((p) => (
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
              placeholder="Winter Wool Blankets & Coats Drive"
            />
          </Field>

          <Field label="Description">
            <Textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Condition notes, pallet count, or drop-off details"
            />
          </Field>

          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Donor Name">
              <Input value={donorName} onChange={(e) => setDonorName(e.target.value)} />
            </Field>
            <Field label="Donor Organization">
              <Input value={donorOrganization} onChange={(e) => setDonorOrganization(e.target.value)} />
            </Field>
            <Field label="Donor Email">
              <Input type="email" value={donorEmail} onChange={(e) => setDonorEmail(e.target.value)} />
            </Field>
            <Field label="Donor Phone">
              <Input value={donorPhone} onChange={(e) => setDonorPhone(e.target.value)} />
            </Field>
          </div>

          <Field label="Pickup Address">
            <Input value={pickupAddress} onChange={(e) => setPickupAddress(e.target.value)} />
          </Field>

          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Pickup Contact Name">
              <Input value={pickupContactName} onChange={(e) => setPickupContactName(e.target.value)} />
            </Field>
            <Field label="Pickup Contact Phone">
              <Input value={pickupContactPhone} onChange={(e) => setPickupContactPhone(e.target.value)} />
            </Field>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={createMutation.isPending}>
              Create Donation
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
