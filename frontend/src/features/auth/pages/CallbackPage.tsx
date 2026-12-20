import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { exchangeCodeForTokens } from '@/features/auth/services/cognito';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { setDocumentMetadata } from '@/shared/utils/documentMetadata';

export function CallbackPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { setTokens, loadProfileAndOrgs, logout } = useAuth();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setDocumentMetadata({
      title: 'Completing Sign-In',
      description: 'Validating authentication callback and loading organization access.',
    });
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function completeAuth() {
      const oauthError = searchParams.get('error');
      const oauthErrorDesc = searchParams.get('error_description');
      const code = searchParams.get('code');
      const state = searchParams.get('state');

      if (oauthError) {
        if (!cancelled) setError(oauthErrorDesc || oauthError);
        return;
      }

      if (!code || !state) {
        if (!cancelled) setError('Missing authorization code or state in callback URL.');
        return;
      }

      try {
        const tokens = await exchangeCodeForTokens(code, state);
        setTokens(tokens.accessToken, tokens.refreshToken, tokens.idToken);
        await loadProfileAndOrgs();
        if (!cancelled) navigate('/', { replace: true });
      } catch (err) {
        logout();
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Authentication failed.');
        }
      }
    }

    completeAuth();
    return () => {
      cancelled = true;
    };
  }, [loadProfileAndOrgs, logout, navigate, searchParams, setTokens]);

  if (error) {
    return (
      <div className="min-h-screen bg-canvas flex items-center justify-center px-4">
        <div className="w-full max-w-md rounded-xl border border-danger-600/25 bg-surface p-6 space-y-4">
          <h1 className="text-base font-semibold text-ink">Sign-in could not be completed</h1>
          <p className="text-sm text-danger-700">{error}</p>
          <Link
            to="/login"
            className="inline-flex h-9 items-center justify-center rounded-lg bg-primary-700 px-4 text-sm font-medium text-white hover:bg-primary-800"
          >
            Back to Sign In
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-canvas flex items-center justify-center px-4">
      <div className="flex items-center gap-3 rounded-xl border border-border bg-surface px-5 py-4 text-sm text-ink">
        <Loader2 className="h-4 w-4 animate-spin text-primary-700" />
        <span>Verifying Cognito session and organization membership…</span>
      </div>
    </div>
  );
}
