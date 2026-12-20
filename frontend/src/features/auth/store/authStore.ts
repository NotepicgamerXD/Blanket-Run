import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import { PortalMode } from '@/shared/constants/enums';
import type { AuthMeResponse, OrganizationSummary } from '@/shared/types/api';

export interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  idToken: string | null;
  isPreviewMode: boolean;
  isLoading: boolean;
  isAuthenticated: boolean;

  user: AuthMeResponse | null;
  organizations: OrganizationSummary[];
  activeOrganizationId: string | null;
  activePortal: PortalMode;

  setTokens: (accessToken: string, refreshToken?: string | null, idToken?: string | null) => void;
  setSessionData: (user: AuthMeResponse, organizations: OrganizationSummary[]) => void;
  setActiveOrganizationId: (organizationId: string) => void;
  setActivePortal: (portal: PortalMode) => void;
  enterPreviewMode: (portal?: PortalMode) => void;
  setLoading: (loading: boolean) => void;
  logout: () => void;
}

const PREVIEW_ORG_ID = '11111111-1111-4111-8111-111111111111';
const PREVIEW_USER: AuthMeResponse = {
  user_id: '22222222-2222-4222-8222-222222222222',
  email: 'coordinator@blanketrun.local',
  full_name: 'Field Coordinator (Preview)',
  organization_id: PREVIEW_ORG_ID,
  organization_name: 'Metro Winter Relief Hub',
};

const PREVIEW_ORGS: OrganizationSummary[] = [
  {
    id: PREVIEW_ORG_ID,
    name: 'Metro Winter Relief Hub',
    slug: 'metro-winter-relief',
    status: 'active',
  },
  {
    id: '33333333-3333-4333-8333-333333333333',
    name: 'Northside Emergency Shelter',
    slug: 'northside-shelter',
    status: 'active',
  },
];

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      idToken: null,
      isPreviewMode: false,
      isLoading: false,
      isAuthenticated: false,
      user: null,
      organizations: [],
      activeOrganizationId: null,
      activePortal: PortalMode.OPERATIONS,

      setTokens: (accessToken, refreshToken = null, idToken = null) =>
        set({
          accessToken,
          refreshToken,
          idToken,
          isPreviewMode: false,
          isAuthenticated: Boolean(accessToken),
        }),

      setSessionData: (user, organizations) =>
        set((state) => ({
          user,
          organizations,
          activeOrganizationId:
            state.activeOrganizationId &&
            organizations.some((o) => o.id === state.activeOrganizationId)
              ? state.activeOrganizationId
              : user.organization_id || organizations[0]?.id || null,
          isAuthenticated: true,
          isLoading: false,
        })),

      setActiveOrganizationId: (organizationId) =>
        set((state) => {
          const matchedOrg = state.organizations.find((o) => o.id === organizationId);
          return {
            activeOrganizationId: organizationId,
            user: state.user && matchedOrg
              ? {
                  ...state.user,
                  organization_id: matchedOrg.id,
                  organization_name: matchedOrg.name,
                }
              : state.user,
          };
        }),

      setActivePortal: (activePortal) => set({ activePortal }),

      enterPreviewMode: (portal = PortalMode.OPERATIONS) =>
        set({
          accessToken: null,
          refreshToken: null,
          idToken: null,
          isPreviewMode: true,
          isAuthenticated: true,
          isLoading: false,
          user: PREVIEW_USER,
          organizations: PREVIEW_ORGS,
          activeOrganizationId: PREVIEW_ORG_ID,
          activePortal: portal,
        }),

      setLoading: (isLoading) => set({ isLoading }),

      logout: () =>
        set({
          accessToken: null,
          refreshToken: null,
          idToken: null,
          isPreviewMode: false,
          isAuthenticated: false,
          isLoading: false,
          user: null,
          organizations: [],
          activeOrganizationId: null,
          activePortal: PortalMode.OPERATIONS,
        }),
    }),
    {
      name: 'blanket-run-session',
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        idToken: state.idToken,
        isPreviewMode: state.isPreviewMode,
        user: state.user,
        organizations: state.organizations,
        activeOrganizationId: state.activeOrganizationId,
        activePortal: state.activePortal,
      }),
    },
  ),
);
