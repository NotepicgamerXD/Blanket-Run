// TypeScript types matching backend/app/ Pydantic schemas and endpoint responses 1:1

import type {
  AllocationStatus,
  DeliveryStatus,
  DonationPriority,
  DonationStatus,
  FileType,
  InventoryBatchStatus,
  ItemCategory,
  MembershipRole,
  MovementType,
  OptimizationRunStatus,
  OrganizationStatus,
  RequestPriority,
  RequestStatus,
  StorageStatus,
  UnitOfMeasure,
  VolunteerStatus,
} from '@/shared/constants/enums';

// Backend paginated response shape ({ items, total, limit, offset })
export interface BackendPaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface ApiErrorBody {
  code?: string;
  message?: string;
  detail?: string;
  details?: Record<string, unknown>;
  request_id?: string;
}

// ============================================
// Health (/health*)
// ============================================
export interface HealthResponse {
  status: string;
  version: string;
  environment: string;
  database: string;
  checks: Record<string, string>;
}

// ============================================
// Auth (/auth*)
// ============================================
export interface AuthMeResponse {
  user_id: string;
  email: string;
  full_name: string;
  organization_id: string;
  organization_name: string;
}

export interface OrganizationSummary {
  id: string;
  name: string;
  slug: string;
  status: OrganizationStatus | string;
}

export interface SwitchOrganizationResponse {
  organization_id: string;
  message: string;
}

export interface ValidateTokenResponse {
  valid: boolean;
  user_id: string | null;
  email: string | null;
  organization_id: string | null;
  role: MembershipRole | null;
  permissions: string[];
}

export interface DevLoginRequest {
  email?: string;
  full_name?: string;
  role?: MembershipRole;
}

export interface RegisterRequest {
  email: string;
  full_name: string;
  password: string;
  organization_name?: string;
  role?: MembershipRole;
}

export interface PasswordLoginRequest {
  email: string;
  password: string;
}

export interface DevLoginResponse {
  access_token: string;
  token_type: string;
  user_id: string;
  email: string;
  full_name: string;
  organization_id: string;
  organization_name: string;
  role: MembershipRole;
}

// ============================================
// Donations (/donations*)
// ============================================
export interface DonationListItem {
  id: string;
  donation_number: string;
  title: string;
  status: DonationStatus;
  priority: DonationPriority;
  donor_name: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface DonationItemDetail {
  id: string;
  sku: string;
  name: string;
  category: ItemCategory | string | null;
  unit_of_measure: UnitOfMeasure | string;
  quantity_pledged: number;
  quantity_received: number;
  quantity_verified: number;
  condition_notes: string | null;
  is_damaged: boolean;
  is_expired: boolean;
}

export interface DonationDetail {
  id: string;
  donation_number: string;
  title: string;
  description: string | null;
  status: DonationStatus;
  priority: DonationPriority;
  donor_name: string | null;
  donor_email: string | null;
  donor_phone: string | null;
  donor_organization: string | null;
  scheduled_pickup_at: string | null;
  actual_pickup_at: string | null;
  received_at: string | null;
  verified_at: string | null;
  pickup_address: string | null;
  pickup_contact_name: string | null;
  pickup_contact_phone: string | null;
  created_by: string;
  received_by: string | null;
  verified_by: string | null;
  items: DonationItemDetail[];
  created_at: string | null;
  updated_at: string | null;
}

export interface CreateDonationParams {
  donation_number: string;
  title: string;
  description?: string;
  priority?: DonationPriority;
  donor_name?: string;
  donor_email?: string;
  donor_phone?: string;
  donor_organization?: string;
  scheduled_pickup_at?: string;
  pickup_address?: string;
  pickup_contact_name?: string;
  pickup_contact_phone?: string;
}

export interface AddDonationItemParams {
  sku: string;
  name: string;
  unit_of_measure: UnitOfMeasure | string;
  quantity_pledged: number;
  category?: ItemCategory | string;
  description?: string;
  item_id?: string;
}

export interface ReceiveDonationItemPayload {
  item_id: string;
  quantity_received: number;
  condition_notes?: string;
  is_damaged?: boolean;
  is_expired?: boolean;
}

export interface ReceiveDonationRequest {
  items: ReceiveDonationItemPayload[];
}

// ============================================
// Inventory (/inventory*)
// ============================================
export interface InventoryBatchSummary {
  id: string;
  sku: string;
  name: string;
  category: ItemCategory | string;
  unit_of_measure: UnitOfMeasure | string;
  quantity_total: number;
  quantity_available: number;
  quantity_reserved: number;
  quantity_in_transit: number;
  quantity_delivered: number;
  status: InventoryBatchStatus;
  location: string | null;
  expiration_date: string | null;
}

export interface InventoryBatchDetail extends InventoryBatchSummary {
  organization_id: string;
  latitude: number | null;
  longitude: number | null;
  received_date: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface CreateInventoryBatchParams {
  sku: string;
  name: string;
  category: ItemCategory | string;
  unit_of_measure: UnitOfMeasure | string;
  quantity_total: number;
  quantity_available?: number;
  location?: string;
  latitude?: number;
  longitude?: number;
  expiration_date?: string;
  received_date?: string;
  item_id?: string;
}

export interface InventoryMovement {
  id: string;
  batch_id: string;
  type: MovementType;
  quantity: number;
  quantity_before: number;
  quantity_after: number;
  reference_type: string | null;
  reference_id: string | null;
  actor_id: string;
  notes: string | null;
  created_at: string | null;
}

// ============================================
// Requests (/requests*)
// ============================================
export interface RequestItemDetail {
  id: string;
  sku: string;
  name: string;
  category: ItemCategory | string | null;
  unit_of_measure: UnitOfMeasure | string;
  quantity_requested: number;
  quantity_fulfilled: number;
  quantity_allocated: number;
  is_fulfilled: boolean;
}

export interface RequestDetail {
  id: string;
  request_number: string;
  title: string;
  description: string | null;
  status: RequestStatus;
  priority: RequestPriority;
  needed_by: string | null;
  delivery_address: string | null;
  delivery_instructions: string | null;
  contact_name: string | null;
  contact_phone: string | null;
  contact_email: string | null;
  created_by: string;
  approved_by: string | null;
  approved_at: string | null;
  items: RequestItemDetail[];
  created_at: string | null;
  updated_at: string | null;
}

export interface CreateRequestParams {
  request_number: string;
  title: string;
  description?: string;
  priority?: RequestPriority;
  needed_by?: string;
  delivery_address?: string;
  delivery_instructions?: string;
  contact_name?: string;
  contact_phone?: string;
  contact_email?: string;
}

export interface AddRequestItemParams {
  sku: string;
  name: string;
  unit_of_measure: UnitOfMeasure | string;
  quantity_requested: number;
  category?: ItemCategory | string;
  description?: string;
  item_id?: string;
}

// ============================================
// Optimization (/optimization*)
// ============================================
export interface OptimizationRunRequest {
  category_filter?: string[] | null;
  location_filter?: string | null;
  priority_filter?: RequestPriority[] | null;
  needed_by_before?: string | null;
  time_limit_seconds?: number;
  max_solutions?: number;
  min_fill_rate?: number;
  respect_priority?: boolean;
  respect_expiration?: boolean;
  respect_location?: boolean;
}

export interface OptimizationProposedAllocation {
  id?: string;
  run_id?: string;
  batch_id: string;
  request_id: string;
  request_item_id: string;
  quantity: number;
  unit_of_measure: string;
  priority_weight: number;
  fill_rate: number;
  status?: string;
  notes?: string | null;
  explanation?: string | null;
  created_at?: string | null;
}

export interface OptimizationResultPayload {
  run_id: string;
  organization_id: string;
  proposed_allocations: OptimizationProposedAllocation[];
  total_requests_considered: number;
  total_batches_considered: number;
  requests_fully_fulfilled: number;
  requests_partially_fulfilled: number;
  requests_unfulfilled: number;
  total_quantity_allocated: number;
  solver_status: string;
  solver_time_seconds: number;
  objective_value: number | null;
  generated_at: string;
  context_hash: string | null;
}

export interface OptimizationRunResponse {
  run_id: string;
  organization_id: string;
  status: OptimizationRunStatus | string;
  result: OptimizationResultPayload | null;
  error: string | null;
  created_at: string;
}

export interface OptimizationRunSummary {
  id: string;
  organization_id: string;
  triggered_by: string | null;
  status: OptimizationRunStatus | string;
  solver_status: string | null;
  objective_value: number | null;
  created_at: string | null;
  completed_at: string | null;
}

export interface OptimizationRunDetail extends OptimizationRunSummary {
  objective_weights: Record<string, number> | null;
  policy_version: string | null;
  solver_config: Record<string, unknown> | null;
  snapshot_id: string | null;
  solver_time_seconds: number | null;
  total_time_seconds: number | null;
  input_summary: Record<string, unknown> | null;
  error_message: string | null;
  error_details: Record<string, unknown> | null;
  started_at: string | null;
}

export interface OptimizationRunResultResponse {
  run_id: string;
  organization_id: string;
  status: string;
  solver_status: string | null;
  objective_value: number | null;
  total_quantity_allocated: number;
  proposed_allocations: OptimizationProposedAllocation[];
  completed_at: string | null;
}

// ============================================
// Allocations (/allocations*)
// ============================================
export interface ProposalDetail {
  id: string;
  run_id: string;
  request_id: string;
  request_item_id: string;
  batch_id: string;
  quantity: number;
  unit_of_measure: string;
  fill_rate: number;
  priority_weight: number;
  notes: string | null;
  status: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface AllocationListItem {
  id: string;
  proposal_id: string;
  organization_id: string;
  batch_id: string;
  request_id: string;
  request_item_id: string;
  quantity: number;
  unit_of_measure: string;
  status: AllocationStatus;
  created_at: string;
  updated_at: string;
}

export interface StatusHistoryEntry {
  id: string;
  from_status: string | null;
  to_status: string;
  actor_id: string | null;
  reason: string | null;
  meta: Record<string, unknown>;
  created_at: string | null;
}

export interface AllocationDetail extends AllocationListItem {
  approved_by: string | null;
  approved_at: string | null;
  rejection_reason: string | null;
  reserved_at: string | null;
  reservation_failure_reason: string | null;
  quantity_fulfilled: number;
  fulfilled_at: string | null;
  cancelled_at: string | null;
  cancelled_by: string | null;
  cancellation_reason: string | null;
  expires_at: string | null;
  stale_at: string | null;
  meta: Record<string, unknown>;
  status_history: StatusHistoryEntry[];
}

// ============================================
// Deliveries (/deliveries*)
// ============================================
export interface DeliveryTaskListItem {
  id: string;
  organization_id: string;
  allocation_id: string;
  request_id: string;
  request_item_id: string;
  assigned_volunteer_id: string | null;
  quantity: number;
  unit_of_measure: string;
  status: DeliveryStatus;
  created_at: string | null;
  updated_at: string | null;
}

export interface DeliveryTaskDetail extends DeliveryTaskListItem {
  pickup_location: string | null;
  pickup_latitude: number | null;
  pickup_longitude: number | null;
  pickup_instructions: string | null;
  pickup_contact_name: string | null;
  pickup_contact_phone: string | null;
  delivery_address: string;
  delivery_latitude: number | null;
  delivery_longitude: number | null;
  delivery_instructions: string | null;
  delivery_contact_name: string | null;
  delivery_contact_phone: string | null;
  quantity_picked_up: number;
  quantity_delivered: number;
  quantity_returned: number;
  quantity_failed: number;
  assigned_at: string | null;
  accepted_at: string | null;
  pickup_ready_at: string | null;
  picked_up_at: string | null;
  in_transit_at: string | null;
  delivered_at: string | null;
  failed_at: string | null;
  cancelled_at: string | null;
  returned_at: string | null;
  failure_reason: string | null;
  discrepancy_reason: string | null;
  discrepancy_quantity: number | null;
  return_reason: string | null;
  return_confirmed_at: string | null;
  return_confirmed_by: string | null;
  created_by: string;
  assigned_by: string | null;
  last_updated_by: string | null;
  meta: Record<string, unknown>;
  status_history: StatusHistoryEntry[];
}

export interface CreateDeliveryTaskRequest {
  allocation_id: string;
  quantity: number;
  unit_of_measure: string;
  pickup_location?: string;
  pickup_latitude?: number;
  pickup_longitude?: number;
  pickup_instructions?: string;
  pickup_contact_name?: string;
  pickup_contact_phone?: string;
  delivery_address: string;
  delivery_latitude?: number;
  delivery_longitude?: number;
  delivery_instructions?: string;
  delivery_contact_name?: string;
  delivery_contact_phone?: string;
  meta?: Record<string, unknown>;
}

// ============================================
// Volunteers (/volunteers*)
// ============================================
export interface VolunteerListItem {
  id: string;
  user_id: string;
  organization_id: string;
  full_name: string;
  status: VolunteerStatus;
  is_available: boolean;
  service_area: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface VolunteerDetail extends VolunteerListItem {
  phone: string | null;
  email: string | null;
  availability_notes: string | null;
  latitude: number | null;
  longitude: number | null;
  max_distance_km: number | null;
  skills: string[];
  certifications: string[];
  languages: string[];
  availability_windows: Record<string, unknown>[];
  has_vehicle: boolean;
  vehicle_type: string | null;
  vehicle_capacity_kg: number | null;
  emergency_contact_name: string | null;
  emergency_contact_phone: string | null;
  activated_at: string | null;
  activated_by: string | null;
  deactivated_at: string | null;
  deactivated_by: string | null;
  deactivation_reason: string | null;
  meta: Record<string, unknown>;
  status_history: StatusHistoryEntry[];
}

export interface CreateVolunteerRequest {
  user_id: string;
  full_name: string;
  phone?: string;
  email?: string;
  service_area?: string;
  latitude?: number;
  longitude?: number;
  max_distance_km?: number;
  skills?: string[];
  certifications?: string[];
  languages?: string[];
  has_vehicle?: boolean;
  vehicle_type?: string;
  vehicle_capacity_kg?: number;
  emergency_contact_name?: string;
  emergency_contact_phone?: string;
}

export interface UpdateVolunteerRequest {
  full_name?: string;
  phone?: string;
  email?: string;
  is_available?: boolean;
  availability_notes?: string;
  service_area?: string;
  max_distance_km?: number;
  skills?: string[];
  certifications?: string[];
  languages?: string[];
  has_vehicle?: boolean;
  vehicle_type?: string;
  vehicle_capacity_kg?: number;
  emergency_contact_name?: string;
  emergency_contact_phone?: string;
}

// ============================================
// Storage (/storage*)
// ============================================
export interface StoredFileListItem {
  id: string;
  original_filename: string;
  content_type: string;
  file_size: number;
  file_type: FileType | string;
  status: StorageStatus | string;
  created_at: string | null;
  updated_at: string | null;
}

export interface StoredFileDetail extends StoredFileListItem {
  organization_id: string;
  storage_key: string;
  bucket_name: string;
  region: string;
  checksum: string | null;
  width: number | null;
  height: number | null;
  page_count: number | null;
  uploaded_by: string;
  completed_at: string | null;
  deleted_at: string | null;
}

export interface UploadUrlResponse {
  file_id: string;
  upload_url: string;
  storage_key: string;
  expires_in: number;
}

export interface DownloadUrlResponse {
  file_id: string;
  download_url: string;
  expires_in: number;
}
