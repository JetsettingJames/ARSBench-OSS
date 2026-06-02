"""Task tracker for managing running benchmark tasks."""

from uuid import UUID
from typing import Dict, Optional
import asyncio

# Global task tracker
_running_tasks: Dict[UUID, asyncio.Task] = {}


def register_task(run_id: UUID, task: asyncio.Task) -> None:
    """Register a running task."""
    _running_tasks[run_id] = task


def unregister_task(run_id: UUID) -> None:
    """Unregister a task when it completes."""
    _running_tasks.pop(run_id, None)


def get_task(run_id: UUID) -> Optional[asyncio.Task]:
    """Get a running task by run_id."""
    return _running_tasks.get(run_id)


def cancel_task(run_id: UUID) -> bool:
    """
    Cancel a running task.
    
    Returns True if task was found and cancelled, False otherwise.
    """
    task = _running_tasks.get(run_id)
    if task and not task.done():
        task.cancel()
        return True
    return False


def list_running_tasks() -> list[UUID]:
    """List all run IDs with running tasks."""
    return [run_id for run_id, task in _running_tasks.items() if not task.done()]
