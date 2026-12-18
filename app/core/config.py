from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        case_sensitive=False,
        extra='ignore',
    )

    # Application
    APP_ENV: Literal['local', 'development', 'staging', 'production'] = 'local'
    APP_NAME: str = 'Blanket Run'
    API_V1_PREFIX: str = '/api/v1'
    FRONTEND_ORIGIN: str = 'http://localhost:5173'

    # Database
    DATABASE_URL: str = 'postgresql+asyncpg://blanket:blanket@localhost:5432/blanket_run'
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10

    # Authentication
    AUTH_PROVIDER: Literal['local', 'cognito'] = 'local'
    COGNITO_REGION: str = ''
    COGNITO_USER_POOL_ID: str = ''
    COGNITO_APP_CLIENT_ID: str = ''
    COGNITO_ISSUER: str = ''

    # Local dev auth (only used when AUTH_PROVIDER=local)
    LOCAL_DEV_USER_SUB: str = 'dev-user-sub'
    LOCAL_DEV_USER_EMAIL: str = 'dev@local.test'
    LOCAL_DEV_USER_NAME: str = 'Local Dev User'
    LOCAL_DEV_ORG_ID: str = ''
    LOCAL_DEV_ROLES: str = 'admin,operator,coordinator,volunteer'

    # File Storage
    STORAGE_PROVIDER: Literal['local', 's3'] = 'local'
    AWS_REGION: str = ''
    S3_BUCKET_NAME: str = ''
    S3_UPLOAD_URL_TTL_SECONDS: int = 300
    S3_DOWNLOAD_URL_TTL_SECONDS: int = 300
    LOCAL_STORAGE_PATH: str = './storage'

    # AWS Secrets Manager
    AWS_SECRETS_MANAGER_SECRET_ID: str = ''

    # Logging
    LOG_LEVEL: str = 'INFO'

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == 'production'

    @property
    def is_local(self) -> bool:
        return self.APP_ENV == 'local'

    def validate_production_config(self) -> None:
        if self.is_production:
            if self.AUTH_PROVIDER != 'cognito':
                raise ValueError('Production requires AUTH_PROVIDER=cognito')
            if self.STORAGE_PROVIDER != 's3':
                raise ValueError('Production requires STORAGE_PROVIDER=s3')
            if not self.COGNITO_USER_POOL_ID:
                raise ValueError('Production requires COGNITO_USER_POOL_ID')
            if not self.COGNITO_APP_CLIENT_ID:
                raise ValueError('Production requires COGNITO_APP_CLIENT_ID')
            if not self.COGNITO_ISSUER:
                raise ValueError('Production requires COGNITO_ISSUER')
            if not self.S3_BUCKET_NAME:
                raise ValueError('Production requires S3_BUCKET_NAME')
            if not self.AWS_REGION:
                raise ValueError('Production requires AWS_REGION')


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.is_production:
        settings.validate_production_config()
    return settings