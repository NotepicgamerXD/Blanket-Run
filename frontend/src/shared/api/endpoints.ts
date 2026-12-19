// Typed API endpoints organized by feature

import { apiClient } from './client';
import type {
  // Auth
  AuthMeResponse,
  // Organizations
  Organization,
  CreateOrganizationRequest,
  UpdateOrganizationRequest,
  OrganizationMember,
  AddMemberRequest,
  UpdateMemberRequest,
  // Locations
  Location,
  // Items
  ItemCategory,
  Item,
  // Donations
  Donation,
  CreateDonationRequest,
  SubmitDonationRequest,
  ReceiveDonationRequest,
  VerifyDonationRequest,
  DonationVerificationHistory,
  DonationItem,
  // Inventory
  InventoryBatch,
  InventoryMovement,
  InventorySummary,
  InventoryFilters,
  // Requests
  ShelterRequest,
  CreateRequestRequest,
  ShelterRequestItem,
  // Optimization
  OptimizationRun,
  OptimizationProposal,
  ProposedMatch,
  // Allocations
  AllocationPlan,
  Allocation,
  ApproveAllocationRequest,
  RejectAllocationRequest,
  // Delivery
  DeliveryTask,
  DeliveryEvent,
  AcceptTaskRequest,
  PickupTaskRequest,
  CompleteTaskRequest,
  FailTaskRequest,
  // Files
  StoredFile,
  UploadIntentRequest,
  UploadIntentResponse,
  ConfirmUploadRequest,
  DownloadUrlResponse,
  // Analytics
  AnalyticsOverview,
  InventoryAnalytics,
  RequestAnalytics,
  AllocationAnalytics,
  DeliveryAnalytics,
  AuditLog,
  AuditFilters,
  // Pagination
  PaginatedResponse,
} from '@/shared/types/api';

// ============================================
// Auth
// ============================================
export const authApi = {
  me: () => apiClient.get<AuthMeResponse>('/auth/me'),
  validateToken: () => apiClient.post<{ valid: boolean }>('/auth/validate-token'),
  switchOrganization: (orgId: string) =>
    apiClient.post<{ success: boolean }>(`/auth/organizations/${orgId}/switch`),
};

// ============================================
// Organizations
// ============================================
export const organizationsApi = {
  list: (params?: { page?: number; page_size?: number; search?: string }) =>
    apiClient.getPaginated<Organization>('/organizations', params),

  get: (id: string) => apiClient.get<Organization>(`/organizations/${id}`),

  create: (data: CreateOrganizationRequest) => apiClient.post<Organization>('/organizations', data),

  update: (id: string, data: UpdateOrganizationRequest) =>
    apiClient.patch<Organization>(`/organizations/${id}`, data),

  delete: (id: string) => apiClient.delete<void>(`/organizations/${id}`),

  // Members
  listMembers: (orgId: string, params?: { page?: number; page_size?: number }) =>
    apiClient.getPaginated<OrganizationMember>(`/organizations/${orgId}/members`, params),

  addMember: (orgId: string, data: AddMemberRequest) =>
    apiClient.post<OrganizationMember>(`/organizations/${orgId}/members`, data),

  updateMember: (orgId: string, memberId: string, data: UpdateMemberRequest) =>
    apiClient.patch<OrganizationMember>(`/organizations/${orgId}/members/${memberId}`, data),

  removeMember: (orgId: string, memberId: string) =>
    apiClient.delete<void>(`/organizations/${orgId}/members/${memberId}`),
};

// ============================================
// Locations
// ============================================
export const locationsApi = {
  list: (orgId: string, params?: { page?: number; page_size?: number; is_active?: boolean }) =>
    apiClient.getPaginated<Location>(`/organizations/${orgId}/locations`, params),

  get: (orgId: string, id: string) => apiClient.get<Location>(`/organizations/${orgId}/locations/${id}`),

  create: (orgId: string, data: Omit<Location, 'id' | 'organization_id' | 'created_at' | 'updated_at'>) =>
    apiClient.post<Location>(`/organizations/${orgId}/locations`, data),

  update: (orgId: string, id: string, data: Partial<Location>) =>
    apiClient.patch<Location>(`/organizations/${orgId}/locations/${id}`, data),

  delete: (orgId: string, id: string) => apiClient.delete<void>(`/organizations/${orgId}/locations/${id}`),
};

// ============================================
// Items & Categories
// ============================================
export const itemsApi = {
  listCategories: (params?: { page?: number; page_size?: number; is_active?: boolean }) =>
    apiClient.getPaginated<ItemCategory>('/item-categories', params),

  getCategory: (id: string) => apiClient.get<ItemCategory>(`/item-categories/${id}`),

  listItems: (params?: { page?: number; page_size?: number; category_id?: string; is_active?: boolean; search?: string }) =>
    apiClient.getPaginated<Item>('/items', params),

  getItem: (id: string) => apiClient.get<Item>(`/items/${id}`),
};

// ============================================
// Donations
// ============================================
export const donationsApi = {
  list: (params?: {
    page?: number;
    page_size?: number;
    status?: string;
    organization_id?: string;
    date_from?: string;
    date_to?: string;
  }) => apiClient.getPaginated<Donation>('/donations', params),

  get: (id: string) => apiClient.get<Donation>(`/donations/${id}`),

  create: (data: CreateDonationRequest) => apiClient.post<Donation>('/donations', data),

  submit: (id: string, data: SubmitDonationRequest) => apiClient.post<Donation>(`/donations/${id}/submit`, data),

  addItem: (donationId: string, data: { item_id: string; declared_quantity: number; condition?: string; expiry_date?: string; notes?: string }) =>
    apiClient.post<DonationItem>(`/donations/${donationId}/items`, data),

  updateItem: (donationId: string, itemId: string, data: Partial<DonationItem>) =>
    apiClient.patch<DonationItem>(`/donations/${donationId}/items/${itemId}`, data),

  removeItem: (donationId: string, itemId: string) =>
    apiClient.delete<void>(`/donations/${donationId}/items/${itemId}`),

  // Upload
  createUploadIntent: (data: UploadIntentRequest) => apiClient.post<UploadIntentResponse>('/storage/upload-url', data),

  confirmUpload: (fileId: string) => apiClient.post<StoredFile>(`/storage/${fileId}/confirm`),

  // Verification (collection centre)
  receive: (id: string, data: ReceiveDonationRequest) => apiClient.post<Donation>(`/donations/${id}/receive`, data),

  verify: (id: string, data: VerifyDonationRequest) =>
    apiClient.patch<Donation>(`/donations/${id}/status`, data),

  getVerificationHistory: (id: string) =>
    apiClient.get<DonationVerificationHistory[]>(`/donations/${id}/verification-history`),

  cancel: (id: string) => apiClient.post<Donation>(`/donations/${id}/cancel`, {}),
};

// ============================================
// Inventory
// ============================================
export const inventoryApi = {
  listBatches: (filters?: InventoryFilters) => apiClient.getPaginated<InventoryBatch>('/inventory/batches', filters as Record<string, unknown>),

  getBatch: (id: string) => apiClient.get<InventoryBatch>(`/inventory/batches/${id}`),

  getBatchMovements: (id: string, params?: { page?: number; page_size?: number }) =>
    apiClient.getPaginated<InventoryMovement>(`/inventory/batches/${id}/movements`, params),

  getSummary: (params?: { organization_id?: string }) => apiClient.get<InventorySummary>('/inventory/summary', { params }),

  adjustQuantity: (batchId: string, data: { quantity: number; movement_type: string; notes?: string }) =>
    apiClient.post<InventoryMovement>(`/inventory/batches/${batchId}/adjust`, data),
};

// ============================================
// Shelter Requests
// ============================================
export const requestsApi = {
  list: (params?: {
    page?: number;
    page_size?: number;
    status?: string;
    organization_id?: string;
    urgency?: string;
  }) => apiClient.getPaginated<ShelterRequest>('/requests', params),

  get: (id: string) => apiClient.get<ShelterRequest>(`/requests/${id}`),

  create: (data: CreateRequestRequest) => apiClient.post<ShelterRequest>('/requests', data),

  update: (id: string, data: Partial<CreateRequestRequest>) =>
    apiClient.patch<ShelterRequest>(`/requests/${id}`, data),

  submit: (id: string) => apiClient.post<ShelterRequest>(`/requests/${id}/submit`, {}),

  cancel: (id: string) => apiClient.post<ShelterRequest>(`/requests/${id}/cancel`, {}),

  getAllocations: (id: string) => apiClient.get<Allocation[]>(`/requests/${id}/allocations`),

  getItems: (id: string) => apiClient.get<ShelterRequestItem[]>(`/requests/${id}/items`),
};

// ============================================
// Optimization
// ============================================
export const optimizationApi = {
  createRun: (data: { organization_id: string; request_ids?: string[]; batch_ids?: string[] }) =>
    apiClient.post<OptimizationRun>('/optimization/runs', data),

  getRun: (id: string) => apiClient.get<OptimizationRun>(`/optimization/runs/${id}`),

  getResult: (id: string) => apiClient.get<OptimizationProposal>(`/optimization/runs/${id}/result`),

  listRuns: (params?: { page?: number; page_size?: number; status?: string; organization_id?: string }) =>
    apiClient.getPaginated<OptimizationRun>('/optimization/runs', params),
};

// ============================================
// Allocation Plans
// ============================================
export const allocationsApi = {
  list: (params?: { page?: number; page_size?: number; status?: string; organization_id?: string }) =>
    apiClient.getPaginated<AllocationPlan>('/allocation-plans', params),

  get: (id: string) => apiClient.get<AllocationPlan>(`/allocation-plans/${id}`),

  approve: (id: string, data: ApproveAllocationRequest) =>
    apiClient.post<AllocationPlan>(`/allocation-plans/${id}/approve`, data),

  reject: (id: string, data: RejectAllocationRequest) =>
    apiClient.post<AllocationPlan>(`/allocation-plans/${id}/reject`, data),

  getAllocations: (planId: string) => apiClient.get<Allocation[]>(`/allocation-plans/${planId}/allocations`),
};

// ============================================
// Delivery / Volunteer Tasks
// ============================================
export const deliveryApi = {
  listTasks: (params?: {
    page?: number;
    page_size?: number;
    status?: string;
    volunteer_id?: string;
    organization_id?: string;
  }) => apiClient.getPaginated<DeliveryTask>('/delivery/tasks', params),

  getTask: (id: string) => apiClient.get<DeliveryTask>(`/delivery/tasks/${id}`),

  getTaskEvents: (id: string) => apiClient.get<DeliveryEvent[]>(`/deliveries/${id}/history`),

  // Volunteer actions
  accept: (id: string, data: AcceptTaskRequest) => apiClient.post<DeliveryTask>(`/delivery/tasks/${id}/accept`, data),

  pickup: (id: string, data: PickupTaskRequest) => apiClient.post<DeliveryTask>(`/delivery/tasks/${id}/pickup`, data),

  complete: (id: string, data: CompleteTaskRequest) => apiClient.post<DeliveryTask>(`/delivery/tasks/${id}/complete`, data),

  fail: (id: string, data: FailTaskRequest) => apiClient.post<DeliveryTask>(`/delivery/tasks/${id}/fail`, data),
};

// ============================================
// Files
// ============================================
export const filesApi = {
  getDownloadUrl: (fileId: string) => apiClient.get<DownloadUrlResponse>(`/storage/${fileId}/download-url`),
};

// ============================================
// Analytics
// ============================================
export const analyticsApi = {
  getOverview: (params?: { organization_id?: string }) =>
    apiClient.get<AnalyticsOverview>('/analytics/overview', { params }),

  getInventory: (params?: { organization_id?: string }) =>
    apiClient.get<InventoryAnalytics>('/analytics/inventory', { params }),

  getRequests: (params?: { organization_id?: string }) =>
    apiClient.get<RequestAnalytics>('/analytics/requests', { params }),

  getAllocations: (params?: { organization_id?: string }) =>
    apiClient.get<AllocationAnalytics>('/analytics/allocations', { params }),

  getDeliveries: (params?: { organization_id?: string }) =>
    apiClient.get<DeliveryAnalytics>('/analytics/deliveries', { params }),

  getAuditLogs: (filters?: AuditFilters) =>
    apiClient.getPaginated<AuditLog>('/analytics/audit', filters as Record<string, unknown>),
};
