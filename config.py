"""Application configuration constants for TaskFlow."""

from pathlib import Path

APP_TITLE: str = "TaskFlow"
APP_SUBTITLE: str = "A clean, beginner-friendly To-Do List app built with Python & Streamlit."
APP_ICON: str = "✅"

BASE_DIR: Path = Path(__file__).resolve().parent
DATA_DIR: Path = BASE_DIR / "data"
TASKS_FILE: Path = DATA_DIR / "tasks.json"

MAX_TASK_TITLE_LENGTH: int = 200
VALID_FILTERS: tuple[str, ...] = ("All", "Pending", "Completed")
DEFAULT_OWNER_ID: str = "shared"

