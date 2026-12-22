"""Automated unit tests for task_manager.py (mapped to TC01–TC10)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from uuid import UUID

import pytest

from config import MAX_TASK_TITLE_LENGTH
from storage import StorageError
from task_manager import (
    add_task,
    delete_task,
    filter_tasks,
    get_all_tasks,
    get_task_by_id,
    get_task_counts,
    set_task_status,
    toggle_task_status,
)


def test_tc01_add_valid_task(tmp_path: Path) -> None:
    """TC01: Adding a valid task trims whitespace and sets UUID, timestamp, status."""
    tasks_file = tmp_path / "tasks.json"

    created = add_task("  Complete Phase 5 tests  ", tasks_file)

    assert created["title"] == "Complete Phase 5 tests"
    assert created["completed"] is False
    # Valid UUID4 string
    assert UUID(created["id"]).version == 4
    # Valid timezone-aware ISO 8601 timestamp
    parsed_dt = datetime.fromisoformat(created["created_at"])
    assert parsed_dt.tzinfo is not None
    # Persisted to disk
    assert get_all_tasks(tasks_file) == [created]


def test_add_task_assigns_unique_ids(tmp_path: Path) -> None:
    """Every created task receives a distinct unique ID."""
    tasks_file = tmp_path / "tasks.json"

    first = add_task("Task A", tasks_file)
    second = add_task("Task B", tasks_file)

    assert first["id"] != second["id"]


@pytest.mark.parametrize("bad_title", ["", "   ", "\t\n"])
def test_tc02_reject_empty_or_whitespace_task(
    tmp_path: Path, bad_title: str
) -> None:
    """TC02: Empty or whitespace-only tasks are rejected and never saved."""
    tasks_file = tmp_path / "tasks.json"

    with pytest.raises(ValueError, match="cannot be empty"):
        add_task(bad_title, tasks_file)

    assert not tasks_file.exists()


def test_tc02_reject_non_string_and_overlong_title(tmp_path: Path) -> None:
    """TC02 edge cases: Non-string and overly long titles are rejected."""
    tasks_file = tmp_path / "tasks.json"

    with pytest.raises(ValueError, match="must be text"):
        add_task(12345, tasks_file)  # type: ignore[arg-type]

    too_long = "a" * (MAX_TASK_TITLE_LENGTH + 1)
    with pytest.raises(ValueError, match=str(MAX_TASK_TITLE_LENGTH)):
        add_task(too_long, tasks_file)


def test_tc03_view_all_tasks(tmp_path: Path) -> None:
    """TC03: get_all_tasks returns every added task in order."""
    tasks_file = tmp_path / "tasks.json"
    t1 = add_task("First", tasks_file)
    t2 = add_task("Second", tasks_file)

    tasks = get_all_tasks(tasks_file)

    assert len(tasks) == 2
    assert tasks[0]["id"] == t1["id"]
    assert tasks[1]["id"] == t2["id"]


def test_tc04_complete_task(tmp_path: Path) -> None:
    """TC04: Marking a pending task as completed updates stored status to True."""
    tasks_file = tmp_path / "tasks.json"
    created = add_task("Ship MVP", tasks_file)

    updated = toggle_task_status(created["id"], tasks_file)

    assert updated is not None
    assert updated["completed"] is True
    assert get_task_by_id(created["id"], tasks_file)["completed"] is True  # type: ignore[index]


def test_tc05_undo_completion(tmp_path: Path) -> None:
    """TC05: Completed tasks can be switched back to pending."""
    tasks_file = tmp_path / "tasks.json"
    created = add_task("Review PR", tasks_file)
    set_task_status(created["id"], True, tasks_file)

    reopened = toggle_task_status(created["id"], tasks_file)

    assert reopened is not None
    assert reopened["completed"] is False
    assert get_task_by_id(created["id"], tasks_file)["completed"] is False  # type: ignore[index]


def test_tc06_delete_task(tmp_path: Path) -> None:
    """TC06: Deleting a task removes only the targeted task."""
    tasks_file = tmp_path / "tasks.json"
    keep = add_task("Keep me", tasks_file)
    remove = add_task("Delete me", tasks_file)

    deleted = delete_task(remove["id"], tasks_file)

    assert deleted is True
    remaining = get_all_tasks(tasks_file)
    assert [task["id"] for task in remaining] == [keep["id"]]


@pytest.mark.parametrize("bad_id", ["nonexistent-id", "", "   "])
def test_tc07_invalid_or_nonexistent_task_id(
    tmp_path: Path, bad_id: str
) -> None:
    """TC07: Unknown or blank task IDs are handled safely without exceptions."""
    tasks_file = tmp_path / "tasks.json"
    add_task("Existing task", tasks_file)

    assert get_task_by_id(bad_id, tasks_file) is None
    assert set_task_status(bad_id, True, tasks_file) is None
    assert toggle_task_status(bad_id, tasks_file) is None
    assert delete_task(bad_id, tasks_file) is False
    assert len(get_all_tasks(tasks_file)) == 1


def test_tc08_tc09_save_and_reload_after_restart(tmp_path: Path) -> None:
    """TC08/TC09: Tasks and status updates persist when reloaded from JSON."""
    tasks_file = tmp_path / "tasks.json"
    t1 = add_task("Task one", tasks_file)
    t2 = add_task("Task two", tasks_file)
    set_task_status(t1["id"], True, tasks_file)

    reloaded = get_all_tasks(tasks_file)

    assert len(reloaded) == 2
    by_id = {task["id"]: task for task in reloaded}
    assert by_id[t1["id"]]["completed"] is True
    assert by_id[t2["id"]]["completed"] is False


def test_tc10_corrupted_json_propagates_storage_error(tmp_path: Path) -> None:
    """TC10: Backend operations surface StorageError cleanly on corrupted JSON."""
    tasks_file = tmp_path / "tasks.json"
    tasks_file.write_text("not valid json", encoding="utf-8")

    with pytest.raises(StorageError):
        get_all_tasks(tasks_file)


def test_filter_tasks_and_invalid_filter() -> None:
    """Filtering returns the expected subsets and rejects unknown filters."""
    tasks = [
        {"id": "1", "title": "Pending task", "completed": False},
        {"id": "2", "title": "Completed task", "completed": True},
    ]

    assert len(filter_tasks(tasks, "All")) == 2
    assert [t["id"] for t in filter_tasks(tasks, "Pending")] == ["1"]
    assert [t["id"] for t in filter_tasks(tasks, "Completed")] == ["2"]

    with pytest.raises(ValueError, match="Unsupported filter"):
        filter_tasks(tasks, "Archived")


def test_get_task_counts() -> None:
    """Counters report accurate total, pending, and completed values."""
    assert get_task_counts([]) == {"total": 0, "pending": 0, "completed": 0}

    tasks = [
        {"id": "1", "completed": False},
        {"id": "2", "completed": True},
        {"id": "3", "completed": False},
    ]
    assert get_task_counts(tasks) == {"total": 3, "pending": 2, "completed": 1}
