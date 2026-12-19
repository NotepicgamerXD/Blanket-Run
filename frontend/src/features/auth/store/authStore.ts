// Auth store with Zustand for client-side state management

import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import type { UserProfile, Membership, UserRole } from '@/shared/types/api';

interface AuthState {
  // Tokens
  accessToken: string | null;
  refreshToken: string | null;
  idToken: string | null;

  // User profile
  user: UserProfile | null;
  activeMembership: Membership | null;
  permissions: string[];

  // Loading states
  isLoading: boolean;
  isAuthenticated: boolean;

  // Actions
  setTokens: (accessToken: string, refreshToken: string, idToken?: string) => void;
  setUser: (user: UserProfile, activeMembership: Membership | null, permissions: string[]) => void;
  setActiveMembership: (membership: Membership | null) => void;
  setLoading: (loading: boolean) => void;
  logout: () => void;
  hasRole: (role: UserRole) => boolean;
  hasPermission: (permission: string) => boolean;
  getOrganizationId: () => string | null;
  getOrganizationType: () => string | null;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      // Initial state
      accessToken: null,
      refreshToken: null,
      idToken: null,
      user: null,
      activeMembership: null,
      permissions: [],
      isLoading: true,
      isAuthenticated: false,

      // Actions
      setTokens: (accessToken, refreshToken, idToken) =>
        set({
          accessToken,
          refreshToken,
          idToken,
          isAuthenticated: !!accessToken,
        }),

      setUser: (user, activeMembership, permissions) =>
        set({
          user,
          activeMembership,
          permissions,
          isLoading: false,
        }),

      setActiveMembership: (activeMembership) =>
        set({ activeMembership }),

      setLoading: (isLoading) => set({ isLoading }),

      logout: () =>
        set({
          accessToken: null,
          refreshToken: null,
          idToken: null,
          user: null,
          activeMembership: null,
          permissions: [],
          isAuthenticated: false,
          isLoading: false,
        }),

      hasRole: (role) => {
        const { activeMembership } = get();
        return activeMembership?.role === role;
      },

      hasPermission: (permission) => {
        const { permissions } = get();
        return permissions.includes(permission) || permissions.includes('*');
      },

      getOrganizationId: () => get().activeMembership?.organization_id ?? null,

      getOrganizationType: () => get().activeMembership?.organization_type ?? null,
    }),
    {
      name: 'blanket-run-auth',
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        idToken: state.idToken,
      }),
    }
  )
);

// Selectors for common use cases
export const useAccessToken = () => useAuthStore((state) => state.accessToken);
export const useRefreshToken = () => useAuthStore((state) => state.refreshToken);
export const useUser = () => useAuthStore((state) => state.user);
export const useActiveMembership = () => useAuthStore((state) => state.activeMembership);
export const usePermissions = () => useAuthStore((state) => state.permissions);
export const useIsAuthenticated = () => useAuthStore((state) => state.isAuthenticated);
export const useIsLoading = () => useAuthStore((state) => state.isLoading);
export const useHasRole = (role: UserRole) => useAuthStore((state) => state.hasRole(role));
export const useHasPermission = (permission: string) => useAuthStore((state) => state.hasPermission(permission));
