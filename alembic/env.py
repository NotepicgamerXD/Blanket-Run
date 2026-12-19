import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from sqlalchemy.ext.asyncio import AsyncEngine

from alembic import context

# Add the app directory to the path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import get_settings
from app.core.database import Base

# Import all models to ensure they are registered
from app.auth.models import Location, Membership, Organization, User  # noqa: F401
from app.common.models import Item, ItemCategory, Unit  # noqa: F401
from app.donations.models import Donation, DonationItem  # noqa: F401
from app.inventory.models import InventoryBatch, InventoryMovement  # noqa: F401
from app.requests.models import ShelterRequest, RequestItem  # noqa: F401
from app.storage.models import StoredFile  # noqa: F401

config = context.config

# Override sqlalchemy.url from settings
settings = get_settings()
config.set_main_option('sqlalchemy.url', settings.DATABASE_URL)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option('sqlalchemy.url')
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=False,  # asyncpg doesn't support literal_binds in offline mode
        dialect_opts={'paramstyle': 'named'},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = AsyncEngine(
        engine_from_config(
            config.get_section(config.config_ini_section, {}),
            prefix='sqlalchemy.',
            poolclass=pool.NullPool,
            future=True,
        )
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


# Check if we're in offline mode via command line or context
if context.is_offline_mode() or os.environ.get('ALEMBIC_OFFLINE') == 'true':
    run_migrations_offline()
else:
    import asyncio
    asyncio.run(run_migrations_online())