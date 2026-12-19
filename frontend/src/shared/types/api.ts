// Shared API types matching backend schemas

import {
  UserRole,
  DonationStatus,
  InventoryStatus,
  RequestStatus,
  AllocationStatus,
  DeliveryStatus,
  OptimizationStatus,
  RequestUrgency,
  ItemCondition,
  VerificationAction,
  DeliveryEventType,
} from '@/shared/constants/enums';

// Re-export enums for consumers
export {
  UserRole,
  DonationStatus,
  InventoryStatus,
  RequestStatus,
  AllocationStatus,
  DeliveryStatus,
  OptimizationStatus,
  RequestUrgency,
  ItemCondition,
  VerificationAction,
  DeliveryEventType,
};

// Base types
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ApiError {
  detail: string;
  code: string;
  field_errors?: Record<string, string[]>;
}

export interface IdempotencyKey {
  key: string;
  created_at: string;
}

// Auth types
export interface UserProfile {
  id: string;
  cognito_sub: string;
  email: string;
  full_name: string;
  phone?: string;
  avatar_url?: string;
  created_at: string;
  updated_at: string;
  memberships: Membership[];
}

export interface Membership {
  id: string;
  user_id: string;
  organization_id: string;
  organization_name: string;
  organization_type: OrganizationType;
  role: UserRole;
  is_active: boolean;
  joined_at: string;
}

export enum OrganizationType {
  COLLECTION_CENTRE = 'collection_centre',
  NGO = 'ngo',
  SHELTER = 'shelter',
  PLATFORM = 'platform',
}

export interface AuthMeResponse {
  user: UserProfile;
  active_membership: Membership | null;
  permissions: string[];
}

// Organization types
export interface Organization {
  id: string;
  name: string;
  type: OrganizationType;
  description?: string;
  address?: string;
  city?: string;
  state?: string;
  country?: string;
  postal_code?: string;
  latitude?: number;
  longitude?: number;
  phone?: string;
  email?: string;
  website?: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  member_count?: number;
}

export interface OrganizationMember {
  id: string;
  user_id: string;
  organization_id: string;
  role: UserRole;
  is_active: boolean;
  joined_at: string;
  user: Pick<UserProfile, 'id' | 'email' | 'full_name' | 'avatar_url'>;
}

export interface CreateOrganizationRequest {
  name: string;
  type: OrganizationType;
  description?: string;
  address?: string;
  city?: string;
  state?: string;
  country?: string;
  postal_code?: string;
  latitude?: number;
  longitude?: number;
  phone?: string;
  email?: string;
  website?: string;
}

export interface UpdateOrganizationRequest extends Partial<CreateOrganizationRequest> {}

export interface AddMemberRequest {
  user_id: string;
  role: UserRole;
}

export interface UpdateMemberRequest {
  role?: UserRole;
  is_active?: boolean;
}

// Location types
export interface Location {
  id: string;
  organization_id: string;
  name: string;
  address: string;
  city: string;
  state: string;
  country: string;
  postal_code?: string;
  latitude?: number;
  longitude?: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

// Item types
export interface ItemCategory {
  id: string;
  name: string;
  description?: string;
  parent_id?: string;
  is_active: boolean;
  created_at: string;
}

export interface Item {
  id: string;
  category_id: string;
  category_name: string;
  name: string;
  description?: string;
  unit: string;
  conversion_rules?: ConversionRule[];
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ConversionRule {
  from_unit: string;
  to_unit: string;
  factor: number;
}

// Donation types
export interface Donation {
  id: string;
  donor_id: string;
  donor_name: string;
  receiving_organization_id: string;
  receiving_organization_name: string;
  status: DonationStatus;
  handover_location_id?: string;
  handover_location_name?: string;
  handover_date?: string;
  handover_notes?: string;
  declared_total_quantity: number;
  received_total_quantity: number;
  accepted_total_quantity: number;
  rejected_total_quantity: number;
  created_at: string;
  updated_at: string;
  submitted_at?: string;
  received_at?: string;
  verified_at?: string;
  items: DonationItem[];
}

export interface DonationItem {
  id: string;
  donation_id: string;
  item_id: string;
  item_name: string;
  item_unit: string;
  declared_quantity: number;
  received_quantity: number;
  accepted_quantity: number;
  rejected_quantity: number;
  condition?: ItemCondition;
  expiry_date?: string;
  notes?: string;
  photos: StoredFile[];
  created_at: string;
  updated_at: string;
}

export interface CreateDonationRequest {
  receiving_organization_id: string;
  handover_location_id?: string;
  handover_date?: string;
  handover_notes?: string;
  items: CreateDonationItemRequest[];
}

export interface CreateDonationItemRequest {
  item_id: string;
  declared_quantity: number;
  condition?: ItemCondition;
  expiry_date?: string;
  notes?: string;
}

export interface SubmitDonationRequest {
  handover_location_id: string;
  handover_date: string;
  handover_notes?: string;
}

export interface ReceiveDonationRequest {
  received_items: ReceiveDonationItemRequest[];
}

export interface ReceiveDonationItemRequest {
  donation_item_id: string;
  received_quantity: number;
}

export interface VerifyDonationRequest {
  verified_items: VerifyDonationItemRequest[];
}

export interface VerifyDonationItemRequest {
  donation_item_id: string;
  action: VerificationAction;
  accepted_quantity?: number;
  rejected_quantity?: number;
  condition?: ItemCondition;
  expiry_date?: string;
  notes?: string;
}

export interface DonationVerificationHistory {
  id: string;
  donation_id: string;
  verified_by: string;
  verifier_name: string;
  action: VerificationAction;
  item_id: string;
  item_name: string;
  accepted_quantity: number;
  rejected_quantity: number;
  condition?: ItemCondition;
  expiry_date?: string;
  notes?: string;
  created_at: string;
}

// Inventory types
export interface InventoryBatch {
  id: string;
  organization_id: string;
  organization_name: string;
  location_id: string;
  location_name: string;
  item_id: string;
  item_name: string;
  item_unit: string;
  item_category: string;
  condition: ItemCondition;
  expiry_date?: string;
  quantity_on_hand: number;
  quantity_reserved: number;
  quantity_in_transit: number;
  status: InventoryStatus;
  provenance_donation_id?: string;
  provenance_donation_item_id?: string;
  batch_number: string;
  received_at: string;
  created_at: string;
  updated_at: string;
}

export interface InventoryMovement {
  id: string;
  batch_id: string;
  movement_type: InventoryMovementType;
  quantity: number;
  reference_type?: string;
  reference_id?: string;
  from_location_id?: string;
  from_location_name?: string;
  to_location_id?: string;
  to_location_name?: string;
  performed_by: string;
  performer_name: string;
  notes?: string;
  created_at: string;
}

export enum InventoryMovementType {
  RECEIPT = 'RECEIPT',
  ADJUSTMENT_IN = 'ADJUSTMENT_IN',
  ADJUSTMENT_OUT = 'ADJUSTMENT_OUT',
  RESERVATION = 'RESERVATION',
  RESERVATION_RELEASE = 'RESERVATION_RELEASE',
  PICKUP = 'PICKUP',
  DELIVERY = 'DELIVERY',
  RETURN = 'RETURN',
  DAMAGE = 'DAMAGE',
  EXPIRY = 'EXPIRY',
  TRANSFER_IN = 'TRANSFER_IN',
  TRANSFER_OUT = 'TRANSFER_OUT',
}

export interface InventorySummary {
  total_batches: number;
  total_quantity_on_hand: number;
  total_quantity_reserved: number;
  total_quantity_in_transit: number;
  by_category: Record<string, CategorySummary>;
  by_condition: Record<ItemCondition, number>;
  by_status: Record<InventoryStatus, number>;
  expiring_soon: number;
  expired: number;
}

export interface CategorySummary {
  quantity_on_hand: number;
  quantity_reserved: number;
  quantity_in_transit: number;
  batch_count: number;
}

export interface InventoryFilters {
  item_id?: string;
  category_id?: string;
  location_id?: string;
  condition?: ItemCondition;
  status?: InventoryStatus;
  expiry_before?: string;
  expiry_after?: string;
  search?: string;
  page?: number;
  page_size?: number;
  sort_by?: string;
  sort_order?: 'asc' | 'desc';
}

// Request types
export interface ShelterRequest {
  id: string;
  organization_id: string;
  organization_name: string;
  delivery_location_id: string;
  delivery_location_name: string;
  status: RequestStatus;
  urgency: RequestUrgency;
  required_by_date: string;
  notes?: string;
  created_by: string;
  creator_name: string;
  submitted_at?: string;
  approved_at?: string;
  fulfilled_at?: string;
  created_at: string;
  updated_at: string;
  items: ShelterRequestItem[];
  allocations: AllocationSummary[];
}

export interface ShelterRequestItem {
  id: string;
  request_id: string;
  item_id: string;
  item_name: string;
  item_unit: string;
  item_category: string;
  requested_quantity: number;
  allocated_quantity: number;
  fulfilled_quantity: number;
  urgency: RequestUrgency;
  notes?: string;
  created_at: string;
  updated_at: string;
}

export interface CreateRequestRequest {
  delivery_location_id: string;
  urgency: RequestUrgency;
  required_by_date: string;
  notes?: string;
  items: CreateRequestItemRequest[];
}

export interface CreateRequestItemRequest {
  item_id: string;
  requested_quantity: number;
  urgency: RequestUrgency;
  notes?: string;
}

export interface AllocationSummary {
  id: string;
  allocation_plan_id: string;
  batch_id: string;
  batch_number: string;
  item_name: string;
  allocated_quantity: number;
  status: AllocationStatus;
  created_at: string;
}

// Optimization types
export interface OptimizationRun {
  id: string;
  organization_id: string;
  status: OptimizationStatus;
  solver_status: string;
  objective_score?: number;
  input_snapshot: OptimizationInputSnapshot;
  constraints_result: ConstraintResult[];
  explanation: string;
  error_message?: string;
  started_at: string;
  completed_at?: string;
  created_by: string;
  creator_name: string;
}

export interface OptimizationInputSnapshot {
  inventory_batches: InventoryBatchSnapshot[];
  shelter_requests: ShelterRequestSnapshot[];
  generated_at: string;
  version: string;
}

export interface InventoryBatchSnapshot {
  id: string;
  batch_id: string;
  item_id: string;
  item_name: string;
  item_unit: string;
  location_id: string;
  location_name: string;
  quantity_available: number;
  condition: ItemCondition;
  expiry_date?: string;
}

export interface ShelterRequestSnapshot {
  id: string;
  request_id: string;
  request_item_id: string;
  organization_id: string;
  organization_name: string;
  item_id: string;
  item_name: string;
  item_unit: string;
  requested_quantity: number;
  outstanding_quantity: number;
  urgency: RequestUrgency;
  required_by_date: string;
  delivery_location_id: string;
  delivery_location_name: string;
}

export interface ConstraintResult {
  constraint_name: string;
  satisfied: boolean;
  details?: string;
}

export interface OptimizationProposal {
  id: string;
  run_id: string;
  matches: ProposedMatch[];
  total_allocated: number;
  total_requests_fulfilled: number;
  objective_score: number;
  created_at: string;
}

export interface ProposedMatch {
  batch_id: string;
  batch_number: string;
  batch_item_name: string;
  batch_location_name: string;
  request_id: string;
  request_item_id: string;
  request_organization_name: string;
  request_delivery_location_name: string;
  allocated_quantity: number;
  reason: string;
  constraints_satisfied: string[];
}

// Allocation types
export interface AllocationPlan {
  id: string;
  optimization_run_id: string;
  status: AllocationStatus;
  approved_by?: string;
  approver_name?: string;
  approved_at?: string;
  rejected_at?: string;
  rejection_reason?: string;
  proposal: OptimizationProposal;
  allocations: Allocation[];
  created_at: string;
  updated_at: string;
}

export interface Allocation {
  id: string;
  allocation_plan_id: string;
  batch_id: string;
  batch_number: string;
  request_id: string;
  request_item_id: string;
  allocated_quantity: number;
  reserved_quantity: number;
  picked_up_quantity: number;
  delivered_quantity: number;
  status: AllocationStatus;
  idempotency_key: string;
  created_at: string;
  updated_at: string;
}

export interface ApproveAllocationRequest {
  idempotency_key: string;
}

export interface RejectAllocationRequest {
  reason: string;
}

// Delivery types
export interface DeliveryTask {
  id: string;
  allocation_id: string;
  allocation_batch_number: string;
  allocation_item_name: string;
  allocated_quantity: number;
  volunteer_id?: string;
  volunteer_name?: string;
  status: DeliveryStatus;
  pickup_location_id: string;
  pickup_location_name: string;
  pickup_address: string;
  delivery_location_id: string;
  delivery_location_name: string;
  delivery_address: string;
  pickup_contact_name?: string;
  pickup_contact_phone?: string;
  delivery_contact_name?: string;
  delivery_contact_phone?: string;
  assigned_at?: string;
  accepted_at?: string;
  picked_up_at?: string;
  delivered_at?: string;
  failed_at?: string;
  failure_reason?: string;
  notes?: string;
  created_at: string;
  updated_at: string;
  events: DeliveryEvent[];
}

export interface DeliveryEvent {
  id: string;
  task_id: string;
  event_type: DeliveryEventType;
  performed_by: string;
  performer_name: string;
  location_id?: string;
  location_name?: string;
  quantity?: number;
  notes?: string;
  metadata?: Record<string, unknown>;
  created_at: string;
}

export interface AcceptTaskRequest {
  idempotency_key: string;
}

export interface PickupTaskRequest {
  idempotency_key: string;
  picked_up_quantity: number;
  notes?: string;
  photos?: string[]; // Stored file IDs
}

export interface CompleteTaskRequest {
  idempotency_key: string;
  delivered_quantity: number;
  notes?: string;
  photos?: string[];
  recipient_name?: string;
  recipient_signature?: string;
}

export interface FailTaskRequest {
  idempotency_key: string;
  reason: string;
  notes?: string;
  discrepancy_quantity?: number;
  discrepancy_details?: string;
}

// File types
export interface StoredFile {
  id: string;
  object_key: string;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  uploaded_by: string;
  uploader_name: string;
  organization_id?: string;
  reference_type?: string;
  reference_id?: string;
  created_at: string;
}

export interface UploadIntentRequest {
  filename: string;
  content_type: string;
  size_bytes: number;
  reference_type?: string;
  reference_id?: string;
}

export interface UploadIntentResponse {
  upload_id: string;
  presigned_url: string;
  object_key: string;
  expires_at: string;
}

export interface ConfirmUploadRequest {
  upload_id: string;
}

export interface DownloadUrlResponse {
  presigned_url: string;
  expires_at: string;
}

// Analytics types
export interface AnalyticsOverview {
  total_donations: number;
  total_verified_quantity: number;
  total_inventory_batches: number;
  total_requests: number;
  total_allocated_quantity: number;
  total_delivered_quantity: number;
  active_volunteers: number;
  pending_verifications: number;
  pending_allocations: number;
  in_transit_deliveries: number;
}

export interface InventoryAnalytics {
  total_batches: number;
  total_quantity: number;
  by_category: CategorySummary[];
  by_condition: ConditionSummary[];
  by_status: StatusSummary[];
  movement_trends: MovementTrend[];
  expiring_soon: ExpiringBatch[];
}

export interface ConditionSummary {
  condition: ItemCondition;
  quantity: number;
  batch_count: number;
}

export interface StatusSummary {
  status: InventoryStatus;
  quantity: number;
  batch_count: number;
}

export interface MovementTrend {
  date: string;
  receipts: number;
  dispatches: number;
  adjustments: number;
}

export interface ExpiringBatch {
  batch_id: string;
  batch_number: string;
  item_name: string;
  location_name: string;
  quantity: number;
  expiry_date: string;
  days_until_expiry: number;
}

export interface RequestAnalytics {
  total_requests: number;
  by_status: Record<RequestStatus, number>;
  by_urgency: Record<RequestUrgency, number>;
  fulfillment_rate: number;
  average_fulfillment_time_days: number;
  top_requested_items: TopItem[];
}

export interface TopItem {
  item_id: string;
  item_name: string;
  total_requested: number;
  total_fulfilled: number;
}

export interface AllocationAnalytics {
  total_runs: number;
  by_status: Record<OptimizationStatus, number>;
  approval_rate: number;
  average_solver_time_ms: number;
  total_allocated_quantity: number;
  top_allocated_items: TopItem[];
}

export interface DeliveryAnalytics {
  total_tasks: number;
  by_status: Record<DeliveryStatus, number>;
  completion_rate: number;
  average_delivery_time_hours: number;
  volunteer_performance: VolunteerPerformance[];
  failure_reasons: FailureReason[];
}

export interface VolunteerPerformance {
  volunteer_id: string;
  volunteer_name: string;
  tasks_completed: number;
  tasks_failed: number;
  on_time_rate: number;
}

export interface FailureReason {
  reason: string;
  count: number;
}

export interface AuditLog {
  id: string;
  actor_id: string;
  actor_name: string;
  actor_email: string;
  action: string;
  resource_type: string;
  resource_id: string;
  organization_id?: string;
  organization_name?: string;
  before_state?: Record<string, unknown>;
  after_state?: Record<string, unknown>;
  metadata?: Record<string, unknown>;
  ip_address?: string;
  user_agent?: string;
  created_at: string;
}

export interface AuditFilters {
  actor_id?: string;
  action?: string;
  resource_type?: string;
  resource_id?: string;
  organization_id?: string;
  date_from?: string;
  date_to?: string;
  page?: number;
  page_size?: number;
}
