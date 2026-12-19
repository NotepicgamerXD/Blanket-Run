// Validation utilities using Zod

import { z } from 'zod';

// Common validation schemas
export const emailSchema = z.string().email('Invalid email address');

export const passwordSchema = z
  .string()
  .min(8, 'Password must be at least 8 characters')
  .regex(/[A-Z]/, 'Password must contain at least one uppercase letter')
  .regex(/[a-z]/, 'Password must contain at least one lowercase letter')
  .regex(/[0-9]/, 'Password must contain at least one number')
  .regex(/[^A-Za-z0-9]/, 'Password must contain at least one special character');

export const phoneSchema = z.string().regex(/^\+?[1-9]\d{1,14}$/, 'Invalid phone number');

export const requiredStringSchema = (fieldName: string) =>
  z.string().min(1, `${fieldName} is required`);

export const positiveNumberSchema = (fieldName: string) =>
  z.number().positive(`${fieldName} must be positive`);

export const nonNegativeNumberSchema = (fieldName: string) =>
  z.number().nonnegative(`${fieldName} cannot be negative`);

export const urlSchema = z.string().url('Invalid URL');

// Donation validation
export const createDonationItemSchema = z.object({
  item_id: z.string().uuid('Invalid item'),
  declared_quantity: z.number().positive('Quantity must be positive'),
  condition: z.enum(['NEW', 'LIKE_NEW', 'GOOD', 'FAIR', 'POOR', 'DAMAGED', 'EXPIRED']).optional(),
  expiry_date: z.string().optional().refine((val) => !val || !isNaN(Date.parse(val)), 'Invalid date'),
  notes: z.string().optional(),
});

export const createDonationSchema = z.object({
  receiving_organization_id: z.string().uuid('Invalid organization'),
  handover_location_id: z.string().uuid().optional(),
  handover_date: z.string().optional().refine((val) => !val || !isNaN(Date.parse(val)), 'Invalid date'),
  handover_notes: z.string().optional(),
  items: z.array(createDonationItemSchema).min(1, 'At least one item is required'),
});

// Request validation
export const createRequestItemSchema = z.object({
  item_id: z.string().uuid('Invalid item'),
  requested_quantity: z.number().positive('Quantity must be positive'),
  urgency: z.enum(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']),
  notes: z.string().optional(),
});

export const createRequestSchema = z.object({
  delivery_location_id: z.string().uuid('Invalid delivery location'),
  urgency: z.enum(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']),
  required_by_date: z.string().refine((val) => !isNaN(Date.parse(val)), 'Invalid date'),
  notes: z.string().optional(),
  items: z.array(createRequestItemSchema).min(1, 'At least one item is required'),
});

// Verification validation
export const verifyDonationItemSchema = z.object({
  donation_item_id: z.string().uuid('Invalid donation item'),
  action: z.enum(['ACCEPT', 'REJECT', 'QUARANTINE']),
  accepted_quantity: z.number().nonnegative().optional(),
  rejected_quantity: z.number().nonnegative().optional(),
  condition: z.enum(['NEW', 'LIKE_NEW', 'GOOD', 'FAIR', 'POOR', 'DAMAGED', 'EXPIRED']).optional(),
  expiry_date: z.string().optional().refine((val) => !val || !isNaN(Date.parse(val)), 'Invalid date'),
  notes: z.string().optional(),
});

export const verifyDonationSchema = z.object({
  verified_items: z.array(verifyDonationItemSchema).min(1, 'At least one item is required'),
});

// Allocation approval validation
export const approveAllocationSchema = z.object({
  idempotency_key: z.string().min(1, 'Idempotency key is required'),
});

export const rejectAllocationSchema = z.object({
  reason: z.string().min(1, 'Reason is required'),
});

// Delivery validation
export const acceptTaskSchema = z.object({
  idempotency_key: z.string().min(1, 'Idempotency key is required'),
});

export const pickupTaskSchema = z.object({
  idempotency_key: z.string().min(1, 'Idempotency key is required'),
  picked_up_quantity: z.number().positive('Quantity must be positive'),
  notes: z.string().optional(),
  photos: z.array(z.string()).optional(),
});

export const completeTaskSchema = z.object({
  idempotency_key: z.string().min(1, 'Idempotency key is required'),
  delivered_quantity: z.number().positive('Quantity must be positive'),
  notes: z.string().optional(),
  photos: z.array(z.string()).optional(),
  recipient_name: z.string().optional(),
  recipient_signature: z.string().optional(),
});

export const failTaskSchema = z.object({
  idempotency_key: z.string().min(1, 'Idempotency key is required'),
  reason: z.string().min(1, 'Reason is required'),
  notes: z.string().optional(),
  discrepancy_quantity: z.number().nonnegative().optional(),
  discrepancy_details: z.string().optional(),
});

// Organization validation
export const createOrganizationSchema = z.object({
  name: z.string().min(1, 'Name is required').max(255, 'Name too long'),
  type: z.enum(['collection_centre', 'ngo', 'shelter', 'platform']),
  description: z.string().optional(),
  address: z.string().optional(),
  city: z.string().optional(),
  state: z.string().optional(),
  country: z.string().optional(),
  postal_code: z.string().optional(),
  latitude: z.number().optional(),
  longitude: z.number().optional(),
  phone: z.string().optional(),
  email: z.string().email('Invalid email').optional().or(z.literal('')),
  website: z.string().url('Invalid URL').optional().or(z.literal('')),
});

// Type helpers
export type CreateDonationItemInput = z.infer<typeof createDonationItemSchema>;
export type CreateDonationInput = z.infer<typeof createDonationSchema>;
export type CreateRequestItemInput = z.infer<typeof createRequestItemSchema>;
export type CreateRequestInput = z.infer<typeof createRequestSchema>;
export type VerifyDonationItemInput = z.infer<typeof verifyDonationItemSchema>;
export type VerifyDonationInput = z.infer<typeof verifyDonationSchema>;
export type ApproveAllocationInput = z.infer<typeof approveAllocationSchema>;
export type RejectAllocationInput = z.infer<typeof rejectAllocationSchema>;
export type AcceptTaskInput = z.infer<typeof acceptTaskSchema>;
export type PickupTaskInput = z.infer<typeof pickupTaskSchema>;
export type CompleteTaskInput = z.infer<typeof completeTaskSchema>;
export type FailTaskInput = z.infer<typeof failTaskSchema>;
export type CreateOrganizationInput = z.infer<typeof createOrganizationSchema>;
