// Auth hooks for authentication flow

import { useEffect, useCallback } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAuthStore } from '@/features/auth/store/authStore';
import { authApi } from '@/shared/api';
import {
  getLoginUrl,
  getSignupUrl,
  getLogoutUrl,
  exchangeCodeForTokens,
  parseAuthCallback,
  isAuthCallback,
  refreshAccessToken,
  globalSignOut,
} from '@/features/auth/services/cognito';

export function useAuth() {
  const {
    accessToken,
    refreshToken,
    setTokens,
    setUser,
    setLoading,
    logout: storeLogout,
    isLoading,
    isAuthenticated,
  } = useAuthStore();
  const navigate = useNavigate();
  const location = useLocation();

  // Initialize auth on app load
  useEffect(() => {
    const initAuth = async () => {
      // Check if we're in an auth callback
      if (isAuthCallback()) {
        const { code, error, errorDescription, state } = parseAuthCallback();

        if (error) {
          console.error('Auth error:', error, errorDescription);
          navigate('/login?error=' + encodeURIComponent(errorDescription || error));
          return;
        }

        if (code && state) {
          try {
            const tokens = await exchangeCodeForTokens(code, state);
            setTokens(tokens.accessToken, tokens.refreshToken, tokens.idToken);
            await loadUserProfile(tokens.accessToken);
            navigate('/');
          } catch (err) {
            console.error('Token exchange failed:', err);
            navigate('/login?error=authentication_failed');
          }
        }
        return;
      }

      // If we have tokens, load user profile
      if (accessToken) {
        try {
          await loadUserProfile(accessToken);
        } catch (err) {
          // If token expired, try to refresh
          if (refreshToken) {
            try {
              const tokens = await refreshAccessToken(refreshToken);
              setTokens(tokens.accessToken, tokens.refreshToken, tokens.idToken);
              await loadUserProfile(tokens.accessToken);
            } catch (refreshErr) {
              console.error('Token refresh failed:', refreshErr);
              storeLogout();
              navigate('/login');
            }
          } else {
            storeLogout();
            navigate('/login');
          }
        }
      } else {
        setLoading(false);
      }
    };

    initAuth();
  }, [accessToken, refreshToken, navigate, setTokens, setLoading, storeLogout]);

  const loadUserProfile = async (token: string) => {
    try {
      const response = await authApi.me();
      setUser(response.user, response.active_membership, response.permissions);
    } catch (err) {
      throw err;
    }
  };

  const login = useCallback(() => {
    window.location.href = getLoginUrl();
  }, []);

  const signup = useCallback(() => {
    window.location.href = getSignupUrl();
  }, []);

  const logout = useCallback(async () => {
    if (accessToken) {
      try {
        await globalSignOut(accessToken);
      } catch (err) {
        console.warn('Global sign out failed:', err);
      }
    }
    storeLogout();
    window.location.href = getLogoutUrl();
  }, [accessToken, storeLogout]);

  const switchOrganization = useCallback(
    async (membershipId: string) => {
      // This would call an API to switch active membership
      // For now, we'll reload the user profile
      if (accessToken) {
        await loadUserProfile(accessToken);
      }
    },
    [accessToken]
  );

  return {
    // State
    isAuthenticated,
    isLoading,
    user: useAuthStore((state) => state.user),
    activeMembership: useAuthStore((state) => state.activeMembership),
    permissions: useAuthStore((state) => state.permissions),

    // Actions
    login,
    signup,
    logout,
    switchOrganization,
    refreshProfile: () => accessToken && loadUserProfile(accessToken),
  };
}

// Hook for protected routes
export function useRequireAuth(redirectTo: string = '/login') {
  const { isAuthenticated, isLoading } = useAuthStore();
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      navigate(redirectTo, { state: { from: location } });
    }
  }, [isAuthenticated, isLoading, navigate, redirectTo, location]);

  return { isAuthenticated, isLoading };
}

// Hook for role-based access
export function useRequireRole(allowedRoles: string[], redirectTo: string = '/') {
  const { isAuthenticated, isLoading } = useAuthStore();
  const activeMembership = useAuthStore((state) => state.activeMembership);
  const navigate = useNavigate();

  useEffect(() => {
    if (!isLoading && isAuthenticated) {
      const userRole = activeMembership?.role;
      if (!userRole || !allowedRoles.includes(userRole)) {
        navigate(redirectTo);
      }
    }
  }, [isAuthenticated, isLoading, activeMembership, allowedRoles, navigate]);

  return { isAuthenticated, isLoading, hasAccess: allowedRoles.includes(activeMembership?.role || '') };
}
