"""Environment-based configuration with validated settings."""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Blanket Run API"
    app_env: Annotated[
        Literal["development", "staging", "production"], Field(description="Deployment environment")
    ] = "development"
    api_v1_prefix: str = "/api/v1"
    log_level: Annotated[
        Literal["DEBUG", "INFO", "WARNING", "ERROR"], Field(description="Logging level")
    ] = "INFO"

    # Database (required in production)
    database_url: Annotated[str, Field(description="PostgreSQL async connection URL")] = (
        "postgresql+asyncpg://blanket:Abhinav%401210@localhost:5432/blanket_run"
    )

    # Frontend
    frontend_origin: Annotated[str, Field(description="Frontend origin for CORS")] = (
        "http://localhost:5173"
    )

    # Auth
    auth_provider: Annotated[
        Literal["cognito", "local"], Field(description="Authentication provider mode")
    ] = "local"

    # AWS (optional for local dev, required for production)
    aws_region: Annotated[str | None, Field(description="AWS region for services")] = None
    aws_access_key_id: Annotated[str | None, Field(description="AWS access key ID")] = None
    aws_secret_access_key: Annotated[str | None, Field(description="AWS secret access key")] = None
    s3_bucket_name: Annotated[str | None, Field(description="S3 bucket for object storage")] = None
    cognito_user_pool_id: Annotated[str | None, Field(description="Cognito user pool ID")] = None
    cognito_client_id: Annotated[str | None, Field(description="Cognito app client ID")] = None

    # Security
    secret_key: Annotated[str | None, Field(description="Secret key for JWT/signing")] = None

    @field_validator("database_url", mode="before")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        """Ensure database URL uses asyncpg driver."""
        if v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        if v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql+asyncpg://", 1)
        return v

    @field_validator("aws_region", mode="before")
    @classmethod
    def validate_aws_region(cls, v: str | None) -> str | None:
        """Validate AWS region format if provided."""
        if v is not None and not v.strip():
            return None
        return v

    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.app_env.lower() == "production"

    @property
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.app_env.lower() == "development"

    def validate_production_config(self) -> None:
        """Validate that all required production configuration is present.

        Raises:
            ValueError: If required production configuration is missing.
        """
        if not self.is_production:
            return

        missing = []
        if not self.aws_region:
            missing.append("AWS_REGION")
        if not self.aws_access_key_id:
            missing.append("AWS_ACCESS_KEY_ID")
        if not self.aws_secret_access_key:
            missing.append("AWS_SECRET_ACCESS_KEY")
        if not self.s3_bucket_name:
            missing.append("S3_BUCKET_NAME")
        if not self.cognito_user_pool_id:
            missing.append("COGNITO_USER_POOL_ID")
        if not self.cognito_client_id:
            missing.append("COGNITO_CLIENT_ID")
        if not self.secret_key:
            missing.append("SECRET_KEY")

        if missing:
            raise ValueError(
                f"Production configuration missing required environment variables: {', '.join(missing)}. "
                "Set these or run with APP_ENV=development for local development."
            )


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
