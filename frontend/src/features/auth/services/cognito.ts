import { generatePKCE, generateRandomState } from './pkce';

const COGNITO_USER_POOL_ID = import.meta.env.VITE_COGNITO_USER_POOL_ID || '';
const APP_CLIENT_ID = import.meta.env.VITE_COGNITO_APP_CLIENT_ID || '';
const AUTH_DOMAIN = import.meta.env.VITE_COGNITO_AUTH_DOMAIN || '';
const REDIRECT_URI =
  import.meta.env.VITE_COGNITO_REDIRECT_URI || `${window.location.origin}/auth/callback`;
const LOGOUT_URI = import.meta.env.VITE_COGNITO_LOGOUT_URI || `${window.location.origin}/login`;

const PKCE_VERIFIER_KEY = 'blanket_run_pkce_verifier';
const PKCE_STATE_KEY = 'blanket_run_pkce_state';

export function isCognitoConfigured(): boolean {
  return Boolean(
    COGNITO_USER_POOL_ID &&
      APP_CLIENT_ID &&
      AUTH_DOMAIN &&
      !COGNITO_USER_POOL_ID.includes('your-user-pool-id') &&
      !APP_CLIENT_ID.includes('your-app-client-id') &&
      !AUTH_DOMAIN.includes('your-domain'),
  );
}

export async function buildCognitoLoginUrl(): Promise<string> {
  return buildCognitoHostedUrl('login');
}

export async function buildCognitoSignupUrl(): Promise<string> {
  return buildCognitoHostedUrl('signup');
}

async function buildCognitoHostedUrl(mode: 'login' | 'signup'): Promise<string> {
  const { codeVerifier, codeChallenge } = await generatePKCE();
  const state = generateRandomState();

  sessionStorage.setItem(PKCE_VERIFIER_KEY, codeVerifier);
  sessionStorage.setItem(PKCE_STATE_KEY, state);

  const params = new URLSearchParams({
    response_type: 'code',
    client_id: APP_CLIENT_ID,
    redirect_uri: REDIRECT_URI,
    scope: 'openid email profile',
    code_challenge: codeChallenge,
    code_challenge_method: 'S256',
    state,
  });

  return `https://${AUTH_DOMAIN}/${mode}?${params.toString()}`;
}

export function buildCognitoLogoutUrl(): string {
  const params = new URLSearchParams({
    client_id: APP_CLIENT_ID,
    logout_uri: LOGOUT_URI,
  });
  return `https://${AUTH_DOMAIN}/logout?${params.toString()}`;
}

export async function exchangeCodeForTokens(
  code: string,
  state: string,
): Promise<{ accessToken: string; refreshToken: string | null; idToken: string | null }> {
  const expectedState = sessionStorage.getItem(PKCE_STATE_KEY);
  const codeVerifier = sessionStorage.getItem(PKCE_VERIFIER_KEY);

  sessionStorage.removeItem(PKCE_STATE_KEY);
  sessionStorage.removeItem(PKCE_VERIFIER_KEY);

  if (!expectedState || state !== expectedState) {
    throw new Error('OAuth state mismatch. Please retry sign-in.');
  }
  if (!codeVerifier) {
    throw new Error('Missing PKCE code verifier. Please retry sign-in.');
  }

  const body = new URLSearchParams({
    grant_type: 'authorization_code',
    client_id: APP_CLIENT_ID,
    code,
    redirect_uri: REDIRECT_URI,
    code_verifier: codeVerifier,
  });

  const response = await fetch(`https://${AUTH_DOMAIN}/oauth2/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: body.toString(),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`Cognito token exchange failed (${response.status}): ${errorText}`);
  }

  const payload = (await response.json()) as {
    access_token: string;
    refresh_token?: string;
    id_token?: string;
  };

  return {
    accessToken: payload.access_token,
    refreshToken: payload.refresh_token ?? null,
    idToken: payload.id_token ?? null,
  };
}
