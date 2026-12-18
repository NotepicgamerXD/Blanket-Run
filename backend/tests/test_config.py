"""Configuration validation tests."""

import os
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings


class TestSettings:
    """Tests for application settings."""

    def test_default_settings(self) -> None:
        """Test default settings values."""
        with patch.dict(os.environ, {}, clear=True):
            s = Settings()
            assert s.app_name == "Blanket Run API"
            assert s.app_env == "development"
            assert s.api_v1_prefix == "/api/v1"
            assert s.log_level == "INFO"
            assert "postgresql+asyncpg://" in s.database_url
            assert s.frontend_origin == "http://localhost:5173"

    def test_database_url_normalization(self) -> None:
        """Test database URL driver normalization."""
        with patch.dict(
            os.environ, {"DATABASE_URL": "postgresql://user:pass@localhost/db"}, clear=True
        ):
            s = Settings()
            assert s.database_url.startswith("postgresql+asyncpg://")

    def test_postgres_url_normalization(self) -> None:
        """Test postgres:// URL normalization."""
        with patch.dict(
            os.environ, {"DATABASE_URL": "postgres://user:pass@localhost/db"}, clear=True
        ):
            s = Settings()
            assert s.database_url.startswith("postgresql+asyncpg://")

    def test_production_detection(self) -> None:
        """Test production environment detection."""
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=True):
            s = Settings()
            assert s.is_production is True
            assert s.is_development is False

    def test_development_detection(self) -> None:
        """Test development environment detection."""
        with patch.dict(os.environ, {"APP_ENV": "development"}, clear=True):
            s = Settings()
            assert s.is_production is False
            assert s.is_development is True

    def test_staging_detection(self) -> None:
        """Test staging environment detection."""
        with patch.dict(os.environ, {"APP_ENV": "staging"}, clear=True):
            s = Settings()
            assert s.is_production is False
            assert s.is_development is False

    def test_invalid_log_level(self) -> None:
        """Test invalid log level raises validation error."""
        with patch.dict(os.environ, {"LOG_LEVEL": "INVALID"}, clear=True):
            with pytest.raises(ValidationError):
                Settings()

    def test_invalid_app_env(self) -> None:
        """Test invalid app_env raises validation error."""
        with patch.dict(os.environ, {"APP_ENV": "invalid"}, clear=True):
            with pytest.raises(ValidationError):
                Settings()

    def test_production_config_validation_missing_aws(self) -> None:
        """Test production config validation fails without AWS config."""
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=True):
            s = Settings()
            with pytest.raises(ValueError, match="AWS_REGION"):
                s.validate_production_config()

    def test_production_config_validation_complete(self) -> None:
        """Test production config validation passes with all required config."""
        env = {
            "APP_ENV": "production",
            "AWS_REGION": "us-east-1",
            "AWS_ACCESS_KEY_ID": "test-key",
            "AWS_SECRET_ACCESS_KEY": "test-secret",
            "S3_BUCKET_NAME": "test-bucket",
            "COGNITO_USER_POOL_ID": "us-east-1_test",
            "COGNITO_CLIENT_ID": "test-client",
            "SECRET_KEY": "test-secret-key-min-32-chars-long",
        }
        with patch.dict(os.environ, env, clear=True):
            s = Settings()
            s.validate_production_config()  # Should not raise

    def test_development_config_validation_passes(self) -> None:
        """Test development config validation passes without AWS config."""
        with patch.dict(os.environ, {"APP_ENV": "development"}, clear=True):
            s = Settings()
            s.validate_production_config()  # Should not raise in development

    def test_settings_caching(self) -> None:
        """Test settings are cached via lru_cache."""
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2
