// Strictly mapped to backend/app/ routes (76 endpoints across 10 routers)

import { apiClient } from './client';
import type {
  AddDonationItemParams,
  AddRequestItemParams,
  AllocationDetail,
  AllocationListItem,
  AuthMeResponse,
  BackendPaginatedResponse,
  CreateDeliveryTaskRequest,
  CreateDonationParams,
  CreateInventoryBatchParams,
  CreateRequestParams,
  CreateVolunteerRequest,
  DeliveryTaskDetail,
  DeliveryTaskListItem,
  DevLoginRequest,
  DevLoginResponse,
  DonationDetail,
  DonationListItem,
  DownloadUrlResponse,
  HealthResponse,
  InventoryBatchDetail,
  InventoryBatchSummary,
  InventoryMovement,
  OptimizationRunDetail,
  OptimizationRunRequest,
  OptimizationRunResponse,
  OptimizationRunResultResponse,
  OptimizationRunSummary,
  OrganizationSummary,
  PasswordLoginRequest,
  ProposalDetail,
  ReceiveDonationRequest,
  RegisterRequest,
  RequestDetail,
  StatusHistoryEntry,
  StoredFileDetail,
  StoredFileListItem,
  SwitchOrganizationResponse,
  UpdateVolunteerRequest,
  UploadUrlResponse,
  ValidateTokenResponse,
  VolunteerDetail,
  VolunteerListItem,
} from '@/shared/types/api';

// ============================================
// Health
// ============================================
export const healthApi = {
  get: () => apiClient.get<HealthResponse>('/health'),
  live: () => apiClient.get<{ status: string }>('/health/live'),
  ready: () => apiClient.get<{ status: string; database: string }>('/health/ready'),
};

// ============================================
// Auth (/auth)
// ============================================
export const authApi = {
  me: () => apiClient.get<AuthMeResponse>('/auth/me'),
  listOrganizations: () => apiClient.get<OrganizationSummary[]>('/auth/organizations'),
  switchOrganization: (orgId: string) =>
    apiClient.post<SwitchOrganizationResponse>(`/auth/organizations/${orgId}/switch`),
  validateToken: (token: string) =>
    apiClient.post<ValidateTokenResponse>('/auth/validate-token', { token }),
  devLogin: (body?: DevLoginRequest) =>
    apiClient.post<DevLoginResponse>('/auth/dev-login', body ?? {}),
  register: (body: RegisterRequest) =>
    apiClient.post<DevLoginResponse>('/auth/register', body),
  loginWithPassword: (body: PasswordLoginRequest) =>
    apiClient.post<DevLoginResponse>('/auth/login', body),
};

// ============================================
// Donations (/donations)
// ============================================
export const donationsApi = {
  list: (params?: { page?: number; page_size?: number; status?: string }) =>
    apiClient.get<BackendPaginatedResponse<DonationListItem>>('/donations/', params),

  get: (donationId: string) => apiClient.get<DonationDetail>(`/donations/${donationId}`),

  create: (params: CreateDonationParams) =>
    apiClient.post<{ donation_id: string; donation_number: string; status: string; message: string }>(
      '/donations/',
      undefined,
      params as unknown as Record<string, unknown>,
    ),

  updateStatus: (donationId: string, status: string) =>
    apiClient.patch<{ donation_id: string; status: string; message: string }>(
      `/donations/${donationId}/status`,
      undefined,
      { status },
    ),

  cancel: (donationId: string, reason: string) =>
    apiClient.post<{ donation_id: string; status: string; message: string }>(
      `/donations/${donationId}/cancel`,
      undefined,
      { reason },
    ),

  addItem: (donationId: string, params: AddDonationItemParams) =>
    apiClient.post<{ item_id: string; message: string }>(
      `/donations/${donationId}/items`,
      undefined,
      params as unknown as Record<string, unknown>,
    ),

  receive: (donationId: string, body: ReceiveDonationRequest) =>
    apiClient.post<{ donation_id: string; status: string; message: string }>(
      `/donations/${donationId}/receive`,
      body,
    ),
};

// ============================================
// Inventory (/inventory)
// ============================================
export const inventoryApi = {
  listBatches: (params?: { page?: number; page_size?: number; status?: string; location?: string }) =>
    apiClient.get<BackendPaginatedResponse<InventoryBatchSummary>>('/inventory/batches', params),

  getBatch: (batchId: string) => apiClient.get<InventoryBatchDetail>(`/inventory/batches/${batchId}`),

  createBatch: (params: CreateInventoryBatchParams) =>
    apiClient.post<{ batch_id: string; status: string; message: string }>(
      '/inventory/batches',
      undefined,
      params as unknown as Record<string, unknown>,
    ),

  getBatchMovements: (batchId: string, limit = 100) =>
    apiClient.get<InventoryMovement[]>(`/inventory/batches/${batchId}/movements`, { limit }),

  listMovements: (limit = 200) => apiClient.get<InventoryMovement[]>('/inventory/movements', { limit }),

  reserve: (batchId: string, params: { quantity: number; reference_type?: string; reference_id?: string }) =>
    apiClient.post<{
      batch_id: string;
      quantity_available: number;
      quantity_reserved: number;
      message: string;
    }>(`/inventory/batches/${batchId}/reserve`, undefined, params),

  release: (batchId: string, params: { quantity: number; reference_type?: string; reference_id?: string }) =>
    apiClient.post<{
      batch_id: string;
      quantity_available: number;
      quantity_reserved: number;
      message: string;
    }>(`/inventory/batches/${batchId}/release`, undefined, params),

  pickup: (batchId: string, params: { quantity: number; reference_type?: string; reference_id?: string }) =>
    apiClient.post<{
      batch_id: string;
      quantity_reserved: number;
      quantity_in_transit: number;
      message: string;
    }>(`/inventory/batches/${batchId}/pickup`, undefined, params),

  deliver: (batchId: string, params: { quantity: number; reference_type?: string; reference_id?: string }) =>
    apiClient.post<{
      batch_id: string;
      quantity_in_transit: number;
      quantity_delivered: number;
      message: string;
    }>(`/inventory/batches/${batchId}/deliver`, undefined, params),

  returnStock: (
    batchId: string,
    params: { quantity: number; condition: 'good' | 'damaged' | 'expired'; reference_type?: string; reference_id?: string },
  ) =>
    apiClient.post<{
      batch_id: string;
      quantity_available: number;
      quantity_delivered: number;
      message: string;
    }>(`/inventory/batches/${batchId}/return`, undefined, params),

  adjust: (batchId: string, params: { adjustment: number; reason: string }) =>
    apiClient.post<{
      batch_id: string;
      quantity_total: number;
      quantity_available: number;
      message: string;
    }>(`/inventory/batches/${batchId}/adjust`, undefined, params),
};

// ============================================
// Requests (/requests)
// ============================================
export const requestsApi = {
  list: (params?: { page?: number; page_size?: number; status?: string; priority?: string }) =>
    apiClient.get<BackendPaginatedResponse<RequestDetail>>('/requests/', params),

  get: (requestId: string) => apiClient.get<RequestDetail>(`/requests/${requestId}`),

  create: (params: CreateRequestParams) =>
    apiClient.post<{ request_id: string; request_number: string; status: string; message: string }>(
      '/requests/',
      undefined,
      params as unknown as Record<string, unknown>,
    ),

  submit: (requestId: string) =>
    apiClient.post<{ request_id: string; status: string; message: string }>(`/requests/${requestId}/submit`),

  approve: (requestId: string) =>
    apiClient.post<{ request_id: string; status: string; approved_at: string | null; message: string }>(
      `/requests/${requestId}/approve`,
    ),

  cancel: (requestId: string, reason: string) =>
    apiClient.post<{ request_id: string; status: string; message: string }>(
      `/requests/${requestId}/cancel`,
      undefined,
      { reason },
    ),

  addItem: (requestId: string, params: AddRequestItemParams) =>
    apiClient.post<{ item_id: string; message: string }>(
      `/requests/${requestId}/items`,
      undefined,
      params as unknown as Record<string, unknown>,
    ),

  updateItem: (itemId: string, quantity_requested: number) =>
    apiClient.patch<{ item_id: string; quantity_requested: number; message: string }>(
      `/requests/items/${itemId}`,
      undefined,
      { quantity_requested },
    ),

  removeItem: (itemId: string) => apiClient.delete<void>(`/requests/items/${itemId}`),

  allocateItem: (itemId: string, quantity: number) =>
    apiClient.post<{ item_id: string; quantity_allocated: number; message: string }>(
      `/requests/items/${itemId}/allocate`,
      undefined,
      { quantity },
    ),

  fulfillItem: (itemId: string, quantity: number) =>
    apiClient.post<{ item_id: string; quantity_fulfilled: number; is_fulfilled: boolean; message: string }>(
      `/requests/items/${itemId}/fulfill`,
      undefined,
      { quantity },
    ),
};

// ============================================
// Optimization (/optimization)
// ============================================
export const optimizationApi = {
  listRuns: (params?: { page?: number; page_size?: number }) =>
    apiClient.get<OptimizationRunSummary[]>('/optimization/runs', params),

  createRun: (body: OptimizationRunRequest) =>
    apiClient.post<OptimizationRunResponse>('/optimization/runs', body),

  getRun: (runId: string) => apiClient.get<OptimizationRunDetail>(`/optimization/runs/${runId}`),

  getResult: (runId: string) =>
    apiClient.get<OptimizationRunResultResponse>(`/optimization/runs/${runId}/result`),
};

// ============================================
// Allocations (/allocations)
// ============================================
export const allocationsApi = {
  getProposal: (proposalId: string) =>
    apiClient.get<ProposalDetail>(`/allocations/proposals/${proposalId}`),

  approveProposal: (proposalId: string) =>
    apiClient.post<{ allocation_id: string; proposal_id: string; status: string; message: string }>(
      `/allocations/proposals/${proposalId}/approve`,
    ),

  rejectProposal: (proposalId: string, reason: string) =>
    apiClient.post<{ proposal_id: string; status: string; message: string }>(
      `/allocations/proposals/${proposalId}/reject`,
      { reason },
    ),

  list: (params?: { page?: number; page_size?: number; status?: string }) =>
    apiClient.get<BackendPaginatedResponse<AllocationListItem>>('/allocations/allocations', params),

  get: (allocationId: string) =>
    apiClient.get<AllocationDetail>(`/allocations/allocations/${allocationId}`),

  approve: (allocationId: string) =>
    apiClient.post<{ allocation_id: string; status: string; approved_at: string | null; message: string }>(
      `/allocations/allocations/${allocationId}/approve`,
    ),

  reject: (allocationId: string, reason: string) =>
    apiClient.post<{ allocation_id: string; status: string; message: string }>(
      `/allocations/allocations/${allocationId}/reject`,
      { reason },
    ),

  reserve: (allocationId: string) =>
    apiClient.post<{
      allocation_id: string;
      status: string;
      reserved_at: string | null;
      expires_at: string | null;
      message: string;
    }>(`/allocations/allocations/${allocationId}/reserve`),

  fulfill: (allocationId: string, quantity: number) =>
    apiClient.post<{
      allocation_id: string;
      status: string;
      quantity_fulfilled: number;
      quantity_remaining: number;
      fulfilled_at: string | null;
    }>(`/allocations/allocations/${allocationId}/fulfill`, undefined, { quantity }),

  cancel: (allocationId: string, reason: string) =>
    apiClient.post<{
      allocation_id: string;
      status: string;
      cancelled_at: string | null;
      cancellation_reason: string | null;
    }>(`/allocations/allocations/${allocationId}/cancel`, { reason }),

  revalidate: (allocationId: string) =>
    apiClient.post<{ allocation_id: string; valid?: boolean; issues?: string[]; [key: string]: unknown }>(
      `/allocations/allocations/${allocationId}/revalidate`,
    ),

  history: (allocationId: string) =>
    apiClient.get<{ allocation_id: string; current_status: string; history: StatusHistoryEntry[] }>(
      `/allocations/allocations/${allocationId}/history`,
    ),

  expireReservations: () =>
    apiClient.post<{ expired_count: number; message: string }>('/allocations/admin/expire-reservations'),

  markStaleProposals: () =>
    apiClient.post<{ stale_count: number; message: string }>('/allocations/admin/mark-stale-proposals'),
};

// ============================================
// Deliveries (/deliveries)
// ============================================
export const deliveriesApi = {
  list: (params?: {
    page?: number;
    page_size?: number;
    status?: string;
    volunteer_id?: string;
    allocation_id?: string;
  }) => apiClient.get<BackendPaginatedResponse<DeliveryTaskListItem>>('/deliveries/', params),

  get: (taskId: string) => apiClient.get<DeliveryTaskDetail>(`/deliveries/${taskId}`),

  create: (body: CreateDeliveryTaskRequest) =>
    apiClient.post<{ task_id: string; status: string; message: string }>('/deliveries/', body),

  assign: (taskId: string, volunteer_id: string) =>
    apiClient.post<{ task_id: string; status: string; assigned_volunteer_id: string; message: string }>(
      `/deliveries/${taskId}/assign`,
      { volunteer_id },
    ),

  acceptReject: (taskId: string, accept: boolean, reason?: string) =>
    apiClient.post<{ task_id: string; status: string; message: string }>(
      `/deliveries/${taskId}/accept-reject`,
      { accept, reason: reason || null },
    ),

  pickup: (taskId: string, quantity: number) =>
    apiClient.post<{ task_id: string; status: string; quantity_picked_up: number; message: string }>(
      `/deliveries/${taskId}/pickup`,
      { quantity },
    ),

  deliver: (taskId: string, quantity: number) =>
    apiClient.post<{ task_id: string; status: string; quantity_delivered: number; message: string }>(
      `/deliveries/${taskId}/deliver`,
      { quantity },
    ),

  fail: (taskId: string, reason: string, quantity_failed: number) =>
    apiClient.post<{ task_id: string; status: string; quantity_failed: number; message: string }>(
      `/deliveries/${taskId}/fail`,
      { reason, quantity_failed },
    ),

  discrepancy: (taskId: string, reason: string, quantity: number) =>
    apiClient.post<{ task_id: string; status: string; discrepancy_quantity: number; message: string }>(
      `/deliveries/${taskId}/discrepancy`,
      { reason, quantity },
    ),

  initiateReturn: (taskId: string, quantity: number, reason: string) =>
    apiClient.post<{ task_id: string; status: string; message: string }>(
      `/deliveries/${taskId}/return`,
      { quantity, reason },
    ),

  confirmReturn: (taskId: string, quantity: number, condition: 'good' | 'damaged' | 'expired') =>
    apiClient.post<{ task_id: string; status: string; quantity_returned: number; message: string }>(
      `/deliveries/${taskId}/return/confirm`,
      { quantity, condition },
    ),

  reassign: (taskId: string, volunteer_id: string, reason: string) =>
    apiClient.post<{ task_id: string; status: string; assigned_volunteer_id: string; message: string }>(
      `/deliveries/${taskId}/reassign`,
      { volunteer_id, reason },
    ),

  cancel: (taskId: string, reason: string) =>
    apiClient.post<{ task_id: string; status: string; message: string }>(
      `/deliveries/${taskId}/cancel`,
      { reason },
    ),

  history: (taskId: string) =>
    apiClient.get<{ task_id: string; current_status: string; history: StatusHistoryEntry[] }>(
      `/deliveries/${taskId}/history`,
    ),
};

// ============================================
// Volunteers (/volunteers)
// ============================================
export const volunteersApi = {
  list: (params?: {
    page?: number;
    page_size?: number;
    status?: string;
    is_available?: boolean;
    service_area?: string;
  }) => apiClient.get<BackendPaginatedResponse<VolunteerListItem>>('/volunteers/', params),

  get: (volunteerId: string) => apiClient.get<VolunteerDetail>(`/volunteers/${volunteerId}`),

  create: (body: CreateVolunteerRequest) =>
    apiClient.post<{ volunteer_id: string; status: string; message: string }>('/volunteers/', body),

  update: (volunteerId: string, body: UpdateVolunteerRequest) =>
    apiClient.patch<{ volunteer_id: string; message: string }>(`/volunteers/${volunteerId}`, body),

  activate: (volunteerId: string) =>
    apiClient.post<{ volunteer_id: string; status: string; message: string }>(
      `/volunteers/${volunteerId}/activate`,
      {},
    ),

  deactivate: (volunteerId: string, reason: string) =>
    apiClient.post<{ volunteer_id: string; status: string; message: string }>(
      `/volunteers/${volunteerId}/deactivate`,
      { reason },
    ),

  suspend: (volunteerId: string, reason: string) =>
    apiClient.post<{ volunteer_id: string; status: string; message: string }>(
      `/volunteers/${volunteerId}/suspend`,
      { reason },
    ),

  setAvailability: (volunteerId: string, is_available: boolean, notes?: string) =>
    apiClient.post<{ volunteer_id: string; is_available: boolean; message: string }>(
      `/volunteers/${volunteerId}/availability`,
      undefined,
      { is_available, notes },
    ),

  checkEligibility: (
    volunteerId: string,
    params?: {
      task_quantity?: number;
      required_skills?: string;
      required_certifications?: string;
      delivery_distance_km?: number;
    },
  ) =>
    apiClient.get<{ eligible: boolean; reasons?: string[]; [key: string]: unknown }>(
      `/volunteers/${volunteerId}/eligibility`,
      params,
    ),

  findEligible: (params?: {
    task_quantity?: number;
    required_skills?: string;
    required_certifications?: string;
    delivery_distance_km?: number;
    limit?: number;
  }) =>
    apiClient.get<{ eligible_volunteers: Array<Record<string, unknown>>; count: number }>(
      '/volunteers/eligible',
      params,
    ),
};

// ============================================
// Storage (/storage)
// ============================================
export const storageApi = {
  list: (params?: { page?: number; page_size?: number; status?: string; file_type?: string }) =>
    apiClient.get<BackendPaginatedResponse<StoredFileListItem>>('/storage/', params),

  get: (fileId: string) => apiClient.get<StoredFileDetail>(`/storage/${fileId}`),

  createUploadUrl: (params: { filename: string; content_type: string; file_size: number }) =>
    apiClient.post<UploadUrlResponse>('/storage/upload-url', undefined, params),

  confirmUpload: (fileId: string, checksum?: string) =>
    apiClient.post<{ file_id: string; status: string; message: string }>(
      `/storage/${fileId}/confirm`,
      undefined,
      checksum ? { checksum } : undefined,
    ),

  getDownloadUrl: (fileId: string, expiration = 3600) =>
    apiClient.get<DownloadUrlResponse>(`/storage/${fileId}/download-url`, { expiration }),

  delete: (fileId: string, permanent = false) =>
    apiClient.delete<{ file_id: string; status: string; message: string }>(`/storage/${fileId}`, {
      permanent,
    }),
};
