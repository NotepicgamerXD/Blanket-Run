import time
from typing import Any

import httpx
from jose import jwt, JWTError
from jose.exceptions import JWKError

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ValidationError
from app.core.logging import get_logger

logger = get_logger(__name__)


class CognitoJWTVerifier:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._jwks_cache: dict[str, Any] | None = None
        self._jwks_fetched_at: float = 0
        self._jwks_cache_ttl = 3600  # 1 hour

    @property
    def jwks_url(self) -> str:
        return f'{self._settings.COGNITO_ISSUER}/.well-known/jwks.json'

    async def _fetch_jwks(self) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(self.jwks_url)
            response.raise_for_status()
            return response.json()

    async def get_jwks(self) -> dict[str, Any]:
        now = time.time()
        if self._jwks_cache is None or (now - self._jwks_fetched_at) > self._jwks_cache_ttl:
            self._jwks_cache = await self._fetch_jwks()
            self._jwks_fetched_at = now
        return self._jwks_cache

    def _get_signing_key(self, jwks: dict[str, Any], kid: str) -> dict[str, Any]:
        for key in jwks.get('keys', []):
            if key.get('kid') == kid:
                return key
        raise ValidationError(f'Unable to find signing key with kid: {kid}')

    async def verify_token(self, token: str) -> dict[str, Any]:
        try:
            # Get unverified header to extract kid
            unverified_header = jwt.get_unverified_header(token)
            kid = unverified_header.get('kid')
            if not kid:
                raise ValidationError('Token missing kid in header')

            # Get JWKS and signing key
            jwks = await self.get_jwks()
            signing_key = self._get_signing_key(jwks, kid)

            # Verify and decode token
            payload = jwt.decode(
                token,
                signing_key,
                algorithms=['RS256'],
                audience=self._settings.COGNITO_APP_CLIENT_ID,
                issuer=self._settings.COGNITO_ISSUER,
                options={
                    'verify_signature': True,
                    'verify_aud': True,
                    'verify_iss': True,
                    'verify_exp': True,
                    'verify_iat': True,
                },
            )

            # Verify token_use is 'access' or 'id'
            token_use = payload.get('token_use')
            if token_use not in ('access', 'id'):
                raise ValidationError(f'Invalid token_use: {token_use}')

            logger.info('cognito_token_verified', sub=payload.get('sub'), token_use=token_use)
            return payload

        except JWTError as e:
            logger.warning('cognito_token_verification_failed', error=str(e))
            raise AuthenticationError(f'Invalid token: {str(e)}')
        except JWKError as e:
            logger.warning('cognito_jwk_error', error=str(e))
            raise AuthenticationError(f'Key error: {str(e)}')
        except httpx.HTTPError as e:
            logger.error('cognito_jwks_fetch_failed', error=str(e))
            raise AuthenticationError('Unable to fetch signing keys')


cognito_verifier = CognitoJWTVerifier()
