// Auth store tests

import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import { useAuthStore } from './authStore';

describe('Auth Store', () => {
  beforeEach(() => {
    // Reset store to initial state
    useAuthStore.setState({
      accessToken: null,
      refreshToken: null,
      idToken: null,
      user: null,
      activeMembership: null,
      permissions: [],
      isLoading: false,
      isAuthenticated: false,
    });
  });

  afterEach(() => {
    // Clear localStorage
    localStorage.clear();
  });

  it('has initial state', () => {
    const state = useAuthStore.getState();
    expect(state.accessToken).toBeNull();
    expect(state.isAuthenticated).toBe(false);
    expect(state.user).toBeNull();
    expect(state.activeMembership).toBeNull();
    expect(state.permissions).toEqual([]);
    expect(state.isLoading).toBe(false);
  });

  it('setTokens updates access and refresh tokens', () => {
    useAuthStore.getState().setTokens('access-123', 'refresh-456', 'id-789');
    const state = useAuthStore.getState();
    expect(state.accessToken).toBe('access-123');
    expect(state.refreshToken).toBe('refresh-456');
    expect(state.idToken).toBe('id-789');
    expect(state.isAuthenticated).toBe(true);
  });

  it('setUser updates user profile', () => {
    const mockUser = {
      id: 'user-1',
      cognito_sub: 'cognito-1',
      email: 'test@example.com',
      full_name: 'Test User',
      memberships: [],
    };
    const mockMembership = {
      id: 'membership-1',
      organization_id: 'org-1',
      role: 'donor',
      is_active: true,
    };

    useAuthStore.getState().setUser(mockUser, mockMembership, ['donations:read']);
    const state = useAuthStore.getState();
    expect(state.user).toEqual(mockUser);
    expect(state.activeMembership).toEqual(mockMembership);
    expect(state.permissions).toEqual(['donations:read']);
  });

  it('setActiveMembership updates active membership', () => {
    const membership = {
      id: 'membership-1',
      organization_id: 'org-1',
      role: 'org_admin',
      is_active: true,
    };
    useAuthStore.getState().setActiveMembership(membership);
    expect(useAuthStore.getState().activeMembership).toEqual(membership);
  });

  it('logout clears all state', () => {
    // Set some state first
    useAuthStore.getState().setTokens('access', 'refresh');
    useAuthStore.getState().setUser(
      { id: '1', cognito_sub: 'sub', email: 'a@b.com', full_name: 'A', memberships: [] },
      { id: 'm1', organization_id: 'o1', role: 'donor', is_active: true },
      []
    );

    useAuthStore.getState().logout();
    const state = useAuthStore.getState();
    expect(state.accessToken).toBeNull();
    expect(state.refreshToken).toBeNull();
    expect(state.user).toBeNull();
    expect(state.isAuthenticated).toBe(false);
  });

  it('hasRole checks active membership role', () => {
    useAuthStore.getState().setActiveMembership({
      id: 'm1',
      organization_id: 'o1',
      role: 'org_admin',
      is_active: true,
    });

    expect(useAuthStore.getState().hasRole('org_admin')).toBe(true);
    expect(useAuthStore.getState().hasRole('donor')).toBe(false);
  });

  it('hasPermission checks permissions list', () => {
    useAuthStore.getState().setUser(
      { id: '1', cognito_sub: 'sub', email: 'a@b.com', full_name: 'A', memberships: [] },
      null,
      ['donations:read', 'donations:write']
    );

    expect(useAuthStore.getState().hasPermission('donations:read')).toBe(true);
    expect(useAuthStore.getState().hasPermission('donations:write')).toBe(true);
    expect(useAuthStore.getState().hasPermission('admin:all')).toBe(false);
  });

  it('getOrganizationId returns active membership org id', () => {
    useAuthStore.getState().setActiveMembership({
      id: 'm1',
      organization_id: 'org-123',
      role: 'donor',
      is_active: true,
    });
    expect(useAuthStore.getState().getOrganizationId()).toBe('org-123');
  });

  it('getOrganizationId returns null when no membership', () => {
    useAuthStore.getState().setActiveMembership(null);
    expect(useAuthStore.getState().getOrganizationId()).toBeNull();
  });
});
