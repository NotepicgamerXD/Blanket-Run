import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ConfirmDialog } from './ConfirmDialog';
import { MetricCard } from './MetricCard';
import { HorizontalBarChart } from './DataVisualization';
import { PriorityIndicator } from './StatusBadge';

describe('Enterprise UI primitives', () => {
  it('ConfirmDialog requires reason when requireReason=true and invokes onConfirm', () => {
    const onConfirm = vi.fn();
    const onCancel = vi.fn();

    render(
      <ConfirmDialog
        open
        title="Cancel Donation"
        description="Confirm cancellation"
        confirmLabel="Confirm Cancellation"
        requireReason
        onConfirm={onConfirm}
        onCancel={onCancel}
      />,
    );

    const confirmBtn = screen.getByRole('button', { name: 'Confirm Cancellation' });
    expect(confirmBtn).toBeDisabled();

    const input = screen.getByPlaceholderText('Provide an operational reason for the audit log');
    fireEvent.change(input, { target: { value: 'Duplicate entry' } });
    expect(confirmBtn).toBeEnabled();

    fireEvent.click(confirmBtn);
    expect(onConfirm).toHaveBeenCalledWith('Duplicate entry');
  });

  it('MetricCard renders unavailable state cleanly without fabricating numbers', () => {
    render(<MetricCard label="Active Requests" value="0" unavailable hint="Stubbed endpoint" />);
    expect(screen.getByText('Active Requests')).toBeInTheDocument();
    expect(screen.getByText('Unavailable')).toBeInTheDocument();
    expect(screen.queryByText('0')).not.toBeInTheDocument();
  });

  it('HorizontalBarChart renders real data labels and units', () => {
    render(
      <HorizontalBarChart
        title="Available stock"
        unit="units"
        data={[
          { label: 'blankets', value: 120 },
          { label: 'food', value: 45 },
        ]}
      />,
    );
    expect(screen.getByText('Available stock')).toBeInTheDocument();
    expect(screen.getByText('Unit: units')).toBeInTheDocument();
    expect(screen.getByText('blankets')).toBeInTheDocument();
    expect(screen.getByText('120')).toBeInTheDocument();
  });

  it('PriorityIndicator renders text label alongside icon', () => {
    render(<PriorityIndicator priority="emergency" />);
    expect(screen.getByText('Emergency')).toBeInTheDocument();
  });
});
