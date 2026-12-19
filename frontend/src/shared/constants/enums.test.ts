// Enums and status color tests

import { describe, it, expect } from 'vitest';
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
  AuditAction,
  getStatusColor,
  STATUS_COLORS,
  ROLE_LABELS,
} from './enums';

describe('UserRole Enum', () => {
  it('has all expected roles', () => {
    expect(UserRole.DONOR).toBe('donor');
    expect(UserRole.COLLECTION_CENTRE_OPERATOR).toBe('collection_centre_operator');
    expect(UserRole.SHELTER_COORDINATOR).toBe('shelter_coordinator');
    expect(UserRole.VOLUNTEER).toBe('volunteer');
    expect(UserRole.ORG_ADMIN).toBe('org_admin');
    expect(UserRole.PLATFORM_ADMIN).toBe('platform_admin');
  });
});

describe('DonationStatus Enum', () => {
  it('has all expected statuses', () => {
    expect(DonationStatus.DRAFT).toBe('DRAFT');
    expect(DonationStatus.SUBMITTED).toBe('SUBMITTED');
    expect(DonationStatus.VERIFIED).toBe('VERIFIED');
    expect(DonationStatus.REJECTED).toBe('REJECTED');
    expect(DonationStatus.CANCELLED).toBe('CANCELLED');
  });
});

describe('getStatusColor Function', () => {
  it('returns success color for VERIFIED', () => {
    expect(getStatusColor('VERIFIED')).toBe('badge-success');
  });

  it('returns danger color for REJECTED', () => {
    expect(getStatusColor('REJECTED')).toBe('badge-danger');
  });

  it('returns warning color for IN_TRANSIT', () => {
    expect(getStatusColor('IN_TRANSIT')).toBe('badge-info');
  });

  it('returns neutral for unknown status', () => {
    expect(getStatusColor('NONEXISTENT_STATUS')).toBe('badge-neutral');
  });
});

describe('STATUS_COLORS Proxy', () => {
  it('returns color for VERIFIED status', () => {
    expect(STATUS_COLORS['VERIFIED']).toBe('badge-success');
  });

  it('returns color for DAMAGED inventory', () => {
    expect(STATUS_COLORS['DAMAGED']).toBe('badge-danger');
  });
});

describe('ROLE_LABELS', () => {
  it('maps roles to labels', () => {
    expect(ROLE_LABELS[UserRole.DONOR]).toBe('Donor');
    expect(ROLE_LABELS[UserRole.ORG_ADMIN]).toBe('Organization Admin');
    expect(ROLE_LABELS[UserRole.PLATFORM_ADMIN]).toBe('Platform Admin');
  });
});
