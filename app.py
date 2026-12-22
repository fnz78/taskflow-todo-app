"""Streamlit web interface for TaskFlow – To-Do List Application.

Keeps UI rendering and session-state handling separate from business logic
(task_manager.py) and JSON persistence (storage.py).
"""

from __future__ import annotations

import html
from datetime import datetime
from typing import Any

import streamlit as st

from config import (
    APP_ICON,
    APP_SUBTITLE,
    APP_TITLE,
    MAX_TASK_TITLE_LENGTH,
    VALID_FILTERS,
)
from db_storage import (
    add_task_db,
    delete_task_db,
    is_database_configured,
    load_tasks_db,
    toggle_task_status_db,
)
from storage import StorageError
from task_manager import (
    add_task,
    delete_task,
    filter_tasks,
    get_all_tasks,
    get_task_counts,
    toggle_task_status,
)


def init_session_state() -> None:
    """Initialize Streamlit session-state keys used for UI interactions."""
    if "pending_delete_id" not in st.session_state:
        st.session_state.pending_delete_id = None
    if "status_filter" not in st.session_state:
        st.session_state.status_filter = "All"
    if "flash_message" not in st.session_state:
        st.session_state.flash_message = None


def set_flash_message(level: str, message: str) -> None:
    """Queue a one-time status message to display after the next rerun.

    Args:
        level: One of ``"success"``, ``"warning"``, or ``"error"``.
        message: Human-readable feedback text.
    """
    st.session_state.flash_message = (level, message)


def render_flash_message() -> None:
    """Display and clear any queued one-time feedback message."""
    flash = st.session_state.flash_message
    if not flash:
        return

    level, message = flash
    if level == "success":
        st.success(message, icon="✅")
    elif level == "warning":
        st.warning(message, icon="⚠️")
    else:
        st.error(message, icon="🚨")

    st.session_state.flash_message = None


def format_timestamp(iso_timestamp: str | None) -> str:
    """Format an ISO 8601 timestamp into a readable local date/time string.

    Args:
        iso_timestamp: ISO 8601 timestamp string, usually UTC.

    Returns:
        Formatted string such as ``"Dec 22, 2026 · 07:45 PM"``, or a safe
        fallback when the value is missing or malformed.
    """
    if not iso_timestamp or not isinstance(iso_timestamp, str):
        return "Unknown date"

    try:
        parsed = datetime.fromisoformat(iso_timestamp)
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone()
        return parsed.strftime("%b %d, %Y · %I:%M %p")
    except ValueError:
        return "Unknown date"


def inject_custom_css() -> None:
    """Apply clean, minimal styling for visual polish and responsiveness."""
    st.markdown(
        """
        <style>
        .block-container {
            max-width: 780px;
            padding-top: 2rem;
            padding-bottom: 3rem;
        }
        .taskflow-header {
            margin-bottom: 1.25rem;
        }
        .taskflow-title {
            font-size: 2rem;
            font-weight: 700;
            color: #0F172A;
            margin: 0;
            line-height: 1.2;
        }
        .taskflow-subtitle {
            color: #475569;
            font-size: 0.98rem;
            margin-top: 0.35rem;
        }
        .task-title {
            font-size: 1rem;
            font-weight: 500;
            color: #0F172A;
            margin: 0;
            word-break: break-word;
        }
        .task-title-done {
            font-size: 1rem;
            font-weight: 400;
            color: #64748B;
            text-decoration: line-through;
            margin: 0;
            word-break: break-word;
        }
        .task-meta {
            font-size: 0.8rem;
            color: #64748B;
            margin-top: 0.2rem;
        }
        .badge-pending {
            display: inline-block;
            padding: 0.1rem 0.5rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 600;
            background-color: #DBEAFE;
            color: #1D4ED8;
            margin-right: 0.4rem;
        }
        .badge-done {
            display: inline-block;
            padding: 0.1rem 0.5rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 600;
            background-color: #DCFCE7;
            color: #15803D;
            margin-right: 0.4rem;
        }
        .footer-note {
            text-align: center;
            color: #64748B;
            font-size: 0.8rem;
            margin-top: 2rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_add_task_form(use_db: bool) -> None:
    """Render the add-task form with input validation."""
    with st.form("add_task_form", clear_on_submit=True):
        col_input, col_button = st.columns([4, 1], vertical_alignment="bottom")
        with col_input:
            raw_title = st.text_input(
                "New task",
                placeholder="What do you need to get done?",
                max_chars=MAX_TASK_TITLE_LENGTH,
                label_visibility="collapsed",
            )
        with col_button:
            submitted = st.form_submit_button(
                "Add Task",
                type="primary",
                use_container_width=True,
            )

    if submitted:
        try:
            created = add_task_db(raw_title) if use_db else add_task(raw_title)
            st.session_state.pending_delete_id = None
            set_flash_message("success", f"Added task: '{created['title']}'")
            st.rerun()
        except ValueError as exc:
            st.warning(str(exc), icon="⚠️")
        except StorageError as exc:
            st.error(str(exc), icon="🚨")


def render_stats(counts: dict[str, int]) -> None:
    """Render task counter metrics and a completion progress bar."""
    col_total, col_pending, col_completed = st.columns(3)
    with col_total:
        st.metric("Total Tasks", counts["total"])
    with col_pending:
        st.metric("Pending", counts["pending"])
    with col_completed:
        st.metric("Completed", counts["completed"])

    total = counts["total"]
    if total > 0:
        ratio = counts["completed"] / total
        st.progress(
            ratio,
            text=f"{counts['completed']} of {total} completed ({round(ratio * 100)}%)",
        )


def render_task_item(task: dict[str, Any], use_db: bool) -> None:
    """Render a single task card with status toggle and delete confirmation."""
    task_id = str(task.get("id", ""))
    safe_title = html.escape(str(task.get("title", "Untitled task")))
    completed = bool(task.get("completed", False))
    created_display = format_timestamp(task.get("created_at"))
    is_confirming_delete = st.session_state.pending_delete_id == task_id

    with st.container(border=True):
        col_toggle, col_text, col_delete = st.columns(
            [1.15, 5.1, 1.05], vertical_alignment="center"
        )

        with col_toggle:
            toggle_label = "↩️ Undo" if completed else "✓ Done"
            toggle_help = "Mark as pending" if completed else "Mark as completed"
            if st.button(
                toggle_label,
                key=f"toggle_{task_id}",
                help=toggle_help,
                use_container_width=True,
            ):
                try:
                    updated = (
                        toggle_task_status_db(task_id)
                        if use_db
                        else toggle_task_status(task_id)
                    )
                    if updated is None:
                        set_flash_message(
                            "error", "Task not found. It may have already been deleted."
                        )
                    elif updated["completed"]:
                        set_flash_message(
                            "success", f"Completed: '{updated['title']}'"
                        )
                    else:
                        set_flash_message(
                            "success", f"Marked pending: '{updated['title']}'"
                        )
                    st.session_state.pending_delete_id = None
                    st.rerun()
                except StorageError as exc:
                    st.error(str(exc), icon="🚨")

        with col_text:
            title_class = "task-title-done" if completed else "task-title"
            badge_class = "badge-done" if completed else "badge-pending"
            badge_text = "Completed" if completed else "Pending"
            st.markdown(
                f'<p class="{title_class}">{safe_title}</p>'
                f'<p class="task-meta">'
                f'<span class="{badge_class}">{badge_text}</span>'
                f"Created {html.escape(created_display)}</p>",
                unsafe_allow_html=True,
            )

        with col_delete:
            if st.button(
                "Delete",
                key=f"delete_init_{task_id}",
                help="Delete this task",
                use_container_width=True,
            ):
                st.session_state.pending_delete_id = task_id
                st.rerun()

        if is_confirming_delete:
            st.warning(
                "Are you sure you want to delete this task? This cannot be undone.",
                icon="⚠️",
            )
            col_confirm, col_cancel, _ = st.columns([1.4, 1.2, 3.4])
            with col_confirm:
                if st.button(
                    "Confirm Delete",
                    key=f"delete_confirm_{task_id}",
                    type="primary",
                    use_container_width=True,
                ):
                    try:
                        deleted = (
                            delete_task_db(task_id)
                            if use_db
                            else delete_task(task_id)
                        )
                        st.session_state.pending_delete_id = None
                        if deleted:
                            set_flash_message("success", "Task deleted.")
                        else:
                            set_flash_message(
                                "warning",
                                "Task could not be found (it may already be removed).",
                            )
                        st.rerun()
                    except StorageError as exc:
                        st.error(str(exc), icon="🚨")
            with col_cancel:
                if st.button(
                    "Cancel",
                    key=f"delete_cancel_{task_id}",
                    use_container_width=True,
                ):
                    st.session_state.pending_delete_id = None
                    st.rerun()


def render_empty_state(status_filter: str) -> None:
    """Display a helpful message when no tasks match the current filter."""
    messages = {
        "All": "No tasks yet. Add your first task above to get started!",
        "Pending": "No pending tasks. You are all caught up!",
        "Completed": "No completed tasks yet. Finish a task to see it here.",
    }
    st.info(messages.get(status_filter, "No tasks to display."), icon="📝")


def main() -> None:
    """Main entry point for the TaskFlow Streamlit application."""
    st.set_page_config(
        page_title=APP_TITLE,
        page_icon=APP_ICON,
        layout="centered",
    )

    init_session_state()
    inject_custom_css()

    st.markdown(
        f'<div class="taskflow-header">'
        f'<h1 class="taskflow-title">{APP_ICON} {html.escape(APP_TITLE)}</h1>'
        f'<p class="taskflow-subtitle">{html.escape(APP_SUBTITLE)}</p>'
        f"</div>",
        unsafe_allow_html=True,
    )

    render_flash_message()

    use_db = is_database_configured()

    try:
        all_tasks = load_tasks_db() if use_db else get_all_tasks()
    except StorageError as exc:
        if use_db:
            st.error(
                f"Unable to connect to Supabase PostgreSQL.\n\n**Details:** {exc}\n\n"
                "Verify `.streamlit/secrets.toml` (locally) or **Settings → Secrets** "
                "(on Streamlit Community Cloud), and confirm the `public.tasks` table exists.",
                icon="🚨",
            )
        else:
            st.error(
                f"Unable to load your tasks safely.\n\n**Details:** {exc}\n\n"
                "Fix or restore `data/tasks.json` and refresh the page. "
                "TaskFlow did not overwrite your file.",
                icon="🚨",
            )
        st.stop()

    render_add_task_form(use_db)

    st.divider()

    counts = get_task_counts(all_tasks)
    render_stats(counts)

    st.write("")
    st.subheader("Your Tasks")
    selected_filter = st.radio(
        "Filter tasks",
        options=list(VALID_FILTERS),
        horizontal=True,
        label_visibility="collapsed",
        key="status_filter",
    )

    visible_tasks = filter_tasks(all_tasks, selected_filter)
    # Show newest tasks first for a natural dashboard experience
    visible_tasks.reverse()

    if not visible_tasks:
        render_empty_state(selected_filter)
    else:
        for task in visible_tasks:
            render_task_item(task, use_db)

    if use_db:
        footer_html = (
            "Storage: <strong>Supabase PostgreSQL</strong> (persistent shared demo list). "
            "Do not store private information without adding user authentication."
        )
    else:
        footer_html = (
            "Storage: local <code>data/tasks.json</code> (learning & demos). "
            "Configure <code>[supabase]</code> in Streamlit Secrets for cloud persistence."
        )
    st.markdown(f'<p class="footer-note">{footer_html}</p>', unsafe_allow_html=True)


if __name__ == "__main__":
    main()
