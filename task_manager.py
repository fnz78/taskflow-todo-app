"""Business logic and CRUD operations for TaskFlow.

This module intentionally has zero Streamlit imports so it can be reused
by any interface (web UI, CLI, API) and tested independently with pytest.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from config import MAX_TASK_TITLE_LENGTH, TASKS_FILE, VALID_FILTERS
from storage import load_tasks, save_tasks


def validate_task_title(title: str) -> str:
    """Validate and normalize a task title.

    Args:
        title: Raw task title supplied by the user.

    Returns:
        The trimmed task title.

    Raises:
        ValueError: If the title is not a string, is empty/whitespace-only,
            or exceeds ``MAX_TASK_TITLE_LENGTH``.
    """
    if not isinstance(title, str):
        raise ValueError("Task title must be text.")

    cleaned = title.strip()
    if not cleaned:
        raise ValueError("Task title cannot be empty.")

    if len(cleaned) > MAX_TASK_TITLE_LENGTH:
        raise ValueError(
            f"Task title must be {MAX_TASK_TITLE_LENGTH} characters or fewer "
            f"(got {len(cleaned)})."
        )

    return cleaned


def get_all_tasks(file_path: Path = TASKS_FILE) -> list[dict[str, Any]]:
    """Retrieve all tasks from storage.

    Args:
        file_path: Path to the JSON storage file.

    Returns:
        List of all stored task dictionaries.
    """
    return load_tasks(file_path)


def add_task(title: str, file_path: Path = TASKS_FILE) -> dict[str, Any]:
    """Create a new pending task and persist it to storage.

    Args:
        title: Raw task title supplied by the user.
        file_path: Path to the JSON storage file.

    Returns:
        The newly created task dictionary.

    Raises:
        ValueError: If ``title`` fails validation.
        StorageError: If reading or writing storage fails.
    """
    cleaned_title = validate_task_title(title)
    tasks = load_tasks(file_path)

    new_task: dict[str, Any] = {
        "id": str(uuid4()),
        "title": cleaned_title,
        "completed": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    tasks.append(new_task)
    save_tasks(tasks, file_path)
    return new_task


def get_task_by_id(
    task_id: str, file_path: Path = TASKS_FILE
) -> dict[str, Any] | None:
    """Find a single task by its unique ID.

    Args:
        task_id: Unique task identifier string.
        file_path: Path to the JSON storage file.

    Returns:
        The matching task dictionary, or ``None`` if not found.
    """
    if not isinstance(task_id, str) or not task_id.strip():
        return None

    for task in load_tasks(file_path):
        if task.get("id") == task_id:
            return task
    return None


def set_task_status(
    task_id: str, completed: bool, file_path: Path = TASKS_FILE
) -> dict[str, Any] | None:
    """Update a task's completion status explicitly.

    Args:
        task_id: Unique identifier of the task to update.
        completed: ``True`` to mark completed, ``False`` to mark pending.
        file_path: Path to the JSON storage file.

    Returns:
        The updated task dictionary, or ``None`` if no matching task exists.

    Raises:
        StorageError: If reading or writing storage fails.
    """
    if not isinstance(task_id, str) or not task_id.strip():
        return None

    tasks = load_tasks(file_path)
    for task in tasks:
        if task.get("id") == task_id:
            task["completed"] = bool(completed)
            save_tasks(tasks, file_path)
            return task
    return None


def toggle_task_status(
    task_id: str, file_path: Path = TASKS_FILE
) -> dict[str, Any] | None:
    """Toggle a task between completed and pending.

    Args:
        task_id: Unique identifier of the task to toggle.
        file_path: Path to the JSON storage file.

    Returns:
        The updated task dictionary, or ``None`` if no matching task exists.

    Raises:
        StorageError: If reading or writing storage fails.
    """
    if not isinstance(task_id, str) or not task_id.strip():
        return None

    tasks = load_tasks(file_path)
    for task in tasks:
        if task.get("id") == task_id:
            task["completed"] = not bool(task.get("completed", False))
            save_tasks(tasks, file_path)
            return task
    return None


def delete_task(task_id: str, file_path: Path = TASKS_FILE) -> bool:
    """Delete a task by its unique ID.

    Args:
        task_id: Unique identifier of the task to delete.
        file_path: Path to the JSON storage file.

    Returns:
        ``True`` if the task was found and deleted, ``False`` otherwise.

    Raises:
        StorageError: If reading or writing storage fails.
    """
    if not isinstance(task_id, str) or not task_id.strip():
        return False

    tasks = load_tasks(file_path)
    remaining = [task for task in tasks if task.get("id") != task_id]

    if len(remaining) == len(tasks):
        return False

    save_tasks(remaining, file_path)
    return True


def filter_tasks(
    tasks: list[dict[str, Any]], status_filter: str = "All"
) -> list[dict[str, Any]]:
    """Return tasks matching the selected status filter.

    Args:
        tasks: Full list of task dictionaries.
        status_filter: One of ``"All"``, ``"Pending"``, or ``"Completed"``.

    Returns:
        Filtered list of task dictionaries.

    Raises:
        ValueError: If ``status_filter`` is not supported.
    """
    if status_filter not in VALID_FILTERS:
        raise ValueError(
            f"Unsupported filter '{status_filter}'. "
            f"Expected one of: {', '.join(VALID_FILTERS)}."
        )

    if status_filter == "Pending":
        return [task for task in tasks if not task.get("completed", False)]
    if status_filter == "Completed":
        return [task for task in tasks if task.get("completed", False)]
    return list(tasks)


def get_task_counts(tasks: list[dict[str, Any]]) -> dict[str, int]:
    """Compute total, pending, and completed task counters.

    Args:
        tasks: List of task dictionaries.

    Returns:
        Dictionary with ``"total"``, ``"pending"``, and ``"completed"`` counts.
    """
    total = len(tasks)
    completed = sum(1 for task in tasks if task.get("completed", False))
    pending = total - completed
    return {
        "total": total,
        "pending": pending,
        "completed": completed,
    }
