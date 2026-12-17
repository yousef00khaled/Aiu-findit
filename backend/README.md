# AIU FindIt – Backend

FastAPI backend for the AIU FindIt campus lost-and-found platform.

> **Status:** Skeleton with a PostgreSQL connection. Available endpoints: `/`, `/health`, and `/db-health`.
> Database tables, authentication, and business APIs will be added in later tasks.

---

## Folder Structure

```text
backend/
├── app/
│   ├── main.py          # FastAPI application entry point
│   ├── api/             # API routes (later)
│   ├── core/
│   │   └── config.py    # Settings loaded from environment variables
│   ├── models/          # SQLAlchemy models (later)
│   ├── schemas/         # Pydantic schemas (later)
│   ├── services/        # Business logic (later)
│   └── db/
│       └── session.py   # SQLAlchemy engine, session factory, Base, get_db
├── tests/               # Tests (later)
├── .env.example         # Example environment variables
├── requirements.txt     # Python dependencies
└── README.md
```

---

## Requirements

- Python 3.10 or newer
- Docker Desktop (for the PostgreSQL container)

---

## 1. Create Your Local `.env` File

The `.env` file is used by **both** the backend and the PostgreSQL container.
From the **repository root**:

**Windows (PowerShell):**

```powershell
Copy-Item backend/.env.example backend/.env
```

**macOS / Linux:**

```bash
cp backend/.env.example backend/.env
```

You may change `POSTGRES_PASSWORD` in `backend/.env`. If you do, update the password inside `DATABASE_URL` too, so both match.

> The `.env` file is ignored by Git. Never commit it, and never put real secrets in `.env.example`.
>
> If your password contains special characters (such as `@`, `:`, `/`, `#`), they must be URL-encoded inside `DATABASE_URL`. Using only letters, numbers, and underscores is simplest.

---

## 2. Start PostgreSQL (Docker Compose)

Run from the **repository root** (where `compose.yaml` is located):

```powershell
docker compose up -d db
```

Check that the database is running and healthy:

```powershell
docker compose ps
```

The `STATUS` column should show `healthy` after a few seconds.

- The database is available only on `127.0.0.1:5432` (your own computer), not on the network.
- Data is stored in the named Docker volume `aiu-findit_postgres_data`, so it survives container restarts.

> **Port already in use?** If PostgreSQL is also installed directly on Windows, it may already use port 5432. Stop the local PostgreSQL service, or change the port mapping in `compose.yaml` (for example `127.0.0.1:5433:5432`) and the port in `DATABASE_URL`.

---

## 3. Set Up the Python Environment

All commands below are run from the `backend/` folder.

```bash
cd backend
```

### Create and activate a virtual environment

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

> On Windows, if activation is blocked, run
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and try again.

### Install (or update) dependencies

```bash
pip install -r requirements.txt
```

Run this again whenever `requirements.txt` changes (for example, after SQLAlchemy and psycopg were added).

---

## 4. Run the Backend

From the `backend/` folder, with the virtual environment activated:

```bash
uvicorn app.main:app --reload
```

The API will be available at http://127.0.0.1:8000.

---

## 5. Test the Database Connection (`/db-health`)

Open http://127.0.0.1:8000/db-health in your browser, or run:

**Windows (PowerShell):**

```powershell
Invoke-RestMethod http://127.0.0.1:8000/db-health
```

**macOS / Linux:**

```bash
curl -i http://127.0.0.1:8000/db-health
```

**Database reachable (HTTP 200):**

```json
{ "status": "ok", "database": "reachable" }
```

**Database not reachable (HTTP 503):**

```json
{ "detail": "Database is unavailable" }
```

To see the 503 response, stop the database (`docker compose stop db`) and call `/db-health` again.

---

## 6. Stop PostgreSQL (Keep the Data)

From the **repository root**:

```powershell
# Stop the container (it can be started again with: docker compose start db)
docker compose stop db

# Or stop and remove the container (the data volume is kept)
docker compose down
```

> ⚠️ **Do NOT use `docker compose down -v`** unless you really want to delete the database. The `-v` flag removes the named volume and **all stored data**.

---

## Available Endpoints

| Method | Path         | Description                         |
| ------ | ------------ | ----------------------------------- |
| GET    | `/`          | Welcome message                     |
| GET    | `/health`    | Health status of the API            |
| GET    | `/db-health` | Checks the PostgreSQL connection    |
| GET    | `/docs`      | Interactive API docs (Swagger UI)   |
| GET    | `/redoc`     | Alternative API docs (ReDoc)        |

---

## Database Connection Flow

```text
backend/.env ──▶ Settings.database_url (app/core/config.py)
                        │
                        ▼
              engine = create_engine(...)       (app/db/session.py)
                        │
                        ▼
              SessionLocal = sessionmaker(...)
                        │
                        ▼
              get_db() ──▶ yields a Session ──▶ endpoint (e.g. /db-health)
                        │
                        └── session.close() always runs after the request
```

---

## Configuration

Settings are defined in `app/core/config.py` and read from environment variables or the `backend/.env` file.

| Variable            | Used by    | Description                                         |
| ------------------- | ---------- | --------------------------------------------------- |
| `APP_NAME`          | Backend    | Application name                                    |
| `APP_VERSION`       | Backend    | Application version                                 |
| `APP_ENV`           | Backend    | Environment name (`development`, `production`)      |
| `DEBUG`             | Backend    | Enable FastAPI debug mode                           |
| `CORS_ORIGINS`      | Backend    | Comma-separated allowed frontend origins            |
| `DATABASE_URL`      | Backend    | SQLAlchemy connection URL for PostgreSQL            |
| `POSTGRES_USER`     | PostgreSQL | Database user created on first start                |
| `POSTGRES_PASSWORD` | PostgreSQL | Password for that user                              |
| `POSTGRES_DB`       | PostgreSQL | Database created on first start                     |

> **Note:** `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` are applied **only the first time** the volume is created. If you change them later, either update the user inside PostgreSQL or reset the volume with `docker compose down -v` (this deletes all data).
