"""Transaction management utilities for consistent snapshot reads."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import SessionFactory


@asynccontextmanager
async def repeatable_read_transaction(
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> AsyncGenerator[AsyncSession, None]:
    """
    Context manager for a REPEATABLE READ transaction.

    This ensures consistent snapshot reads by using PostgreSQL's
    REPEATABLE READ isolation level. The transaction is committed
    after the snapshot is captured, releasing all locks before
    the solver executes.

    Usage:
        async with repeatable_read_transaction() as session:
            inventory = await repo.get_inventory(session, org_id)
            requests = await repo.get_requests(session, org_id)
            # Both reads see a consistent database snapshot
    """
    factory = session_factory or SessionFactory
    async with factory() as session:
        # Set REPEATABLE READ isolation level before any queries
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def run_in_repeatable_read(
    session_factory: async_sessionmaker[AsyncSession] | None,
    callback,
    *args,
    **kwargs,
):
    """
    Execute a callback within a REPEATABLE READ transaction.

    This is a convenience wrapper that handles the transaction lifecycle.

    Args:
        session_factory: Session factory (defaults to SessionFactory)
        callback: Async callable(session, *args, **kwargs) -> result
        *args, **kwargs: Arguments passed to callback

    Returns:
        Result from callback

    Raises:
        Any exception raised by callback (transaction is rolled back)
    """
    factory = session_factory or SessionFactory
    async with factory() as session:
        from sqlalchemy import text
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
        try:
            result = await callback(session, *args, **kwargs)
            await session.commit()
            return result
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
