# TaskFlow – To-Do List Application

A clean, modular, full-stack To-Do List web application built with **Python**, **Streamlit**, **Supabase (PostgreSQL)**, **JSON storage**, and **Pytest**.

TaskFlow demonstrates real-world software engineering practices: layered architecture, defensive input validation, atomic file persistence, cloud PostgreSQL integration via IPv4 Session Pooler, automated unit testing, Git/GitHub workflow, and deployment on **Streamlit Community Cloud**.

---

## Features

- **Add tasks** with validation (trims whitespace, blocks empty/whitespace-only entries, enforces a 200-character limit).
- **View tasks** sorted newest-first with unique UUID4 IDs and readable local creation timestamps.
- **Complete & undo tasks** with one-click status toggling.
- **Safe deletion** using a two-step **Delete → Confirm Delete / Cancel** flow managed with `st.session_state`.
- **Live statistics**: Total, Pending, and Completed counters plus a visual progress bar.
- **Status filters**: View **All**, **Pending**, or **Completed** tasks.
- **Dual-mode persistence**: Automatically connects to **Supabase PostgreSQL** (via TLS + IPv4 Session Pooler + `st.secrets`) when configured, and falls back to local atomic **JSON** (`data/tasks.json`) for offline development and testing.
- **SQL-injection & XSS-safe**: Uses parameterized SQL queries (`%s`), `html.escape()` for styled HTML rendering, and strict `.gitignore` protection for credentials.
- **Reliable local persistence**: Atomic JSON writes and UTF-8 BOM-safe reads so data survives app restarts without half-written files.
- **Safe error handling**: Corrupted or unreadable JSON triggers a clear error banner without overwriting the file.
- **XSS-safe rendering**: User-entered task titles are escaped with `html.escape()` before rendering styled HTML.

---

## Technology Stack

| Tool | Purpose |
| :--- | :--- |
| **Python 3** | Core language (`pathlib`, `json`, `uuid`, `datetime`, `tempfile`) |
| **Streamlit** | Web UI framework and interactive dashboard |
| **JSON** | Local persistent storage (`data/tasks.json`) for learning & offline dev |
| **Supabase (PostgreSQL)** | Optional persistent cloud storage via `psycopg` & IPv4 Session Pooler |
| **Pytest** | Automated unit testing with isolated `tmp_path` fixtures |
| **Git & GitHub** | Version control and source hosting |
| **Streamlit Community Cloud** | Free web hosting for deployment |

---

## Architecture

TaskFlow follows **Separation of Concerns**, keeping UI code separate from business rules and file storage:

```mermaid
flowchart TD
    A["Browser User"] --> B["app.py (Presentation Layer)"]
    B --> C["task_manager.py (Business Logic Layer)"]
    B -->|"when [supabase] secrets set"| G["db_storage.py (PostgreSQL Adapter)"]
    C --> D["storage.py (Local JSON Layer)"]
    D --> E["data/tasks.json"]
    G -->|"TLS / IPv4 Session Pooler"| H["Supabase PostgreSQL"]
    F["config.py (Configuration)"] -.-> B
    F -.-> C
    F -.-> D
    F -.-> G
```

- **`app.py`**: Streamlit UI, forms, filters, session state, flash messages, delete confirmation, and automatic storage backend selection.
- **`task_manager.py`**: CRUD operations, validation, UUID4 IDs, UTC timestamps, filtering, and counters. Contains **zero Streamlit imports**.
- **`db_storage.py`**: Cloud persistence layer using `psycopg`, TLS (`sslmode="require"`), parameterized SQL queries, and atomic `UPDATE ... RETURNING` / `DELETE` statements against Supabase PostgreSQL.
- **`storage.py`**: Safe local JSON reading/writing, `StorageError`, automatic missing-file setup, and atomic saves.
- **`config.py`**: Centralized paths and constants using `pathlib.Path`.
- **`tests/`**: Automated unit tests passing temporary file paths so real `data/tasks.json` is never modified.

---

## Folder Structure

```text
taskflow-todo-app/
├── app.py                     # Streamlit frontend dashboard
├── task_manager.py            # Business logic & CRUD operations
├── storage.py                 # Local JSON persistence & error handling
├── db_storage.py              # Optional Supabase PostgreSQL persistence
├── config.py                  # Paths and app configuration constants
├── data/
│   └── tasks.json             # Local JSON task store (initialized to [])
├── tests/
│   ├── __init__.py
│   ├── test_task_manager.py   # TC01–TC10 business logic tests
│   └── test_storage.py        # Persistence & corruption-handling tests
├── .devcontainer/
│   └── devcontainer.json        # Dev container config for cloud workspaces
├── .streamlit/
│   └── config.toml            # Streamlit theme & browser settings
├── .gitignore                 # Excludes .venv, caches, and secrets.toml
├── requirements.txt           # Minimal runtime & testing dependencies
├── README.md                  # Project documentation
└── LICENSE                    # MIT License
```

---

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/fnz78/taskflow-todo-app.git
cd taskflow-todo-app
```

### 2. Create & Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

---

## How to Run the Application

From the project root:

```powershell
# Windows (with or without activating .venv)
.\.venv\Scripts\python.exe -m streamlit run app.py
```

```bash
# macOS / Linux (with venv activated)
streamlit run app.py
```

Open the local URL shown in your terminal (typically `http://localhost:8501`). Press `Ctrl+C` in the terminal to stop the server.

---

## Testing

TaskFlow includes **28 automated `pytest` tests** mapped to the **TC01–TC10** test plan. All tests use `pytest`'s `tmp_path` fixture so real `data/tasks.json` is never touched.

Run the test suite:

```powershell
# Windows
.\.venv\Scripts\python.exe -m pytest -v tests
```

```bash
# macOS / Linux
pytest -v tests
```

| Test ID | Scenario | Expected Result |
| :--- | :--- | :--- |
| TC01 | Add valid task | Task added with UUID4 ID, UTC timestamp, and `completed=False` |
| TC02 | Add empty / whitespace / overlong task | Rejected with `ValueError`; nothing saved |
| TC03 | View tasks | All tasks returned with accurate filters and counters |
| TC04 | Complete task | Status becomes `completed=True` |
| TC05 | Undo completion | Status becomes `completed=False` (pending) |
| TC06 | Delete task | Only the targeted task is removed |
| TC07 | Invalid / nonexistent task ID | Safely returns `None` or `False` without crashing |
| TC08 | Save tasks | JSON file updated atomically as UTF-8 without BOM |
| TC09 | Restart / reload app | Tasks restored identically from JSON |
| TC10 | Corrupted / non-list JSON | `StorageError` raised; file left untouched |

---

## Screenshots

> Add your own screenshots after running the app locally and save them under a `docs/` folder (for example, `docs/dashboard.png` and `docs/delete-confirm.png`), then uncomment the Markdown below:

<!--
![TaskFlow Dashboard](docs/dashboard.png)
![Delete Confirmation](docs/delete-confirm.png)
-->

---

## Deployment (Streamlit Community Cloud)

1. Push this repository to GitHub (`https://github.com/fnz78/taskflow-todo-app.git`).
2. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) with your GitHub account.
3. Click **Create app** / **New app**.
4. Select:
   - **Repository:** `fnz78/taskflow-todo-app`
   - **Branch:** `main`
   - **Main file path:** `app.py`
5. Streamlit automatically installs packages from `requirements.txt` and starts the app.
6. Click **Deploy** and test the generated public URL.

### Optional: Enable Persistent Cloud Storage (Supabase PostgreSQL)

When `[supabase]` secrets are configured, TaskFlow automatically uses **Supabase PostgreSQL** instead of local `data/tasks.json`:

1. Create a free Supabase project and run in **SQL Editor**:
   ```sql
   CREATE TABLE IF NOT EXISTS public.tasks (
       id UUID PRIMARY KEY,
       owner_id TEXT NOT NULL,
       title TEXT NOT NULL CHECK (char_length(trim(title)) > 0 AND char_length(title) <= 200),
       completed BOOLEAN NOT NULL DEFAULT FALSE,
       created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
   );
   CREATE INDEX IF NOT EXISTS idx_tasks_owner_created
       ON public.tasks (owner_id, created_at DESC);
   ALTER TABLE public.tasks ENABLE ROW LEVEL SECURITY;
   ```
2. In Supabase **Connect → Direct → Session pooler** (port `5432`, host ending in `.pooler.supabase.com` — **not** IPv6 Direct connection), copy your connection fields.
3. Add them under **App → Settings → Secrets** on Streamlit Community Cloud (or in `.streamlit/secrets.toml` locally, which is `.gitignore`d):
   ```toml
   [supabase]
   host = "aws-0-YOUR-REGION.pooler.supabase.com"
   port = 5432
   dbname = "postgres"
   user = "postgres.YOUR_PROJECT_REF"
   password = "YOUR_DB_PASSWORD"
   ```

> **Privacy Note:** Shared demo mode (`owner_id = "shared"`) lets all visitors with the URL view and edit the same task list. Do **not** store private user information without adding user authentication first.

> **Local JSON Note:** If `[supabase]` secrets are absent, TaskFlow safely falls back to local `data/tasks.json` (suitable only for local learning and demonstrations).

---

## Future Improvements

- Add user authentication (e.g., Supabase Auth or `st.login()`) so every user has a private, isolated task list.
- Support editing existing task titles.
- Add due dates, priority levels, and categories/tags.
- Add search and sorting controls (newest, oldest, alphabetical).
- Add CSV/JSON export and GitHub Actions CI to run `pytest` on every push.

---

## License

This project is licensed under the **MIT License** — see [LICENSE](LICENSE) for details.
