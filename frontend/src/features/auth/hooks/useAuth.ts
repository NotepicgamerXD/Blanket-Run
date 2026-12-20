import { useCallback } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { authApi } from '@/shared/api/endpoints';
import { PortalMode } from '@/shared/constants/enums';
import { useAuthStore } from '@/features/auth/store/authStore';
import {
  buildCognitoLoginUrl,
  buildCognitoLogoutUrl,
  isCognitoConfigured,
} from '@/features/auth/services/cognito';

export function useAuth() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const store = useAuthStore();

  const loadProfileAndOrgs = useCallback(async () => {
    const [me, orgs] = await Promise.all([authApi.me(), authApi.listOrganizations()]);
    store.setSessionData(me, orgs);
    return { me, orgs };
  }, [store]);

  const signInWithToken = useCallback(
    async (token: string) => {
      const trimmed = token.trim().replace(/^Bearer\s+/i, '');
      if (!trimmed) {
        throw new Error('Please paste a valid Cognito JWT bearer token.');
      }
      store.setTokens(trimmed);
      try {
        await loadProfileAndOrgs();
        navigate('/');
      } catch (err) {
        store.logout();
        throw err;
      }
    },
    [loadProfileAndOrgs, navigate, store],
  );

  const signInWithCognito = useCallback(async () => {
    if (!isCognitoConfigured()) {
      throw new Error('Cognito environment variables are not configured in frontend/.env.local.');
    }
    const url = await buildCognitoLoginUrl();
    window.location.href = url;
  }, []);

  const enterPreview = useCallback(
    (portal: PortalMode = PortalMode.OPERATIONS) => {
      store.enterPreviewMode(portal);
      navigate('/');
    },
    [navigate, store],
  );

  const switchOrganization = useCallback(
    async (orgId: string) => {
      if (!store.isPreviewMode) {
        await authApi.switchOrganization(orgId);
      }
      store.setActiveOrganizationId(orgId);
      await queryClient.invalidateQueries();
    },
    [queryClient, store],
  );

  const logout = useCallback(() => {
    const wasPreview = store.isPreviewMode;
    store.logout();
    queryClient.clear();
    if (!wasPreview && isCognitoConfigured()) {
      window.location.href = buildCognitoLogoutUrl();
    } else {
      navigate('/login');
    }
  }, [navigate, queryClient, store]);

  return {
    ...store,
    cognitoConfigured: isCognitoConfigured(),
    loadProfileAndOrgs,
    signInWithToken,
    signInWithCognito,
    enterPreview,
    switchOrganization,
    logout,
  };
}
