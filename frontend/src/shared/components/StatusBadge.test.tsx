import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { StatusBadge } from './StatusBadge';

describe('StatusBadge', () => {
  it('renders humanized status text', () => {
    render(<StatusBadge value="partially_fulfilled" />);
    expect(screen.getByText('Partially Fulfilled')).toBeInTheDocument();
  });

  it('renders dash when value is null', () => {
    render(<StatusBadge value={null} />);
    expect(screen.getByText('—')).toBeInTheDocument();
  });
});
