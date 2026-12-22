"""PostgreSQL (Supabase) persistence layer for TaskFlow.

Reads connection settings from Streamlit secrets (``[supabase]`` section)
so credentials stay out of source control. Uses Supabase's IPv4 Session Pooler
(port 5432) and short-lived context-managed connections to avoid stale sockets
on Streamlit Community Cloud.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from config import DEFAULT_OWNER_ID
from storage import StorageError
from task_manager import validate_task_title

_REQUIRED_KEYS: tuple[str, ...] = ("host", "port", "dbname", "user", "password")
_PLACEHOLDER_MARKERS: tuple[str, ...] = ("YOUR-REGION", "PASTE_YOUR_DB_PASSWORD_HERE")


def _get_supabase_config() -> dict[str, Any] | None:
    """Return the ``[supabase]`` secrets dictionary if present and configured."""
    try:
        import streamlit as st

        if "supabase" not in st.secrets:
            return None
        cfg = dict(st.secrets["supabase"])
    except Exception:
        # Missing secrets.toml, non-Streamlit context, or malformed secrets file
        return None

    if not all(cfg.get(key) for key in _REQUIRED_KEYS):
        return None

    host = str(cfg["host"])
    password = str(cfg["password"])
    if any(marker in host or marker in password for marker in _PLACEHOLDER_MARKERS):
        return None

    return cfg


def is_database_configured() -> bool:
    """Return ``True`` when valid Supabase PostgreSQL secrets are available."""
    return _get_supabase_config() is not None


def _row_to_task(row: dict[str, Any]) -> dict[str, Any]:
    """Normalize a PostgreSQL row dictionary into TaskFlow's task schema."""
    created_at = row.get("created_at")
    if isinstance(created_at, datetime):
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        created_iso = created_at.isoformat()
    else:
        created_iso = str(created_at or "")

    return {
        "id": str(row["id"]),
        "title": str(row["title"]),
        "completed": bool(row["completed"]),
        "created_at": created_iso,
    }


def _open_connection(cfg: dict[str, Any] | None = None) -> Any:
    """Open a TLS-encrypted PostgreSQL connection using psycopg."""
    config = cfg if cfg is not None else _get_supabase_config()
    if config is None:
        raise StorageError(
            "Supabase database is not configured. Check .streamlit/secrets.toml "
            "or Streamlit Community Cloud Secrets."
        )

    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as exc:
        raise StorageError(
            "Missing dependency 'psycopg'. Install requirements.txt "
            "(psycopg[binary]>=3.2,<4.0)."
        ) from exc

    try:
        return psycopg.connect(
            host=str(config["host"]),
            port=int(config["port"]),
            dbname=str(config["dbname"]),
            user=str(config["user"]),
            password=str(config["password"]),
            sslmode="require",
            connect_timeout=10,
            row_factory=dict_row,
        )
    except Exception as exc:
        raise StorageError(
            f"Unable to connect to Supabase PostgreSQL ({type(exc).__name__}). "
            "Verify your Session Pooler host, port (5432), user, and password."
        ) from exc


def _validate_uuid(task_id: str) -> str | None:
    """Return canonical UUID string, or ``None`` if ``task_id`` is invalid."""
    if not isinstance(task_id, str) or not task_id.strip():
        return None
    try:
        return str(UUID(task_id.strip()))
    except ValueError:
        return None


def load_tasks_db(owner_id: str = DEFAULT_OWNER_ID) -> list[dict[str, Any]]:
    """Fetch all tasks for ``owner_id`` ordered oldest-to-newest."""
    try:
        with _open_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, title, completed, created_at
                    FROM public.tasks
                    WHERE owner_id = %s
                    ORDER BY created_at ASC
                    """,
                    (owner_id,),
                )
                return [_row_to_task(row) for row in cur.fetchall()]
    except StorageError:
        raise
    except Exception as exc:
        raise StorageError(f"Failed to load tasks from Supabase: {exc}") from exc


def add_task_db(title: str, owner_id: str = DEFAULT_OWNER_ID) -> dict[str, Any]:
    """Validate and insert a new pending task into Supabase PostgreSQL."""
    cleaned_title = validate_task_title(title)
    task_id = str(uuid4())
    created_at = datetime.now(timezone.utc)

    try:
        with _open_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public.tasks (id, owner_id, title, completed, created_at)
                    VALUES (%s, %s, %s, FALSE, %s)
                    RETURNING id, title, completed, created_at
                    """,
                    (task_id, owner_id, cleaned_title, created_at),
                )
                row = cur.fetchone()
                if row is None:
                    raise StorageError("Database did not return the created task.")
                return _row_to_task(row)
    except StorageError:
        raise
    except Exception as exc:
        raise StorageError(f"Failed to add task to Supabase: {exc}") from exc


def toggle_task_status_db(
    task_id: str, owner_id: str = DEFAULT_OWNER_ID
) -> dict[str, Any] | None:
    """Atomically toggle a task's completion status in Supabase PostgreSQL."""
    canonical_id = _validate_uuid(task_id)
    if canonical_id is None:
        return None

    try:
        with _open_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE public.tasks
                    SET completed = NOT completed
                    WHERE id = %s AND owner_id = %s
                    RETURNING id, title, completed, created_at
                    """,
                    (canonical_id, owner_id),
                )
                row = cur.fetchone()
                return _row_to_task(row) if row is not None else None
    except StorageError:
        raise
    except Exception as exc:
        raise StorageError(f"Failed to update task in Supabase: {exc}") from exc


def delete_task_db(task_id: str, owner_id: str = DEFAULT_OWNER_ID) -> bool:
    """Delete a task by ID from Supabase PostgreSQL."""
    canonical_id = _validate_uuid(task_id)
    if canonical_id is None:
        return False

    try:
        with _open_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    DELETE FROM public.tasks
                    WHERE id = %s AND owner_id = %s
                    """,
                    (canonical_id, owner_id),
                )
                return cur.rowcount > 0
    except StorageError:
        raise
    except Exception as exc:
        raise StorageError(f"Failed to delete task from Supabase: {exc}") from exc
