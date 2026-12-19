// Form validation tests using Zod schemas

import { describe, it, expect } from 'vitest';
import {
  createDonationSchema,
  createDonationItemSchema,
  createRequestSchema,
  createRequestItemSchema,
  verifyDonationSchema,
  verifyDonationItemSchema,
  approveAllocationSchema,
  rejectAllocationSchema,
  acceptTaskSchema,
  pickupTaskSchema,
  completeTaskSchema,
  failTaskSchema,
  createOrganizationSchema,
  type CreateDonationInput,
  type CreateRequestInput,
} from './validation';

const TEST_UUID = '550e8400-e29b-41d4-a716-446655440000';

describe('Donation Validation', () => {
  it('validates a valid donation', () => {
    const validInput: CreateDonationInput = {
      receiving_organization_id: TEST_UUID,
      items: [
        {
          item_id: TEST_UUID,
          declared_quantity: 10,
          condition: 'GOOD',
          notes: 'Test donation',
        },
      ],
    };
    const result = createDonationSchema.safeParse(validInput);
    expect(result.success).toBe(true);
  });

  it('rejects donation with no items', () => {
    const result = createDonationSchema.safeParse({
      receiving_organization_id: TEST_UUID,
      items: [],
    });
    expect(result.success).toBe(false);
    if (!result.success) {
      expect(result.error.issues[0].path).toContain('items');
    }
  });

  it('rejects donation with invalid organization UUID', () => {
    const result = createDonationSchema.safeParse({
      receiving_organization_id: 'not-a-uuid',
      items: [{ item_id: TEST_UUID, declared_quantity: 10 }],
    });
    expect(result.success).toBe(false);
  });

  it('validates donation item', () => {
    const validItem = {
      item_id: TEST_UUID,
      declared_quantity: 10,
      condition: 'GOOD',
    };
    const result = createDonationItemSchema.safeParse(validItem);
    expect(result.success).toBe(true);
  });

  it('rejects donation item with zero quantity', () => {
    const result = createDonationItemSchema.safeParse({
      item_id: TEST_UUID,
      declared_quantity: 0,
    });
    expect(result.success).toBe(false);
  });
});

describe('Request Validation', () => {
  it('validates a valid request', () => {
    const validInput: CreateRequestInput = {
      delivery_location_id: TEST_UUID,
      urgency: 'HIGH',
      required_by_date: '2026-12-25',
      items: [
        {
          item_id: TEST_UUID,
          requested_quantity: 5,
          urgency: 'HIGH',
        },
      ],
    };
    const result = createRequestSchema.safeParse(validInput);
    expect(result.success).toBe(true);
  });

  it('rejects request with invalid date', () => {
    const result = createRequestSchema.safeParse({
      delivery_location_id: TEST_UUID,
      urgency: 'HIGH',
      required_by_date: 'not-a-date',
      items: [{ item_id: TEST_UUID, requested_quantity: 5, urgency: 'HIGH' }],
    });
    expect(result.success).toBe(false);
  });
});

describe('Verification Validation', () => {
  it('validates accept action', () => {
    const result = verifyDonationItemSchema.safeParse({
      donation_item_id: TEST_UUID,
      action: 'ACCEPT',
      accepted_quantity: 10,
    });
    expect(result.success).toBe(true);
  });

  it('validates reject action', () => {
    const result = verifyDonationItemSchema.safeParse({
      donation_item_id: TEST_UUID,
      action: 'REJECT',
      rejected_quantity: 5,
    });
    expect(result.success).toBe(true);
  });

  it('rejects invalid action', () => {
    const result = verifyDonationItemSchema.safeParse({
      donation_item_id: TEST_UUID,
      action: 'INVALID' as any,
    });
    expect(result.success).toBe(false);
  });
});

describe('Allocation Approval Validation', () => {
  it('validates approve with idempotency key', () => {
    const result = approveAllocationSchema.safeParse({
      idempotency_key: 'key-123',
    });
    expect(result.success).toBe(true);
  });

  it('rejects approve without idempotency key', () => {
    const result = approveAllocationSchema.safeParse({
      idempotency_key: '',
    });
    expect(result.success).toBe(false);
  });

  it('validates reject with reason', () => {
    const result = rejectAllocationSchema.safeParse({
      reason: 'Insufficient stock',
    });
    expect(result.success).toBe(true);
  });

  it('rejects reject without reason', () => {
    const result = rejectAllocationSchema.safeParse({
      reason: '',
    });
    expect(result.success).toBe(false);
  });
});

describe('Delivery Validation', () => {
  it('validates accept task', () => {
    const result = acceptTaskSchema.safeParse({
      idempotency_key: 'key-123',
    });
    expect(result.success).toBe(true);
  });

  it('validates pickup task', () => {
    const result = pickupTaskSchema.safeParse({
      idempotency_key: 'key-123',
      picked_up_quantity: 10,
    });
    expect(result.success).toBe(true);
  });

  it('validates complete task', () => {
    const result = completeTaskSchema.safeParse({
      idempotency_key: 'key-123',
      delivered_quantity: 10,
    });
    expect(result.success).toBe(true);
  });

  it('validates fail task', () => {
    const result = failTaskSchema.safeParse({
      idempotency_key: 'key-123',
      reason: 'Vehicle breakdown',
    });
    expect(result.success).toBe(true);
  });
});

describe('Organization Validation', () => {
  it('validates organization creation', () => {
    const result = createOrganizationSchema.safeParse({
      name: 'Test Organization',
      type: 'collection_centre',
      description: 'A test collection centre',
    });
    expect(result.success).toBe(true);
  });

  it('rejects organization without name', () => {
    const result = createOrganizationSchema.safeParse({
      name: '',
      type: 'collection_centre',
    });
    expect(result.success).toBe(false);
  });
});
