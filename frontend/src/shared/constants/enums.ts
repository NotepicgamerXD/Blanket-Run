// Enums matching backend API specifications

export enum UserRole {
  DONOR = 'donor',
  COLLECTION_CENTRE_OPERATOR = 'collection_centre_operator',
  SHELTER_COORDINATOR = 'shelter_coordinator',
  VOLUNTEER = 'volunteer',
  ORG_ADMIN = 'org_admin',
  PLATFORM_ADMIN = 'platform_admin',
}

export enum DonationStatus {
  DRAFT = 'DRAFT',
  SUBMITTED = 'SUBMITTED',
  COLLECTION_PENDING = 'COLLECTION_PENDING',
  RECEIVED = 'RECEIVED',
  PARTIALLY_VERIFIED = 'PARTIALLY_VERIFIED',
  VERIFIED = 'VERIFIED',
  REJECTED = 'REJECTED',
  CANCELLED = 'CANCELLED',
}

export enum InventoryStatus {
  AVAILABLE = 'AVAILABLE',
  PARTIALLY_RESERVED = 'PARTIALLY_RESERVED',
  RESERVED = 'RESERVED',
  IN_TRANSIT = 'IN_TRANSIT',
  DAMAGED = 'DAMAGED',
  QUARANTINED = 'QUARANTINED',
  EXPIRED = 'EXPIRED',
  DEPLETED = 'DEPLETED',
}

export enum RequestStatus {
  DRAFT = 'DRAFT',
  SUBMITTED = 'SUBMITTED',
  UNDER_REVIEW = 'UNDER_REVIEW',
  APPROVED = 'APPROVED',
  PARTIALLY_ALLOCATED = 'PARTIALLY_ALLOCATED',
  FULLY_ALLOCATED = 'FULLY_ALLOCATED',
  PARTIALLY_FULFILLED = 'PARTIALLY_FULFILLED',
  FULFILLED = 'FULFILLED',
  REJECTED = 'REJECTED',
  CANCELLED = 'CANCELLED',
}

export enum AllocationStatus {
  PROPOSED = 'PROPOSED',
  APPROVED = 'APPROVED',
  RESERVED = 'RESERVED',
  PARTIALLY_PICKED_UP = 'PARTIALLY_PICKED_UP',
  IN_TRANSIT = 'IN_TRANSIT',
  PARTIALLY_DELIVERED = 'PARTIALLY_DELIVERED',
  DELIVERED = 'DELIVERED',
  CANCELLED = 'CANCELLED',
  FAILED = 'FAILED',
}

export enum DeliveryStatus {
  AVAILABLE = 'AVAILABLE',
  ASSIGNED = 'ASSIGNED',
  ACCEPTED = 'ACCEPTED',
  PICKUP_PENDING = 'PICKUP_PENDING',
  PICKED_UP = 'PICKED_UP',
  IN_TRANSIT = 'IN_TRANSIT',
  DELIVERED = 'DELIVERED',
  FAILED = 'FAILED',
  CANCELLED = 'CANCELLED',
}

export enum OptimizationStatus {
  OPTIMAL = 'OPTIMAL',
  FEASIBLE = 'FEASIBLE',
  INFEASIBLE = 'INFEASIBLE',
  UNKNOWN = 'UNKNOWN',
  INVALID = 'INVALID',
}

export enum RequestUrgency {
  LOW = 'LOW',
  MEDIUM = 'MEDIUM',
  HIGH = 'HIGH',
  CRITICAL = 'CRITICAL',
}

export enum ItemCondition {
  NEW = 'NEW',
  LIKE_NEW = 'LIKE_NEW',
  GOOD = 'GOOD',
  FAIR = 'FAIR',
  POOR = 'POOR',
  DAMAGED = 'DAMAGED',
  EXPIRED = 'EXPIRED',
}

export enum VerificationAction {
  ACCEPT = 'ACCEPT',
  REJECT = 'REJECT',
  QUARANTINE = 'QUARANTINE',
}

export enum DeliveryEventType {
  ASSIGNED = 'ASSIGNED',
  ACCEPTED = 'ACCEPTED',
  PICKUP_STARTED = 'PICKUP_STARTED',
  PICKED_UP = 'PICKED_UP',
  IN_TRANSIT = 'IN_TRANSIT',
  DELIVERED = 'DELIVERED',
  FAILED = 'FAILED',
  CANCELLED = 'CANCELLED',
  PARTIAL_DELIVERY = 'PARTIAL_DELIVERY',
  DISCREPANCY_REPORTED = 'DISCREPANCY_REPORTED',
}

export enum AuditAction {
  CREATE = 'CREATE',
  UPDATE = 'UPDATE',
  DELETE = 'DELETE',
  APPROVE = 'APPROVE',
  REJECT = 'REJECT',
  VERIFY = 'VERIFY',
  ALLOCATE = 'ALLOCATE',
  RESERVE = 'RESERVE',
  PICKUP = 'PICKUP',
  DELIVER = 'DELIVER',
  FAIL = 'FAIL',
  ASSIGN_ROLE = 'ASSIGN_ROLE',
  REMOVE_ROLE = 'REMOVE_ROLE',
  ADD_MEMBER = 'ADD_MEMBER',
  REMOVE_MEMBER = 'REMOVE_MEMBER',
}

// Status color mapping for UI - using a function to avoid duplicate keys
// Since multiple enums share the same string values (e.g., 'IN_TRANSIT', 'DELIVERED', 'CANCELLED'),
// we use a Map with explicit entries to handle duplicates correctly.
const statusColorEntries: [string, string][] = [
  // Donation
  [DonationStatus.DRAFT, 'badge-neutral'],
  [DonationStatus.SUBMITTED, 'badge-info'],
  [DonationStatus.COLLECTION_PENDING, 'badge-warning'],
  [DonationStatus.RECEIVED, 'badge-info'],
  [DonationStatus.PARTIALLY_VERIFIED, 'badge-warning'],
  [DonationStatus.VERIFIED, 'badge-success'],
  [DonationStatus.REJECTED, 'badge-danger'],
  [DonationStatus.CANCELLED, 'badge-neutral'],

  // Inventory
  [InventoryStatus.AVAILABLE, 'badge-success'],
  [InventoryStatus.PARTIALLY_RESERVED, 'badge-warning'],
  [InventoryStatus.RESERVED, 'badge-info'],
  [InventoryStatus.IN_TRANSIT, 'badge-info'],
  [InventoryStatus.DAMAGED, 'badge-danger'],
  [InventoryStatus.QUARANTINED, 'badge-warning'],
  [InventoryStatus.EXPIRED, 'badge-danger'],
  [InventoryStatus.DEPLETED, 'badge-neutral'],

  // Request
  [RequestStatus.DRAFT, 'badge-neutral'],
  [RequestStatus.SUBMITTED, 'badge-info'],
  [RequestStatus.UNDER_REVIEW, 'badge-warning'],
  [RequestStatus.APPROVED, 'badge-success'],
  [RequestStatus.PARTIALLY_ALLOCATED, 'badge-warning'],
  [RequestStatus.FULLY_ALLOCATED, 'badge-success'],
  [RequestStatus.PARTIALLY_FULFILLED, 'badge-warning'],
  [RequestStatus.FULFILLED, 'badge-success'],
  [RequestStatus.REJECTED, 'badge-danger'],
  [RequestStatus.CANCELLED, 'badge-neutral'],

  // Allocation
  [AllocationStatus.PROPOSED, 'badge-info'],
  [AllocationStatus.APPROVED, 'badge-success'],
  [AllocationStatus.RESERVED, 'badge-primary'],
  [AllocationStatus.PARTIALLY_PICKED_UP, 'badge-warning'],
  [AllocationStatus.IN_TRANSIT, 'badge-info'],
  [AllocationStatus.PARTIALLY_DELIVERED, 'badge-warning'],
  [AllocationStatus.DELIVERED, 'badge-success'],
  [AllocationStatus.CANCELLED, 'badge-neutral'],
  [AllocationStatus.FAILED, 'badge-danger'],

  // Delivery
  [DeliveryStatus.AVAILABLE, 'badge-neutral'],
  [DeliveryStatus.ASSIGNED, 'badge-info'],
  [DeliveryStatus.ACCEPTED, 'badge-primary'],
  [DeliveryStatus.PICKUP_PENDING, 'badge-warning'],
  [DeliveryStatus.PICKED_UP, 'badge-info'],
  [DeliveryStatus.IN_TRANSIT, 'badge-info'],
  [DeliveryStatus.DELIVERED, 'badge-success'],
  [DeliveryStatus.FAILED, 'badge-danger'],
  [DeliveryStatus.CANCELLED, 'badge-neutral'],

  // Optimization
  [OptimizationStatus.OPTIMAL, 'badge-success'],
  [OptimizationStatus.FEASIBLE, 'badge-primary'],
  [OptimizationStatus.INFEASIBLE, 'badge-danger'],
  [OptimizationStatus.UNKNOWN, 'badge-warning'],
  [OptimizationStatus.INVALID, 'badge-danger'],

  // Urgency
  [RequestUrgency.LOW, 'badge-neutral'],
  [RequestUrgency.MEDIUM, 'badge-info'],
  [RequestUrgency.HIGH, 'badge-warning'],
  [RequestUrgency.CRITICAL, 'badge-danger'],
];

const statusColorMap = new Map(statusColorEntries);

export function getStatusColor(status: string): string {
  return statusColorMap.get(status) || 'badge-neutral';
}

// For backward compatibility, export a proxy object
export const STATUS_COLORS = new Proxy({} as Record<string, string>, {
  get(_, prop: string) {
    return getStatusColor(prop);
  },
});

export const ROLE_LABELS: Record<UserRole, string> = {
  [UserRole.DONOR]: 'Donor',
  [UserRole.COLLECTION_CENTRE_OPERATOR]: 'Collection Centre Operator',
  [UserRole.SHELTER_COORDINATOR]: 'Shelter Coordinator',
  [UserRole.VOLUNTEER]: 'Volunteer',
  [UserRole.ORG_ADMIN]: 'Organization Admin',
  [UserRole.PLATFORM_ADMIN]: 'Platform Admin',
};

export const ROLE_ROUTES: Record<UserRole, string> = {
  [UserRole.DONOR]: '/donor',
  [UserRole.COLLECTION_CENTRE_OPERATOR]: '/collection-centre',
  [UserRole.SHELTER_COORDINATOR]: '/shelter',
  [UserRole.VOLUNTEER]: '/volunteer',
  [UserRole.ORG_ADMIN]: '/admin',
  [UserRole.PLATFORM_ADMIN]: '/admin',
};
