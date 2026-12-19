from typing import Any

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError
from app.core.logging import get_logger

logger = get_logger(__name__)


class LocalDevAuth:
    def __init__(self) -> None:
        self._settings = get_settings()

    def verify_token(self, token: str) -> dict[str, Any]:
        if not self._settings.is_local:
            raise AuthenticationError('Local authentication is not enabled in this environment')

        # In local dev, accept a simple token format:  dev:<sub> or just use the configured dev user
        if token.startswith('dev:'):
            sub = token[4:]
        elif token == 'dev' or token == 'local':
            sub = self._settings.LOCAL_DEV_USER_SUB
        else:
            # Try to parse as a simple user identifier
            sub = token

        logger.info('local_dev_auth_verified', sub=sub)
        return {
            'sub': sub,
            'email': self._settings.LOCAL_DEV_USER_EMAIL,
            'name': self._settings.LOCAL_DEV_USER_NAME,
            'token_use': 'access',
            'cognito:groups': self._settings.LOCAL_DEV_ROLES.split(','),
        }


local_dev_auth = LocalDevAuth()
