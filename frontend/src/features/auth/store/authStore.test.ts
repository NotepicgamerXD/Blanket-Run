import { beforeEach, describe, expect, it } from 'vitest';
import { PortalMode } from '@/shared/constants/enums';
import { useAuthStore } from './authStore';

describe('useAuthStore', () => {
  beforeEach(() => {
    useAuthStore.getState().logout();
  });

  it('enters preview mode with sample orgs and switches active org', () => {
    useAuthStore.getState().enterPreviewMode(PortalMode.WAREHOUSE);
    const state = useAuthStore.getState();

    expect(state.isAuthenticated).toBe(true);
    expect(state.isPreviewMode).toBe(true);
    expect(state.activePortal).toBe(PortalMode.WAREHOUSE);
    expect(state.organizations.length).toBe(2);

    const secondOrgId = state.organizations[1].id;
    state.setActiveOrganizationId(secondOrgId);
    expect(useAuthStore.getState().activeOrganizationId).toBe(secondOrgId);
    expect(useAuthStore.getState().user?.organization_id).toBe(secondOrgId);
  });

  it('clears state on logout', () => {
    useAuthStore.getState().setTokens('jwt-token', 'refresh-token');
    useAuthStore.getState().logout();
    const state = useAuthStore.getState();

    expect(state.isAuthenticated).toBe(false);
    expect(state.accessToken).toBeNull();
    expect(state.user).toBeNull();
  });
});
