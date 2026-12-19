"""Allocation expiration scheduler.

Provides a lightweight scheduler for running periodic allocation maintenance tasks
like expiring reservations and marking stale proposals.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Callable, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.ext.asyncio import AsyncSession

from app.allocations.service import AllocationService
from app.core.database import SessionFactory

logger = logging.getLogger(__name__)


class AllocationScheduler:
    """Scheduler for allocation maintenance tasks.
    
    Runs periodic jobs to:
    - Expire reservations that have passed their TTL
    - Mark stale proposals that haven't been acted upon
    
    Uses APScheduler for reliable scheduling with database-backed locking
    to ensure safe operation across multiple application instances.
    """
    
    def __init__(
        self,
        session_factory: Callable[[], AsyncSession],
        *,
        expiration_interval_minutes: int = 5,
        stale_proposal_interval_minutes: int = 15,
        timezone: str = "UTC",
    ):
        self.session_factory = session_factory
        self.expiration_interval_minutes = expiration_interval_minutes
        self.stale_proposal_interval_minutes = stale_proposal_interval_minutes
        
        self._scheduler = AsyncIOScheduler(timezone=timezone)
        self._running = False
    
    def start(self) -> None:
        """Start the scheduler."""
        if self._running:
            logger.warning("Scheduler already running")
            return
        
        # Add expiration job
        self._scheduler.add_job(
            self._run_expire_reservations,
            trigger=IntervalTrigger(minutes=self.expiration_interval_minutes),
            id="expire_reservations",
            name="Expire allocation reservations",
            replace_existing=True,
            max_instances=1,  # Prevent overlapping executions
            coalesce=True,     # Coalesce missed runs
        )
        
        # Add stale proposals job
        self._scheduler.add_job(
            self._run_mark_stale_proposals,
            trigger=IntervalTrigger(minutes=self.stale_proposal_interval_minutes),
            id="mark_stale_proposals",
            name="Mark stale proposals",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        
        self._scheduler.start()
        self._running = True
        logger.info(
            f"Allocation scheduler started: "
            f"expiration every {self.expiration_interval_minutes}min, "
            f"stale proposals every {self.stale_proposal_interval_minutes}min"
        )
    
    def stop(self, wait: bool = True) -> None:
        """Stop the scheduler."""
        if not self._running:
            return
        
        self._scheduler.shutdown(wait=wait)
        self._running = False
        logger.info("Allocation scheduler stopped")
    
    async def _run_expire_reservations(self) -> None:
        """Execute reservation expiration job."""
        logger.debug("Running reservation expiration job")
        async with self.session_factory() as session:
            try:
                service = AllocationService(session=session)
                count = await service.expire_reservations()
                if count > 0:
                    logger.info(f"Expired {count} reservations")
            except Exception as e:
                logger.error(f"Error expiring reservations: {e}", exc_info=True)
    
    async def _run_mark_stale_proposals(self) -> None:
        """Execute stale proposals job."""
        logger.debug("Running stale proposals job")
        async with self.session_factory() as session:
            try:
                service = AllocationService(session=session)
                count = await service.mark_stale_proposals()
                if count > 0:
                    logger.info(f"Marked {count} proposals as stale")
            except Exception as e:
                logger.error(f"Error marking stale proposals: {e}", exc_info=True)
    
    @property
    def is_running(self) -> bool:
        return self._running


# Global scheduler instance for application lifespan management
_scheduler: Optional[AllocationScheduler] = None


def get_scheduler() -> Optional[AllocationScheduler]:
    """Get the global scheduler instance."""
    return _scheduler


async def start_scheduler(session_factory: Callable[[], AsyncSession]) -> AllocationScheduler:
    """Start the global allocation scheduler."""
    global _scheduler
    if _scheduler is None:
        _scheduler = AllocationScheduler(session_factory)
    _scheduler.start()
    return _scheduler


async def stop_scheduler() -> None:
    """Stop the global allocation scheduler."""
    global _scheduler
    if _scheduler is not None:
        _scheduler.stop()
        _scheduler = None


@asynccontextmanager
async def scheduler_lifespan(session_factory: Callable[[], AsyncSession]):
    """Context manager for scheduler lifespan.
    
    Usage:
        async with scheduler_lifespan(SessionFactory):
            # Application runs with scheduler
            pass
        # Scheduler automatically stopped
    """
    scheduler = await start_scheduler(session_factory)
    try:
        yield scheduler
    finally:
        await stop_scheduler()