"""Automated unit tests for storage.py (JSON persistence layer)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from storage import StorageError, load_tasks, save_tasks


def test_load_tasks_creates_missing_file_and_parent_dir(tmp_path: Path) -> None:
    """Missing parent folders and JSON file should initialize to an empty list."""
    tasks_file = tmp_path / "nested" / "data" / "tasks.json"
    assert not tasks_file.exists()

    tasks = load_tasks(tasks_file)

    assert tasks == []
    assert tasks_file.exists()
    assert json.loads(tasks_file.read_text(encoding="utf-8")) == []


def test_save_and_load_tasks_round_trip(tmp_path: Path) -> None:
    """TC08/TC09: Saved tasks should reload identically, including Unicode text."""
    tasks_file = tmp_path / "tasks.json"
    sample_tasks = [
        {
            "id": "task-1",
            "title": "Buy groceries 🛒",
            "completed": False,
            "created_at": "2026-12-22T12:00:00+00:00",
        },
        {
            "id": "task-2",
            "title": "Write pytest suite",
            "completed": True,
            "created_at": "2026-12-22T12:30:00+00:00",
        },
    ]

    save_tasks(sample_tasks, tasks_file)
    reloaded = load_tasks(tasks_file)

    assert reloaded == sample_tasks
    # Ensure written file has no UTF-8 BOM
    assert not tasks_file.read_bytes().startswith(b"\xef\xbb\xbf")


def test_load_tasks_handles_utf8_bom(tmp_path: Path) -> None:
    """Reading a file with a Windows UTF-8 BOM should still succeed."""
    tasks_file = tmp_path / "tasks.json"
    tasks_file.write_bytes(b"\xef\xbb\xbf[]\n")

    assert load_tasks(tasks_file) == []


def test_load_tasks_raises_on_corrupted_json_without_overwriting(
    tmp_path: Path,
) -> None:
    """TC10: Corrupted JSON raises StorageError and leaves the file untouched."""
    tasks_file = tmp_path / "tasks.json"
    corrupted_content = "{invalid json content"
    tasks_file.write_text(corrupted_content, encoding="utf-8")

    with pytest.raises(StorageError, match="corrupted JSON"):
        load_tasks(tasks_file)

    assert tasks_file.read_text(encoding="utf-8") == corrupted_content


@pytest.mark.parametrize("payload", ["{}", '"just a string"', "123", "null"])
def test_load_tasks_raises_on_non_list_json(tmp_path: Path, payload: str) -> None:
    """TC10: Valid JSON that is not a list should raise StorageError."""
    tasks_file = tmp_path / "tasks.json"
    tasks_file.write_text(payload, encoding="utf-8")

    with pytest.raises(StorageError, match="invalid format"):
        load_tasks(tasks_file)


def test_load_tasks_raises_on_list_with_non_dict_item(tmp_path: Path) -> None:
    """TC10: Lists containing non-object items should raise StorageError."""
    tasks_file = tmp_path / "tasks.json"
    tasks_file.write_text('["not a dict"]', encoding="utf-8")

    with pytest.raises(StorageError, match="invalid format"):
        load_tasks(tasks_file)


def test_save_tasks_raises_on_non_list(tmp_path: Path) -> None:
    """Passing a non-list to save_tasks should raise StorageError."""
    tasks_file = tmp_path / "tasks.json"

    with pytest.raises(StorageError, match="expected a list"):
        save_tasks({"id": "bad"}, tasks_file)  # type: ignore[arg-type]


def test_save_tasks_raises_on_unserializable_and_cleans_temp_file(
    tmp_path: Path,
) -> None:
    """Serialization failures raise StorageError and leave existing data intact."""
    tasks_file = tmp_path / "tasks.json"
    original = [{"id": "keep-me", "title": "Original", "completed": False}]
    save_tasks(original, tasks_file)

    with pytest.raises(StorageError, match="Failed to save tasks"):
        save_tasks([{"bad": object()}], tasks_file)

    assert load_tasks(tasks_file) == original
    assert list(tmp_path.glob("*.tmp")) == []
