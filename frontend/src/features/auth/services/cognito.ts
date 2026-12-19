// Cognito authentication service for browser-based Authorization Code flow with PKCE

import {
  CognitoIdentityProviderClient,
  InitiateAuthCommand,
  RespondToAuthChallengeCommand,
  GlobalSignOutCommand,
  GetUserCommand,
  ConfirmSignUpCommand,
  ResendConfirmationCodeCommand,
  ForgotPasswordCommand,
  ConfirmForgotPasswordCommand,
  ChangePasswordCommand,
  UpdateUserAttributesCommand,
  type AuthFlowType,
} from '@aws-sdk/client-cognito-identity-provider';
import { generatePKCE, validatePKCE } from './pkce';

const COGNITO_REGION = import.meta.env.VITE_COGNITO_REGION || 'us-east-1';
const USER_POOL_ID = import.meta.env.VITE_COGNITO_USER_POOL_ID;
const APP_CLIENT_ID = import.meta.env.VITE_COGNITO_APP_CLIENT_ID;
const AUTH_DOMAIN = import.meta.env.VITE_COGNITO_AUTH_DOMAIN;
const REDIRECT_URI = import.meta.env.VITE_COGNITO_REDIRECT_URI || `${window.location.origin}/auth/callback`;
const LOGOUT_URI = import.meta.env.VITE_COGNITO_LOGOUT_URI || window.location.origin;

const client = new CognitoIdentityProviderClient({ region: COGNITO_REGION });

// PKCE storage keys
const PKCE_VERIFIER_KEY = 'cognito_pkce_verifier';
const PKCE_STATE_KEY = 'cognito_pkce_state';
const AUTH_NONCE_KEY = 'cognito_auth_nonce';

// Generate random state/nonce
function generateRandomString(length: number = 32): string {
  const array = new Uint8Array(length);
  crypto.getRandomValues(array);
  return Array.from(array, (byte) => byte.toString(16).padStart(2, '0')).join('');
}

// Build Cognito hosted UI URLs
export function getLoginUrl(): string {
  const { codeChallenge, codeVerifier } = generatePKCE();
  const state = generateRandomString();
  const nonce = generateRandomString();

  // Store PKCE params for callback
  sessionStorage.setItem(PKCE_VERIFIER_KEY, codeVerifier);
  sessionStorage.setItem(PKCE_STATE_KEY, state);
  sessionStorage.setItem(AUTH_NONCE_KEY, nonce);

  const params = new URLSearchParams({
    response_type: 'code',
    client_id: APP_CLIENT_ID,
    redirect_uri: REDIRECT_URI,
    scope: 'openid email profile',
    code_challenge: codeChallenge,
    code_challenge_method: 'S256',
    state,
    nonce,
  });

  return `https://${AUTH_DOMAIN}/login?${params.toString()}`;
}

export function getSignupUrl(): string {
  const { codeChallenge, codeVerifier } = generatePKCE();
  const state = generateRandomString();
  const nonce = generateRandomString();

  sessionStorage.setItem(PKCE_VERIFIER_KEY, codeVerifier);
  sessionStorage.setItem(PKCE_STATE_KEY, state);
  sessionStorage.setItem(AUTH_NONCE_KEY, nonce);

  const params = new URLSearchParams({
    response_type: 'code',
    client_id: APP_CLIENT_ID,
    redirect_uri: REDIRECT_URI,
    scope: 'openid email profile',
    code_challenge: codeChallenge,
    code_challenge_method: 'S256',
    state,
    nonce,
  });

  return `https://${AUTH_DOMAIN}/signup?${params.toString()}`;
}

export function getLogoutUrl(): string {
  const params = new URLSearchParams({
    client_id: APP_CLIENT_ID,
    logout_uri: LOGOUT_URI,
  });

  return `https://${AUTH_DOMAIN}/logout?${params.toString()}`;
}

// Exchange authorization code for tokens
export async function exchangeCodeForTokens(code: string, state: string): Promise<{
  accessToken: string;
  refreshToken: string;
  idToken: string;
}> {
  // Verify state matches
  const storedState = sessionStorage.getItem(PKCE_STATE_KEY);
  if (state !== storedState) {
    throw new Error('Invalid state parameter');
  }

  const codeVerifier = sessionStorage.getItem(PKCE_VERIFIER_KEY);
  if (!codeVerifier) {
    throw new Error('Missing PKCE code verifier');
  }

  try {
    const command = new InitiateAuthCommand({
      AuthFlow: 'AUTHORIZATION_CODE' as AuthFlowType,
      ClientId: APP_CLIENT_ID,
      AuthParameters: {
        CODE: code,
        CODE_VERIFIER: codeVerifier,
        REDIRECT_URI: REDIRECT_URI,
      },
    });

    const response = await client.send(command);

    if (!response.AuthenticationResult) {
      throw new Error('No authentication result');
    }

    const { AccessToken, RefreshToken, IdToken } = response.AuthenticationResult;

    // Clear PKCE params
    sessionStorage.removeItem(PKCE_VERIFIER_KEY);
    sessionStorage.removeItem(PKCE_STATE_KEY);
    sessionStorage.removeItem(AUTH_NONCE_KEY);

    return {
      accessToken: AccessToken!,
      refreshToken: RefreshToken!,
      idToken: IdToken!,
    };
  } catch (error) {
    // Clear PKCE params on error
    sessionStorage.removeItem(PKCE_VERIFIER_KEY);
    sessionStorage.removeItem(PKCE_STATE_KEY);
    sessionStorage.removeItem(AUTH_NONCE_KEY);
    throw error;
  }
}

// Refresh access token using refresh token
export async function refreshAccessToken(refreshToken: string): Promise<{
  accessToken: string;
  refreshToken: string;
  idToken: string;
}> {
  const command = new InitiateAuthCommand({
    AuthFlow: 'REFRESH_TOKEN_AUTH',
    ClientId: APP_CLIENT_ID,
    AuthParameters: {
      REFRESH_TOKEN: refreshToken,
    },
  });

  const response = await client.send(command);

  if (!response.AuthenticationResult) {
    throw new Error('No authentication result from refresh');
  }

  return {
    accessToken: response.AuthenticationResult.AccessToken!,
    refreshToken: response.AuthenticationResult.RefreshToken || refreshToken,
    idToken: response.AuthenticationResult.IdToken!,
  };
}

// Get current user info using access token
export async function getCurrentUser(accessToken: string) {
  const command = new GetUserCommand({ AccessToken: accessToken });
  return client.send(command);
}

// Global sign out
export async function globalSignOut(accessToken: string) {
  const command = new GlobalSignOutCommand({ AccessToken: accessToken });
  return client.send(command);
}

// Confirm sign up (email verification)
export async function confirmSignUp(email: string, code: string) {
  const command = new ConfirmSignUpCommand({
    ClientId: APP_CLIENT_ID,
    Username: email,
    ConfirmationCode: code,
  });
  return client.send(command);
}

// Resend confirmation code
export async function resendConfirmationCode(email: string) {
  const command = new ResendConfirmationCodeCommand({
    ClientId: APP_CLIENT_ID,
    Username: email,
  });
  return client.send(command);
}

// Forgot password
export async function forgotPassword(email: string) {
  const command = new ForgotPasswordCommand({
    ClientId: APP_CLIENT_ID,
    Username: email,
  });
  return client.send(command);
}

// Confirm forgot password
export async function confirmForgotPassword(email: string, code: string, newPassword: string) {
  const command = new ConfirmForgotPasswordCommand({
    ClientId: APP_CLIENT_ID,
    Username: email,
    ConfirmationCode: code,
    Password: newPassword,
  });
  return client.send(command);
}

// Change password (authenticated user)
export async function changePassword(accessToken: string, oldPassword: string, newPassword: string) {
  const command = new ChangePasswordCommand({
    AccessToken: accessToken,
    PreviousPassword: oldPassword,
    ProposedPassword: newPassword,
  });
  return client.send(command);
}

// Update user attributes
export async function updateUserAttributes(accessToken: string, attributes: Record<string, string>) {
  const command = new UpdateUserAttributesCommand({
    AccessToken: accessToken,
    UserAttributes: Object.entries(attributes).map(([Name, Value]) => ({ Name, Value })),
  });
  return client.send(command);
}

// Validate if we're in a callback
export function isAuthCallback(): boolean {
  const params = new URLSearchParams(window.location.search);
  return params.has('code') || params.has('error');
}

// Parse callback URL
export function parseAuthCallback(): { code?: string; error?: string; errorDescription?: string; state?: string } {
  const params = new URLSearchParams(window.location.search);
  return {
    code: params.get('code') || undefined,
    error: params.get('error') || undefined,
    errorDescription: params.get('error_description') || undefined,
    state: params.get('state') || undefined,
  };
}
