// Badge component tests

import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { Badge, StatusBadge } from './Badge';

describe('Badge', () => {
  it('renders children as text', () => {
    render(<Badge>Status</Badge>);
    expect(screen.getByText('Status')).toBeInTheDocument();
  });

  it('applies primary variant', () => {
    render(<Badge variant="primary">Primary</Badge>);
    expect(screen.getByText('Primary')).toHaveClass('badge-primary');
  });

  it('applies success variant', () => {
    render(<Badge variant="success">Success</Badge>);
    expect(screen.getByText('Success')).toHaveClass('badge-success');
  });

  it('applies warning variant', () => {
    render(<Badge variant="warning">Warning</Badge>);
    expect(screen.getByText('Warning')).toHaveClass('badge-warning');
  });

  it('applies danger variant', () => {
    render(<Badge variant="danger">Danger</Badge>);
    expect(screen.getByText('Danger')).toHaveClass('badge-danger');
  });

  it('renders dot indicator', () => {
    render(<Badge dot>With Dot</Badge>);
    const dot = screen.getByText('With Dot').parentElement?.querySelector('[aria-hidden="true"]');
    expect(dot).toBeInTheDocument();
  });
});

describe('StatusBadge', () => {
  it('maps status to color class', () => {
    render(<StatusBadge status="VERIFIED" />);
    expect(screen.getByText('VERIFIED')).toHaveClass('badge-success');
  });

  it('maps status to danger color', () => {
    render(<StatusBadge status="REJECTED" />);
    expect(screen.getByText('REJECTED')).toHaveClass('badge-danger');
  });

  it('defaults to neutral for unknown status', () => {
    render(<StatusBadge status="UNKNOWN_STATUS" />);
    expect(screen.getByText('UNKNOWN_STATUS')).toHaveClass('badge-neutral');
  });
});
