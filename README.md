# README

# AIU FindIt — Campus Lost-and-Found Platform

**Course:** CSE363 — Cloud Computing

**Platform:** Amazon Web Services (AWS) + Docker Compose

**Status:** Deployed on AWS EC2 and verified for Milestone C (**8/8 tests PASS**)

**AIU FindIt** is a containerized, cloud-deployed campus lost-and-found web platform built for university students and staff. Instead of relying on scattered group chats or a manual desk, users can report lost or found belongings in one central application, attach photos stored privately in Amazon S3, browse and filter listings, submit ownership claims, and coordinate verified returns through a dedicated Staff Review workflow.

---

## Key Features

All features listed below are implemented in the repository and verified through automated tests and live AWS testing:

- **User Registration & Authentication:** Student account registration (`POST /api/v1/auth/register`), login (`POST /api/v1/auth/login`), and profile lookup (`GET /api/v1/auth/me`) using Argon2 password hashing (`pwdlib`) and JWT Bearer tokens (`PyJWT`), with role-based access control (`STUDENT` and `STAFF`).
- **Item Reporting & Browsing:** Authenticated users create `LOST` or `FOUND` reports (`POST /api/v1/items`); anyone can browse, filter by type/status (`GET /api/v1/items`), and inspect item details (`GET /api/v1/items/{item_id}`).
- **Secure S3 Image Upload & Previews:** Authenticated users upload optional JPEG, PNG, or WebP images (strict 5 MB streaming limit, magic-byte signature validation, server-generated user-scoped S3 keys) via `POST /api/v1/uploads/images`. Item responses generate short-lived (300-second) presigned GET URLs for private S3 image previews with graceful fallback if S3 is unavailable.
- **Claims & Staff Review Workflow:** Authenticated users submit ownership claims on open `FOUND` items (`POST /api/v1/items/{item_id}/claims`) and track their submissions (`GET /api/v1/claims/my`). Staff review pending claims (`GET /api/v1/claims`, `PATCH /api/v1/claims/{claim_id}/review`); approving a claim moves the item to `CLAIMED`, automatically rejects competing pending claims, and enables staff to mark the item `RETURNED` (`PATCH /api/v1/items/{item_id}/status`).
- **PostgreSQL Persistence & Migrations:** Relational data (`users`, `items`, `claims`) is managed via SQLAlchemy 2.0 and Alembic migrations, persisted on a Docker named volume locally and a dedicated Amazon EBS volume on EC2.
- **Automated Testing & CI:** 98 backend `pytest` tests, Vite production build checks, Docker Compose validation (`compose.yaml` and `compose.prod.yaml`), and Terraform `fmt`/`validate` checks via GitHub Actions and FluentCI.

---

## System Architecture

AIU FindIt runs as three cooperating Docker containers on an internal Docker network, deployed on a single Amazon EC2 instance inside a custom VPC public subnet, with persistent database storage on Amazon EBS and private image storage on Amazon S3.

AIU FindIt Deployed AWS Architecture

![AIU FindIt Deployed AWS Architecture](https://app.notion.comdocs/milestone-c/architecture-diagram.svg)

AIU FindIt Deployed AWS Architecture

### Component Communication

1. **Browser → Frontend (React + Nginx, Port 80):** Users access the React SPA served by Nginx on HTTP port `80` (the only publicly exposed application port). Nginx applies baseline HTTP security headers and reverse-proxies `/api/` requests to `http://backend:8000/api/`.
2. **Frontend → Backend (FastAPI, Internal Port 8000):** FastAPI handles authentication, RBAC, item/claim business logic, and image validation over the private Compose network.
3. **Backend → Database (PostgreSQL 16, Internal Port 5432):** FastAPI connects to `db:5432` via SQLAlchemy (`POSTGRES_HOST=db`). PostgreSQL publishes no host port in production and persists data to a dedicated EBS volume mounted at `/mnt/pgdata`.
4. **Backend → Amazon S3 (via EC2 IAM Role):** `boto3` uploads validated images to a private, versioned, AES256-encrypted S3 bucket and generates 300-second presigned GET URLs using temporary credentials from the attached EC2 IAM Instance Profile—with zero hardcoded AWS keys.
5. **VPC & Reserved Private Subnet:** The custom VPC includes a public subnet (hosting EC2 with a route to the Internet Gateway) and a reserved private subnet with local-only routes (no Internet Gateway, no NAT Gateway) for future database-tier isolation.

---

## Technology Stack

| Technology | Version / Image | Role in AIU FindIt |
| --- | --- | --- |
| **React** | `^18.3.1` | Single-page web UI for students and staff |
| **Vite** | `^6.0.0` | Frontend dev server and production bundler |
| **Nginx** | `nginx:1.27-alpine` | Serves compiled React bundle, adds security headers, proxies `/api/` |
| **Python / FastAPI** | `python:3.10-slim` | REST API, validation, RBAC, and S3 integration (non-root `appuser`) |
| **SQLAlchemy & Alembic** | `SQLAlchemy >=2.0,<3.0`, `alembic >=1.20.1` | ORM models and explicit schema migrations |
| **PostgreSQL** | `postgres:16-alpine` | Relational database for users, items, and claims |
| **PyJWT & pwdlib (Argon2)** | `PyJWT`, `pwdlib[argon2]` | JWT Bearer authentication and Argon2 password hashing |
| **boto3** | `boto3` | AWS SDK for S3 uploads and 300s presigned GET URLs |
| **Docker & Docker Compose** | Compose v2 (`compose.yaml`, `compose.prod.yaml`) | Multi-container packaging, health checks, and internal networking |
| **AWS (EC2, VPC, EBS, S3, IAM)** | Amazon Linux 2023 (`t3.small`), `gp3` EBS | Cloud compute, network isolation, block & object storage, role auth |
| **Terraform** | `>= 1.5.0`, `hashicorp/aws ~> 5.0` | Infrastructure as Code definitions under `infrastructure/terraform/` |
| **GitHub Actions & FluentCI** | `fluentci.toml`, `.github/workflows/main.yml` | Automated backend tests, frontend build, Compose & Terraform validation |

---

## Repository Structure

```
Aiu-findit/
├── backend/                          # FastAPI application, migrations, and pytest suite
│   ├── app/
│   │   ├── api/                      # auth, items, claims, uploads routes & RBAC deps
│   │   ├── core/                     # Pydantic Settings config, Argon2 & JWT security
│   │   ├── db/                       # SQLAlchemy engine & session setup
│   │   ├── models/                   # User, Item, Claim ORM models
│   │   ├── schemas/                  # Pydantic v2 request/response schemas
│   │   └── services/                 # Amazon S3 upload & presigned URL service
│   ├── migrations/                   # Alembic database migrations
│   ├── tests/                        # 98 automated pytest unit & API tests
│   ├── .env.example                  # Example backend & PostgreSQL environment variables
│   ├── alembic.ini                   # Alembic configuration
│   └── requirements.txt              # Python dependencies
├── frontend/                         # React + Vite web application
│   ├── src/
│   │   ├── components/               # Navbar, ItemCard
│   │   ├── context/                  # AuthContext (session & role state)
│   │   ├── pages/                    # Landing, Browse, ItemDetails, Report, MyClaims, StaffReview, Auth
│   │   └── services/                 # Centralized API client, authService, itemsService
│   ├── .env.example                  # Optional frontend API base URL override
│   ├── package.json                  # Frontend dependencies and build scripts
│   └── vite.config.js                # Vite config and local /api proxy
├── docker/
│   ├── backend.Dockerfile            # Non-root Python 3.10 FastAPI image
│   ├── frontend.Dockerfile           # Multi-stage Node 20 -> Nginx 1.27 image
│   └── nginx.conf                    # SPA routing, security headers, /api/ proxy
├── infrastructure/
│   └── terraform/                    # VPC, subnets, SG, EC2, EBS, S3 Terraform definitions
├── scripts/
│   └── milestone-c-check.sh          # Read-only AWS CLI verification script (5 checks)
├── docs/
│   ├── EC2_EBS_SETUP.md              # Safe manual EBS formatting, mount & fstab guide
│   ├── EC2_DEPLOYMENT_GUIDE.md       # EC2 production deployment & verification runbook
│   └── milestone-c/                  # Final Milestone C report (MD + PDF), diagram, tests, decisions, cost
├── .github/workflows/main.yml        # GitHub Actions CI workflow
├── .dockerignore                     # Root build-context exclusions (excludes .env, .git, .venv, node_modules)
├── .env.example                      # Root example environment reference
├── compose.yaml                      # Local development Docker Compose stack
├── compose.prod.yaml                 # EC2 production Docker Compose stack
├── fluentci.toml                     # FluentCI pipeline steps
└── README.md
```

---

## Prerequisites

### Local Development (Docker)

- **Docker Desktop** (Windows/macOS) or **Docker Engine** (Linux)
- **Docker Compose v2** (`docker compose`)
- **Git**

### Optional Local Tooling (Direct Execution / Testing)

- **Python 3.10+** (for running `pytest` locally)
- **Node.js 20+** and **npm** (for running Vite locally)

### AWS Deployment & Verification

- **AWS CLI v2** (used on EC2 with the attached IAM role for `scripts/milestone-c-check.sh`)
- **Terraform >= 1.5** (for validating/managing infrastructure definitions)

---

## Environment Configuration

Never commit real `.env` files, passwords, JWT secrets, or AWS credentials to Git. Local and production environments are configured from the tracked example files:

- **`backend/.env.example`** — Primary template used by both `compose.yaml` and `compose.prod.yaml`.
- **`frontend/.env.example`** — Optional override for `VITE_API_BASE_URL` when running Vite outside Docker.

Create your local backend environment file before starting Docker:

```bash
cp backend/.env.example backend/.env
```

### Required Backend Variables (`backend/.env`)

| Variable | Purpose |
| --- | --- |
| `APP_NAME`, `APP_VERSION`, `APP_ENV`, `DEBUG` | Application metadata and mode (`development`/`production`; set `DEBUG=false` in production) |
| `CORS_ORIGINS` | Comma-separated allowed frontend origin(s) |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | PostgreSQL container credentials |
| `DATABASE_URL` | SQLAlchemy URL (`postgresql+psycopg://<user>:<password>@<host>:5432/<db>`); hostname is overridden to `db` inside Docker via `POSTGRES_HOST=db` |
| `SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT signing secret (generate locally with `openssl rand -hex 32`) and token settings |
| `AWS_REGION`, `S3_BUCKET_NAME`, `S3_PRESIGNED_URL_EXPIRE_SECONDS` | S3 bucket configuration (presigned URL expiry `1–3600` seconds; default `300`) |

> **AWS Credentials Note:** Do **not** put `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` in `backend/.env`. On EC2, `boto3` automatically retrieves temporary credentials from the attached EC2 IAM Instance Profile via IMDSv2.
> 

---

## Running the Project Locally

1. **Clone the repository:**
    
    ```bash
    git clone https://github.com/yousef00khaled/Aiu-findit.git
    cd Aiu-findit
    ```
    
2. **Create your local environment file:**
    
    ```bash
    cp backend/.env.example backend/.env
    ```
    
    Update `POSTGRES_PASSWORD`, `DATABASE_URL`, and `SECRET_KEY` in `backend/.env` with your own local values.
    
3. **Build images and start all three services (`db`, `backend`, `frontend`):**
    
    ```bash
    docker compose up -d --build
    ```
    
4. **Apply database migrations:**
    
    ```bash
    docker compose exec backend alembic upgrade head
    ```
    
5. **Verify container health:**
    
    ```bash
    docker compose ps
    ```
    
    Wait until `aiu-findit-db`, `aiu-findit-backend`, and `aiu-findit-frontend` all report `healthy`.
    
6. **Open the application in your browser:**
Visit `http://localhost`
7. **View service logs:**
    
    ```bash
    docker compose logs -f
    ```
    
8. **Stop the stack:**
    
    ```bash
    docker compose down
    ```
    
    *(To also remove the local PostgreSQL Docker volume and reset local data, run `docker compose down -v`.)*
    

---

## AWS Production Deployment

AIU FindIt is deployed on an **Amazon Linux 2023 EC2 instance** in a custom VPC public subnet using `compose.prod.yaml`. Full step-by-step operational runbooks are provided in [`docs/EC2_EBS_SETUP.md`](docs/EC2_EBS_SETUP.md) and [`docs/EC2_DEPLOYMENT_GUIDE.md`](docs/EC2_DEPLOYMENT_GUIDE.md).

### Production Architecture Highlights

- **Single Public Entry Point:** Security Group rules allow inbound HTTP (`80`) to Nginx and restricted administrator SSH (`22`). Backend port `8000` and PostgreSQL port `5432` are **not** opened in the Security Group and are **not** published on the EC2 host.
- **Dedicated EBS Persistence:** A separate encrypted `gp3` EBS volume is formatted (`ext4`), mounted at `/mnt/pgdata` with UUID persistence in `/etc/fstab` (`nofail`), and bind-mounted into PostgreSQL (`PGDATA=/var/lib/postgresql/data/pgdata`).
- **Private S3 & IAM Role:** Uploaded item photos are stored in a private, versioned, AES256-encrypted S3 bucket accessed through the attached EC2 IAM Instance Profile (`IMDSv2` hop limit `2`).
- **Production Startup & Migrations:**
    
    ```bash
    docker compose --env-file ./backend/.env -f compose.prod.yaml up -d --build
    docker compose --env-file ./backend/.env -f compose.prod.yaml exec backend alembic upgrade head
    ```
    
- **Safe Read-Only Status Inspection (without exposing `backend/.env`):**
    
    ```bash
    sudo docker ps --filter "label=com.docker.compose.project=aiu-findit-prod"
    ```
    

---

## Testing and Verification

### Milestone C Cloud Verification Results (T1–T8)

All eight Milestone C verification tests were executed on the deployed AWS EC2 environment on **December 19, 2026** and achieved **PASS** status. Full step-by-step records and screenshot mappings are available in [`docs/milestone-c/test-results.md`](docs/milestone-c/test-results.md) and [`docs/milestone-c/evidence-index.md`](docs/milestone-c/evidence-index.md).

| Test ID | Verification Area | Final Status | Verified Summary |
| --- | --- | --- | --- |
| **T1** | Reachability | **PASS** | Live EC2 website reached over HTTP `80`; student login, item creation with S3 image, listing, and item details verified. |
| **T2** | Container Cooperation | **PASS** | All three containers (`frontend`, `backend`, `db`) reported `healthy`; frontend→backend `/health` (`200 OK`), backend→PostgreSQL `SELECT 1`, and logs verified. |
| **T3** | Persistence | **PASS** | PostgreSQL item count (`2`) persisted across `db` container recreation (`--force-recreate db`) via the `/mnt/pgdata` EBS bind mount. |
| **T4** | Storage Protection | **PASS** | S3 Versioning, all four Block Public Access settings, and AES256 verified; direct public S3 URL returned HTTP `403`; 300s presigned URLs rendered images in the UI. |
| **T5** | Recovery | **PASS** | EBS snapshot restored to a temporary volume in the same AZ, mounted **read-only** at `/mnt/pgdata-restore`, and verified PostgreSQL cluster files (`PG_VERSION`, `base/`, `global/`, `pg_wal/`). *(Restored PostgreSQL service was not started; active `/mnt/pgdata` remained untouched.)* |
| **T6** | Network Security & IAM | **PASS** | Port `80` open while ports `5432` and `8000` blocked externally; EC2 IAM role identity and S3 access verified (delete created a Delete Marker under versioning); non-destructive `aws organizations describe-organization --output json` returned expected `AccessDeniedException`. |
| **T7** | AWS CLI Automation | **PASS** | Reusable read-only script [`scripts/milestone-c-check.sh`](scripts/milestone-c-check.sh) executed **5/5 checks PASS** across STS, EC2, EBS, and S3 with zero embedded credentials. |
| **T8** | Operational Failure & Recovery | **PASS** | Intentional frontend container stop verified and restarted; HTTP `200` restored in **2 seconds** (measured). |

### Local Automated Tests & Build

```bash
# Backend unit & API tests (98 tests)
cd backend && pytest -q

# Frontend production build
cd frontend && npm ci && npm run build
```

---

## Documentation

| Document | Description |
| --- | --- |
| [Milestone C Final Report (Markdown)](docs/milestone-c/MILESTONE_C_FINAL_REPORT.md) | Complete 14-section CSE363 final technical report |
| [Milestone C Final Report (PDF)](docs/milestone-c/MILESTONE_C_FINAL_REPORT.pdf) | Submission-ready 6-page PDF with embedded architecture diagram |
| [Architecture Diagram (SVG)](docs/milestone-c/architecture-diagram.svg) & [Notes](docs/milestone-c/architecture-diagram.md) | Deployed AWS architecture distinguishing active vs. reserved components |
| [Engineering Decisions](docs/milestone-c/engineering-decisions.md) | Three structured architectural trade-off analyses with official citations |
| [Milestone C Test Results (T1–T8)](docs/milestone-c/test-results.md) | Detailed test procedures, expected/actual outputs, and statuses |
| [Evidence Index](docs/milestone-c/evidence-index.md) | R1–R8 requirement matrix and 22-screenshot catalog |
| [Monitoring & Cost Analysis](docs/milestone-c/cost-analysis.md) | Operational monitoring, `us-east-1` cost estimates, and cleanup checklist |
| [AWS CLI Automation Reference](docs/milestone-c/aws-cli-automation.md) | Usage and verified outputs for `scripts/milestone-c-check.sh` |
| [EC2 EBS Setup Guide](docs/EC2_EBS_SETUP.md) | Safe manual Nitro NVMe EBS identification, formatting, and `/etc/fstab` setup |
| [EC2 Deployment Guide](docs/EC2_DEPLOYMENT_GUIDE.md) | Production deployment, migrations, staff promotion, and troubleshooting |

---

## Security Notes

- **No Committed Credentials:** `.env`, `*.tfvars`, and Terraform state/plan files must never be committed to source control. Root `.dockerignore` prevents `.env`, `.git`, `.venv`, and `node_modules` from entering Docker images.
- **IAM Roles Over Static Keys:** EC2 workloads obtain temporary, rotated STS credentials via the attached IAM Instance Profile and IMDSv2 (`http_put_response_hop_limit = 2`).
- **Network Isolation:** Only Nginx HTTP port `80` is publicly reachable; FastAPI (`8000`) and PostgreSQL (`5432`) communicate strictly over the internal Docker network and are blocked by the AWS Security Group.
- **Private S3 Storage & Controlled Sharing:** All four S3 Block Public Access settings, `BucketOwnerEnforced`, AES256 encryption, and Versioning are enabled. Images are accessed exclusively through 300-second presigned GET URLs.
- **Known Scope Limitation:** Initial academic deployment uses HTTP on port `80`; HTTPS/TLS with a domain name and certificate should be added before public campus production use.

---

## Contributors & Academic Submission

Developed for **CSE363 — Cloud Computing** (6-student capstone team). Replace placeholders below with actual team member names before final submission:

| Team Member | CSE363 Lead Area |
| --- | --- |
| Youssef Mohamed Alhusaini  | Solution Architect / Researcher |
| Yousef Khaled Abdelaziz | AWS Compute & Networking |
| Ali Sami Abdelhamid | Identity & Storage |
| Abdallah Abdelmalik Mohammed | Docker & Deployment |
| Omar Hany Elazb Elshaer | Automation & Cost |
| Ahmed Haytham Hanafi | Testing & Documentation |