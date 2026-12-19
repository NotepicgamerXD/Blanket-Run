import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from app.core.config import settings

# Import all model bases for migration
from app.auth.models import Base as AuthBase
from app.common.models import Base as CommonBase
from app.inventory.models import Base as InventoryBase
from app.requests.models import Base as RequestsBase
from app.donations.models import Base as DonationsBase
from app.storage.models import Base as StorageBase
from app.optimization.persistence.models import Base as OptimizationBase
from app.allocations.models import Base as AllocationsBase
from app.volunteers.models import Base as VolunteersBase
from app.deliveries.models import Base as DeliveriesBase

# Combine all metadata
from sqlalchemy import MetaData
target_metadata = MetaData()

for base in [
    AuthBase,
    CommonBase,
    InventoryBase,
    RequestsBase,
    DonationsBase,
    StorageBase,
    OptimizationBase,
    AllocationsBase,
    VolunteersBase,
    DeliveriesBase,
]:
    for table in base.metadata.tables.values():
        table.to_metadata(target_metadata)

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))
if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url, target_metadata=target_metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())