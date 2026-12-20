// Canonical enums matching backend/app models exactly

export const MembershipRole = {
  OWNER: 'owner',
  ADMIN: 'admin',
  MANAGER: 'manager',
  VOLUNTEER: 'volunteer',
  VIEWER: 'viewer',
} as const;
export type MembershipRole = (typeof MembershipRole)[keyof typeof MembershipRole];

export const OrganizationStatus = {
  ACTIVE: 'active',
  INACTIVE: 'inactive',
  SUSPENDED: 'suspended',
  ARCHIVED: 'archived',
} as const;
export type OrganizationStatus = (typeof OrganizationStatus)[keyof typeof OrganizationStatus];

export const ItemCategory = {
  BLANKETS: 'blankets',
  FOOD: 'food',
  WATER: 'water',
  MEDICAL: 'medical',
  CLOTHING: 'clothing',
  HYGIENE: 'hygiene',
  SHELTER: 'shelter',
  TOOLS: 'tools',
  OTHER: 'other',
} as const;
export type ItemCategory = (typeof ItemCategory)[keyof typeof ItemCategory];

export const UnitOfMeasure = {
  EACH: 'each',
  CASE: 'case',
  PALLET: 'pallet',
  KILOGRAM: 'kg',
  GRAM: 'g',
  LITER: 'l',
  MILLILITER: 'ml',
  METER: 'm',
  SQUARE_METER: 'm2',
} as const;
export type UnitOfMeasure = (typeof UnitOfMeasure)[keyof typeof UnitOfMeasure];

export const DonationStatus = {
  PENDING: 'pending',
  SCHEDULED: 'scheduled',
  IN_TRANSIT: 'in_transit',
  RECEIVED: 'received',
  VERIFIED: 'verified',
  CANCELLED: 'cancelled',
  REJECTED: 'rejected',
} as const;
export type DonationStatus = (typeof DonationStatus)[keyof typeof DonationStatus];

export const DonationPriority = {
  LOW: 'low',
  NORMAL: 'normal',
  HIGH: 'high',
  URGENT: 'urgent',
} as const;
export type DonationPriority = (typeof DonationPriority)[keyof typeof DonationPriority];

export const InventoryBatchStatus = {
  AVAILABLE: 'available',
  RESERVED: 'reserved',
  IN_TRANSIT: 'in_transit',
  DELIVERED: 'delivered',
  EXPIRED: 'expired',
  DAMAGED: 'damaged',
  QUARANTINED: 'quarantined',
  RECALLED: 'recalled',
} as const;
export type InventoryBatchStatus = (typeof InventoryBatchStatus)[keyof typeof InventoryBatchStatus];

export const MovementType = {
  RECEIVED: 'received',
  RESERVED: 'reserved',
  RESERVATION_RELEASED: 'reservation_released',
  PICKUP: 'pickup',
  DELIVERY: 'delivery',
  PARTIAL_DELIVERY: 'partial_delivery',
  RETURN: 'return',
  ADJUSTMENT: 'adjustment',
  EXPIRED: 'expired',
  DAMAGED: 'damaged',
  RECALLED: 'recalled',
} as const;
export type MovementType = (typeof MovementType)[keyof typeof MovementType];

export const RequestStatus = {
  DRAFT: 'draft',
  SUBMITTED: 'submitted',
  MATCHING: 'matching',
  PROPOSAL_READY: 'proposal_ready',
  APPROVED: 'approved',
  PARTIALLY_FULFILLED: 'partially_fulfilled',
  FULFILLED: 'fulfilled',
  CANCELLED: 'cancelled',
  EXPIRED: 'expired',
} as const;
export type RequestStatus = (typeof RequestStatus)[keyof typeof RequestStatus];

export const RequestPriority = {
  LOW: 'low',
  NORMAL: 'normal',
  HIGH: 'high',
  URGENT: 'urgent',
  EMERGENCY: 'emergency',
} as const;
export type RequestPriority = (typeof RequestPriority)[keyof typeof RequestPriority];

export const OptimizationRunStatus = {
  PENDING: 'pending',
  RUNNING: 'running',
  COMPLETED: 'completed',
  INFEASIBLE: 'infeasible',
  TIMEOUT: 'timeout',
  MODEL_INVALID: 'model_invalid',
  FAILED: 'failed',
} as const;
export type OptimizationRunStatus = (typeof OptimizationRunStatus)[keyof typeof OptimizationRunStatus];

export const AllocationStatus = {
  PROPOSED: 'proposed',
  APPROVED: 'approved',
  RESERVED: 'reserved',
  REJECTED: 'rejected',
  CANCELLED: 'cancelled',
  STALE: 'stale',
  EXPIRED: 'expired',
  RESERVATION_FAILED: 'reservation_failed',
  PARTIALLY_FULFILLED: 'partially_fulfilled',
  FULFILLED: 'fulfilled',
} as const;
export type AllocationStatus = (typeof AllocationStatus)[keyof typeof AllocationStatus];

export const DeliveryStatus = {
  CREATED: 'created',
  ASSIGNED: 'assigned',
  ACCEPTED: 'accepted',
  PICKUP_READY: 'pickup_ready',
  PICKED_UP: 'picked_up',
  IN_TRANSIT: 'in_transit',
  PARTIALLY_DELIVERED: 'partially_delivered',
  DELIVERED: 'delivered',
  ASSIGNMENT_REJECTED: 'assignment_rejected',
  REASSIGNMENT_REQUIRED: 'reassignment_required',
  FAILED: 'failed',
  CANCELLED: 'cancelled',
  DISCREPANCY_REPORTED: 'discrepancy_reported',
  RETURN_INITIATED: 'return_initiated',
  RETURNED: 'returned',
} as const;
export type DeliveryStatus = (typeof DeliveryStatus)[keyof typeof DeliveryStatus];

export const VolunteerStatus = {
  PENDING: 'pending',
  ACTIVE: 'active',
  INACTIVE: 'inactive',
  SUSPENDED: 'suspended',
  DEACTIVATED: 'deactivated',
  REJECTED: 'rejected',
} as const;
export type VolunteerStatus = (typeof VolunteerStatus)[keyof typeof VolunteerStatus];

export const FileType = {
  IMAGE: 'image',
  DOCUMENT: 'document',
  SPREADSHEET: 'spreadsheet',
  OTHER: 'other',
} as const;
export type FileType = (typeof FileType)[keyof typeof FileType];

export const StorageStatus = {
  UPLOADING: 'uploading',
  PROCESSING: 'processing',
  READY: 'ready',
  FAILED: 'failed',
  DELETED: 'deleted',
} as const;
export type StorageStatus = (typeof StorageStatus)[keyof typeof StorageStatus];

export const PortalMode = {
  OPERATIONS: 'operations',
  DONATIONS: 'donations',
  WAREHOUSE: 'warehouse',
  SHELTER: 'shelter',
  COORDINATOR: 'coordinator',
  VOLUNTEER: 'volunteer',
  STORAGE: 'storage',
  ANALYTICS: 'analytics',
} as const;
export type PortalMode = (typeof PortalMode)[keyof typeof PortalMode];
