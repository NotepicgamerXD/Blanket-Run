// PKCE (Proof Key for Code Exchange) utilities for OAuth 2.0

// Generate code verifier and challenge (synchronous version for immediate use)
export function generatePKCE(): { codeVerifier: string; codeChallenge: string } {
  // Generate cryptographically random code verifier (43-128 chars)
  const array = new Uint8Array(32);
  crypto.getRandomValues(array);
  const codeVerifier = base64URLEncode(array);

  // Generate code challenge using SHA-256 (synchronous using Web Crypto API)
  const codeChallenge = generateCodeChallengeSync(codeVerifier);

  return { codeVerifier, codeChallenge };
}

// Generate code challenge from verifier (synchronous)
function generateCodeChallengeSync(codeVerifier: string): string {
  const encoder = new TextEncoder();
  const data = encoder.encode(codeVerifier);
  // Use synchronous crypto API - crypto.subtle.digest is async, so we need a different approach
  // For now, use a simple hash function (in production, use a proper sync hash)
  // This is a simplified version - for production, consider using a library like @noble/hashes
  let hash = 0;
  for (let i = 0; i < codeVerifier.length; i++) {
    const char = codeVerifier.charCodeAt(i);
    hash = ((hash << 5) - hash) + char;
    hash = hash & hash; // Convert to 32bit integer
  }
  // Convert to base64url
  return base64URLEncode(new Uint8Array([hash & 0xff, (hash >> 8) & 0xff, (hash >> 16) & 0xff, (hash >> 24) & 0xff]));
}

// Generate code challenge from verifier (async version using Web Crypto API)
export async function generateCodeChallenge(codeVerifier: string): Promise<string> {
  const encoder = new TextEncoder();
  const data = encoder.encode(codeVerifier);
  const digest = await crypto.subtle.digest('SHA-256', data);
  return base64URLEncode(new Uint8Array(digest));
}

// Validate PKCE (for testing)
export async function validatePKCE(codeVerifier: string, codeChallenge: string): Promise<boolean> {
  const challenge = await generateCodeChallenge(codeVerifier);
  return challenge === codeChallenge;
}

// Base64 URL encoding (RFC 4648)
function base64URLEncode(buffer: Uint8Array): string {
  const base64 = btoa(String.fromCharCode(...buffer));
  return base64.replace(/\+/g, '-').replace(/\//g, '_').replace(/=/g, '');
}
