// Formatting utility tests

import { describe, it, expect } from 'vitest';
import {
  formatDate,
  formatDateTime,
  formatRelativeTime,
  formatNumber,
  formatQuantity,
  truncate,
  capitalize,
  slugify,
  getInitials,
  formatFileSize,
  formatPercentage,
} from './format';

describe('formatDate', () => {
  it('formats a date string', () => {
    expect(formatDate('2026-12-19T10:00:00Z')).toContain('2026');
  });

  it('returns Invalid date for invalid input', () => {
    expect(formatDate('not-a-date')).toBe('Invalid date');
  });
});

describe('formatDateTime', () => {
  it('formats date and time', () => {
    const result = formatDateTime('2026-12-19T10:00:00Z');
    expect(result).toContain('2026');
    expect(result).toContain('December');
  });
});

describe('formatRelativeTime', () => {
  it('returns relative time string', () => {
    const result = formatRelativeTime(new Date().toISOString());
    expect(result).toMatch(/ago/);
  });
});

describe('formatNumber', () => {
  it('formats a number', () => {
    expect(formatNumber(1000)).toBe('1,000');
  });

  it('formats with options', () => {
    expect(formatNumber(0.5, { style: 'percent' })).toBe('50%');
  });
});

describe('formatQuantity', () => {
  it('formats quantity with unit', () => {
    expect(formatQuantity(10, 'kg')).toBe('10 kg');
  });
});

describe('truncate', () => {
  it('truncates long strings', () => {
    expect(truncate('Hello World', 5)).toBe('Hello...');
  });

  it('returns short strings unchanged', () => {
    expect(truncate('Hi', 10)).toBe('Hi');
  });
});

describe('capitalize', () => {
  it('capitalizes first letter', () => {
    expect(capitalize('hello')).toBe('Hello');
  });
});

describe('slugify', () => {
  it('creates URL-friendly slug', () => {
    expect(slugify('Hello World!')).toBe('hello-world');
  });
});

describe('getInitials', () => {
  it('gets initials from name', () => {
    expect(getInitials('John Doe')).toBe('JD');
    expect(getInitials('John')).toBe('J');
  });
});

describe('formatFileSize', () => {
  it('formats bytes', () => {
    expect(formatFileSize(0)).toBe('0 Bytes');
    expect(formatFileSize(1024)).toBe('1 KB');
    expect(formatFileSize(1048576)).toBe('1 MB');
  });
});

describe('formatPercentage', () => {
  it('calculates percentage', () => {
    expect(formatPercentage(50, 100)).toBe('50%');
    expect(formatPercentage(0, 100)).toBe('0%');
    expect(formatPercentage(100, 100)).toBe('100%');
  });

  it('handles zero denominator', () => {
    expect(formatPercentage(5, 0)).toBe('0%');
  });
});
