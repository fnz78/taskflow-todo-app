"""JSON persistence layer for TaskFlow.

Handles safely reading from and writing to the JSON task store,
including missing-file initialization, corrupted-file protection,
and atomic writes.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from config import TASKS_FILE


class StorageError(Exception):
    """Raised when task data cannot be loaded from or saved to JSON storage."""


def ensure_storage_file(file_path: Path = TASKS_FILE) -> None:
    """Create the storage directory and initialize an empty JSON list if missing.

    Args:
        file_path: Path to the JSON file used to store tasks.

    Raises:
        StorageError: If the directory or file cannot be created.
    """
    try:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        if not file_path.exists():
            file_path.write_text("[]\n", encoding="utf-8")
    except OSError as exc:
        raise StorageError(
            f"Unable to initialize storage file '{file_path}': {exc}"
        ) from exc


def load_tasks(file_path: Path = TASKS_FILE) -> list[dict[str, Any]]:
    """Load all tasks from the JSON storage file.

    Creates an empty storage file if it does not exist yet. Corrupted or
    unexpected JSON content raises ``StorageError`` without overwriting
    the file so data can be inspected or recovered manually.

    Args:
        file_path: Path to the JSON file used to store tasks.

    Returns:
        A list of task dictionaries.

    Raises:
        StorageError: If the file cannot be read, contains invalid JSON,
            or does not contain a JSON list of task objects.
    """
    ensure_storage_file(file_path)

    try:
        # utf-8-sig safely handles accidental UTF-8 BOMs written on Windows
        raw_content = file_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise StorageError(
            f"Failed to read tasks from '{file_path}': {exc}"
        ) from exc

    try:
        data = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        raise StorageError(
            f"Tasks file '{file_path}' contains corrupted JSON (line {exc.lineno}, column {exc.colno})."
        ) from exc

    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise StorageError(
            f"Tasks file '{file_path}' has an invalid format: expected a JSON list of task objects."
        )

    return data


def save_tasks(tasks: list[dict[str, Any]], file_path: Path = TASKS_FILE) -> None:
    """Persist the list of tasks to the JSON storage file atomically.

    Writes to a temporary file in the same directory and replaces the target
    file only after the write completes, preventing half-written files on crash.

    Args:
        tasks: List of task dictionaries to save.
        file_path: Path to the JSON file used to store tasks.

    Raises:
        StorageError: If ``tasks`` is not a list or cannot be written as JSON.
    """
    if not isinstance(tasks, list):
        raise StorageError("Cannot save tasks: expected a list of task dictionaries.")

    temp_path: Path | None = None
    try:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(tasks, indent=2, ensure_ascii=False) + "\n"

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=file_path.parent,
            prefix=f".{file_path.stem}_",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_file.write(serialized)
            temp_file.flush()
            os.fsync(temp_file.fileno())
            temp_path = Path(temp_file.name)

        temp_path.replace(file_path)
    except (OSError, TypeError, ValueError) as exc:
        if temp_path is not None and temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
        raise StorageError(
            f"Failed to save tasks to '{file_path}': {exc}"
        ) from exc
