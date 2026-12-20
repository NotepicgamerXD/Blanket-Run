import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { Providers } from '@/app/providers';
import { useAuthStore } from '@/features/auth/store/authStore';
import { PortalMode } from '@/shared/constants/enums';
import { OperationsPage } from '@/features/operations/OperationsPage';

describe('OperationsPage preview isolation', () => {
  beforeEach(() => {
    useAuthStore.getState().logout();
    vi.restoreAllMocks();
  });

  it('shows sample operational data in Local UI Preview mode', () => {
    useAuthStore.getState().enterPreviewMode(PortalMode.OPERATIONS);

    render(
      <Providers>
        <MemoryRouter>
          <OperationsPage />
        </MemoryRouter>
      </Providers>,
    );

    expect(
      screen.getByText(/Offline Preview Mode: displaying sample operational dataset/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/6 total batches/i)).toBeInTheDocument();
    expect(screen.getByText(/5 total shelter requests/i)).toBeInTheDocument();
  });

  it('never shows fake preview data when authenticated with a real account', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ items: [], total: 0, limit: 100, offset: 0 }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );

    useAuthStore.getState().setTokens('real-jwt-token');
    useAuthStore.getState().setSessionData(
      {
        user_id: 'u-1',
        email: 'registered@example.com',
        full_name: 'Registered User',
        organization_id: 'org-1',
        organization_name: 'My Org',
      },
      [{ id: 'org-1', name: 'My Org', slug: 'my-org', status: 'active' }],
    );

    render(
      <Providers>
        <MemoryRouter>
          <OperationsPage />
        </MemoryRouter>
      </Providers>,
    );

    expect(
      screen.queryByText(/Offline Preview Mode: displaying sample operational dataset/i),
    ).not.toBeInTheDocument();
    expect(await screen.findByText(/0 total batches/i)).toBeInTheDocument();
    expect(await screen.findByText(/0 total shelter requests/i)).toBeInTheDocument();
  });
});
