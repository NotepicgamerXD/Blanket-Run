import { useState, type ChangeEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, Info, Lock, Trash2, Upload } from 'lucide-react';
import { storageApi } from '@/shared/api/endpoints';
import { StorageStatus } from '@/shared/constants/enums';
import {
  Button,
  ConfirmDialog,
  DataTable,
  DetailPanel,
  FilterBar,
  PageHeader,
  ResponsiveDrawer,
  Select,
  StatusBadge,
  useToast,
  type Column,
} from '@/shared/components';
import { useAuth } from '@/features/auth/hooks/useAuth';
import type { StoredFileListItem } from '@/shared/types/api';
import { formatBytes, formatDateTime, shortUuid } from '@/shared/utils/format';
import { PREVIEW_STORED_FILES } from '@/shared/preview/previewData';

export function StoragePage() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const { activeOrganizationId, isPreviewMode } = useAuth();

  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [selectedFileId, setSelectedFileId] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<StoredFileListItem | null>(null);

  const filesQuery = useQuery({
    queryKey: ['storage', activeOrganizationId, page, statusFilter],
    queryFn: () =>
      storageApi.list({
        page,
        page_size: 20,
        status: statusFilter || undefined,
      }),
    enabled: !isPreviewMode,
  });

  const detailQuery = useQuery({
    queryKey: ['storage', 'detail', selectedFileId],
    queryFn: () => storageApi.get(selectedFileId!),
    enabled: Boolean(selectedFileId) && !isPreviewMode,
  });

  const previewDetail =
    isPreviewMode && selectedFileId
      ? (() => {
          const found = PREVIEW_STORED_FILES.find((f) => f.id === selectedFileId);
          return found
            ? {
                ...found,
                organization_id: 'preview-org',
                storage_key: `preview/${found.original_filename}`,
                bucket_name: 'blanket-run-preview',
                region: 'us-east-1',
                checksum: 'preview-sha256',
                width: null,
                height: null,
                page_count: null,
                uploaded_by: 'preview-user',
                completed_at: found.created_at,
                deleted_at: null,
              }
            : undefined;
        })()
      : undefined;

  const activeFileDetail = isPreviewMode ? previewDetail : detailQuery.data;

  const uploadMutation = useMutation({
    mutationFn: async (file: File) => {
      const presigned = await storageApi.createUploadUrl({
        filename: file.name,
        content_type: file.type || 'application/octet-stream',
        file_size: file.size || 1,
      });
      const putRes = await fetch(presigned.upload_url, {
        method: 'PUT',
        headers: { 'Content-Type': file.type || 'application/octet-stream' },
        body: file,
      });
      if (!putRes.ok) {
        throw new Error(`Upload to S3 failed (${putRes.status})`);
      }
      return storageApi.confirmUpload(presigned.file_id);
    },
    onSuccess: () => {
      toast.success('File uploaded & confirmed');
      queryClient.invalidateQueries({ queryKey: ['storage'] });
    },
    onError: (err) => toast.error('Upload failed', err instanceof Error ? err.message : undefined),
  });

  const deleteMutation = useMutation({
    mutationFn: (fileId: string) => storageApi.delete(fileId, false),
    onSuccess: () => {
      toast.success('File moved to trash');
      setDeleteTarget(null);
      if (selectedFileId === deleteTarget?.id) {
        setSelectedFileId(null);
      }
      queryClient.invalidateQueries({ queryKey: ['storage'] });
    },
    onError: (err) => toast.error('Delete failed', err instanceof Error ? err.message : undefined),
  });

  const handleDownload = async (fileId: string) => {
    if (isPreviewMode) {
      toast.info('Preview Mode', 'Sign in to generate live S3 presigned download URLs.');
      return;
    }
    try {
      const res = await storageApi.getDownloadUrl(fileId);
      window.open(res.download_url, '_blank', 'noopener,noreferrer');
    } catch (err) {
      toast.error('Download link failed', err instanceof Error ? err.message : undefined);
    }
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      uploadMutation.mutate(file);
      e.target.value = '';
    }
  };

  const columns: Column<StoredFileListItem>[] = [
    {
      key: 'name',
      header: 'Filename',
      render: (f) => <span className="font-medium text-ink">{f.original_filename}</span>,
    },
    {
      key: 'type',
      header: 'Type',
      render: (f) => <span className="text-xs text-ink-muted">{f.file_type}</span>,
    },
    {
      key: 'size',
      header: 'Size',
      align: 'right',
      render: (f) => <span className="font-mono text-xs">{formatBytes(f.file_size)}</span>,
    },
    {
      key: 'status',
      header: 'Status',
      render: (f) => <StatusBadge value={f.status} />,
    },
    {
      key: 'created_at',
      header: 'Uploaded',
      align: 'right',
      render: (f) => <span className="text-xs text-ink-muted">{formatDateTime(f.created_at)}</span>,
    },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (f) => (
        <div className="flex justify-end gap-1" onClick={(e) => e.stopPropagation()}>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setSelectedFileId(f.id)}
            icon={<Info className="h-3.5 w-3.5" />}
          >
            Metadata
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => handleDownload(f.id)}
            icon={<Download className="h-3.5 w-3.5" />}
          >
            Presigned Download
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={isPreviewMode || deleteMutation.isPending}
            onClick={() => setDeleteTarget(f)}
            icon={<Trash2 className="h-3.5 w-3.5" />}
          >
            Delete
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Document & Proof Storage"
        description="Private organization-scoped S3 object storage accessed exclusively via short-lived presigned URLs."
        breadcrumbs={[{ label: 'Operations', to: '/' }, { label: 'File Storage' }]}
        actions={
          <label className="inline-flex">
            <input
              type="file"
              className="hidden"
              disabled={isPreviewMode || uploadMutation.isPending}
              onChange={handleFileChange}
            />
            <span
              className={`inline-flex h-9 items-center gap-2 rounded-lg bg-primary-600 px-3.5 text-sm font-medium text-white shadow-xs transition-colors ${
                isPreviewMode || uploadMutation.isPending
                  ? 'opacity-50 cursor-not-allowed'
                  : 'cursor-pointer hover:bg-primary-700'
              }`}
            >
              <Upload className="h-4 w-4" />
              {uploadMutation.isPending ? 'Uploading…' : 'Upload File'}
            </span>
          </label>
        }
      />

      <div className="flex items-center gap-2 rounded-xl border border-border bg-surface px-4 py-2.5 text-xs text-ink-muted">
        <Lock className="h-3.5 w-3.5 text-teal-700 shrink-0" />
        <span>
          Access control: S3 object keys are private. Downloads require a freshly generated presigned URL via{' '}
          <code className="font-mono">GET /api/v1/storage/{'{file_id}'}/download-url</code>.
        </span>
      </div>

      <FilterBar>
        <div className="w-48">
          <Select
            aria-label="Filter files by status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All statuses</option>
            {Object.values(StorageStatus).map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </Select>
        </div>
      </FilterBar>

      <DataTable
        columns={columns}
        rows={
          isPreviewMode
            ? PREVIEW_STORED_FILES.filter((f) => !statusFilter || f.status === statusFilter)
            : (filesQuery.data?.items ?? [])
        }
        rowKey={(f) => f.id}
        isLoading={!isPreviewMode && filesQuery.isLoading}
        error={filesQuery.error instanceof Error ? filesQuery.error.message : null}
        onRetry={() => filesQuery.refetch()}
        onRowClick={(f) => setSelectedFileId(f.id)}
        emptyTitle="No files uploaded"
        emptyDescription="Upload delivery receipts, verification photos, or manifests via presigned URLs."
        pagination={
          !isPreviewMode && filesQuery.data
            ? {
                page,
                pageSize: filesQuery.data.limit,
                total: filesQuery.data.total,
                onPageChange: setPage,
              }
            : undefined
        }
      />

      <ResponsiveDrawer
        open={Boolean(selectedFileId)}
        title={activeFileDetail?.original_filename || 'File Metadata'}
        description="Private object metadata (key is never exposed as a public URL)."
        onClose={() => setSelectedFileId(null)}
      >
        {activeFileDetail ? (
          <div className="space-y-4">
            <DetailPanel
              title="Object Attributes"
              rows={[
                { label: 'File ID', value: <span className="font-mono text-xs">{shortUuid(activeFileDetail.id)}</span> },
                { label: 'MIME Type', value: <span className="font-mono text-xs">{activeFileDetail.content_type}</span> },
                { label: 'Size', value: formatBytes(activeFileDetail.file_size) },
                { label: 'Status', value: <StatusBadge value={activeFileDetail.status} /> },
                { label: 'Checksum', value: <span className="font-mono text-xs">{activeFileDetail.checksum || '—'}</span> },
                { label: 'Uploaded By', value: <span className="font-mono text-xs">{shortUuid(activeFileDetail.uploaded_by)}</span> },
                { label: 'Region', value: activeFileDetail.region },
                { label: 'Completed At', value: formatDateTime(activeFileDetail.completed_at) },
              ]}
            />
            <Button
              className="w-full"
              disabled={isPreviewMode}
              onClick={() => handleDownload(activeFileDetail.id)}
              icon={<Download className="h-4 w-4" />}
            >
              Generate Presigned Download URL
            </Button>
          </div>
        ) : (
          <p className="text-xs text-ink-muted">Loading file metadata…</p>
        )}
      </ResponsiveDrawer>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Stored File"
        description={`Move "${deleteTarget?.original_filename}" to trash?`}
        confirmLabel="Move to Trash"
        isLoading={deleteMutation.isPending}
        onConfirm={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
