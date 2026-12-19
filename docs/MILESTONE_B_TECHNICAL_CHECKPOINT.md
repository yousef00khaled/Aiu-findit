# AIU FindIt — Milestone B Technical Checkpoint

**Project:** AIU FindIt — Campus Lost-and-Found Platform  
**Repository:** https://github.com/yousef00khaled/Aiu-findit  
**Latest Verified Commit:** `9a2760c` (`feat: add Docker deployment and Terraform infrastructure`)  
**Document Purpose:** Technical checkpoint documentation for Milestone B architecture, implementation status, containerization, Terraform IaC design, CI validation, and remaining AWS deployment tasks.

> **Truthfulness & Scope Notice:** All AWS infrastructure described in this document is currently **TERRAFORM-DEFINED (NOT DEPLOYED)**. No AWS resources have been provisioned via `terraform apply`, no EC2 instance is running, and no EBS volume has been mounted on AWS.

---

## A. Executive Summary

### What AIU FindIt Is & Problem Solved
**AIU FindIt** is a cloud-based campus lost-and-found web platform built for students and staff at AIU. It replaces informal campus lost-and-found channels (group chats, notice boards, manual desks) with a centralized, searchable web application covering the full item lifecycle: reporting lost or found items, browsing and filtering listings, submitting ownership claims, staff claim review, and marking items as returned.

### Current Development Stage
The project has completed its core application vertical slice (backend API, PostgreSQL schema & migrations, JWT authentication, RBAC, ownership tracking, S3 backend/frontend upload integration, and React UI), multi-container Dockerization (`compose.yaml` and `compose.prod.yaml`), Terraform IaC definitions (`infrastructure/terraform/`), and automated CI (`fluentci.toml` + `.github/workflows/main.yml`). Live AWS provisioning and EC2 deployment remain pending.

### Implementation Status Breakdown

| Category | Status | Scope |
| --- | --- | --- |
| **Implemented & Locally Tested** | Verified | FastAPI REST API (`auth`, `items`, `claims`, `uploads`), PostgreSQL + SQLAlchemy 2.0 + 4 Alembic migrations (`60e2f8b80bac`), 95 automated `pytest` tests (isolated in-memory SQLite + mocked `boto3`), React + Vite frontend (`npm run build` passes), S3 service foundation & secure image upload endpoint. |
| **Configured & Validated** | Verified in Repo / CI | Multi-container Dockerfiles (`docker/backend.Dockerfile`, `docker/frontend.Dockerfile`), Nginx reverse proxy (`docker/nginx.conf`), root `.dockerignore`, local `compose.yaml` (`docker compose config -q`), standalone `compose.prod.yaml`, Terraform IaC (`versions.tf`, `variables.tf`, `network.tf`, `security.tf`, `storage.tf`, `compute.tf`, `outputs.tf`), FluentCI + GitHub Actions CI (`AIU FindIt CI` passed on commit `9a2760c` in `1m 14s`). |
| **Planned / Terraform-Defined (Not Deployed)** | Pending AWS Deployment | Live AWS VPC, public/private subnets, Internet Gateway, Security Group, EC2 instance (Amazon Linux 2023), S3 bucket, EBS volume attachment & `/mnt/pgdata` mount, live S3 image upload/download against AWS, HTTPS/TLS, and AWS Console verification screenshots. |

---

## B. System Architecture Overview

### Component Responsibilities

| Component | Technology | Current State | Responsibility |
| --- | --- | --- | --- |
| **Frontend** | React 18 + Vite 6 (JavaScript) | Implemented & built | SPA UI (`LandingPage`, `BrowseItemsPage`, `ItemDetailsPage`, `ReportItemPage`, `LoginPage`, `RegisterPage`, `MyClaimsPage`, `StaffReviewPage`) with `AuthContext` and centralized `apiClient.js`. |
| **Reverse Proxy / Web Server** | Nginx (`nginx:1.27-alpine`) | Configured (`docker/nginx.conf`) | Serves compiled Vite static assets (`/usr/share/nginx/html`), handles SPA fallback, enforces `client_max_body_size 6m`, adds baseline security headers, and proxies `/api/` to `http://backend:8000/api/`. |
| **Backend API** | Python 3.10 + FastAPI + SQLAlchemy 2.0 | Implemented & tested (95 tests) | REST API under `/api/v1`, Argon2 password hashing (`pwdlib`), PyJWT authentication, RBAC (`STUDENT` / `STAFF`), atomic claim review with `FOR UPDATE` locking, ownership tracking, and S3 upload/presign service (`boto3`). |
| **Database** | PostgreSQL (`postgres:16-alpine`) | Local Docker / EBS planned | Stores `users`, `items`, and `claims` tables with native PostgreSQL enums (`user_role`, `item_type`, `item_status`, `claim_status`) and Alembic schema history. |
| **Container Orchestration** | Docker + Docker Compose | Configured (`compose.yaml`, `compose.prod.yaml`) | Runs `db`, `backend`, and `frontend` with health checks and `service_healthy` ordering. |
| **Compute** | AWS EC2 (Amazon Linux 2023) | **TERRAFORM-DEFINED (NOT DEPLOYED)** | Single host in the public subnet running `compose.prod.yaml`. |
| **Networking** | AWS VPC | **TERRAFORM-DEFINED (NOT DEPLOYED)** | Isolated `10.0.0.0/16` network with public (`10.0.1.0/24`) and private (`10.0.2.0/24`) subnets, Internet Gateway, route tables, and Security Group. |
| **Object Storage** | Amazon S3 | **TERRAFORM-DEFINED (NOT DEPLOYED)** | Private, encrypted, versioned bucket storing uploaded item images (`items/{user_id}/{uuid}.{ext}`). |
| **Block Storage** | Amazon EBS (`gp3`, 20 GiB) | **TERRAFORM-DEFINED (NOT DEPLOYED)** | Dedicated encrypted volume attached to EC2 and mounted at `/mnt/pgdata` for persistent PostgreSQL data. |
| **Infrastructure as Code** | Terraform (`>= 1.5.0`, `hashicorp/aws ~> 5.0`) | Configured & CI-validated | Declaratively defines all AWS resources in `infrastructure/terraform/`. |
| **CI Pipeline** | GitHub Actions + FluentCI | Active & passing | Runs backend `pytest`, frontend `npm ci && npm run build`, `docker compose config -q`, and Terraform `fmt`/`init -backend=false`/`validate`. |

### Diagram 1 — Local Multi-Container Docker Architecture (`compose.yaml`)

```mermaid
flowchart LR
    User["Browser (Localhost)"] -->|"HTTP :80"| Nginx["frontend container (Nginx 1.27 + React dist)"]
    Nginx -->|"Proxy /api/ -> :8000"| Backend["backend container (FastAPI :8000, non-root appuser)"]
    Backend -->|"SQLAlchemy + psycopg (POSTGRES_HOST=db :5432)"| DB["db container (PostgreSQL 16-alpine)"]
    DB -->|"Named Volume"| Vol["postgres_data (/var/lib/postgresql/data)"]
    Host["Local Host Tools (127.0.0.1:5432)"] -.->|"Local Dev Only"| DB
```

### Diagram 2 — Planned AWS Deployment Architecture (`compose.prod.yaml` + Terraform — NOT DEPLOYED)

```mermaid
flowchart TD
    Internet["Internet Users & Admin"] -->|"TCP 80 (HTTP) / TCP 22 (admin_cidr)"| IGW["Internet Gateway (PLANNED)"]
    subgraph VPC["AWS VPC 10.0.0.0/16 (PLANNED)"]
        subgraph PubSub["Public Subnet 10.0.1.0/24 (PLANNED)"]
            subgraph SG["Security Group: aiu-findit-app-sg (TCP 80, TCP 22 only)"]
                subgraph EC2["EC2: Amazon Linux 2023 t3.small + LabInstanceProfile + IMDSv2 hop=2 (PLANNED)"]
                    FE["frontend container (Nginx :80)"] -->|"/api/ internal"| BE["backend container (FastAPI :8000)"]
                    BE -->|"db:5432 internal only"| PG["db container (PostgreSQL 16, no host ports)"]
                end
            end
            PG -->|"Bind mount /mnt/pgdata (PGDATA subdir)"| EBS["EBS Volume: 20 GiB gp3 Encrypted (PLANNED)"]
        end
        subgraph PrivSub["Private Subnet 10.0.2.0/24 (PLANNED - Reserved, Local Route Only, No NAT)"]
            Reserved["No EC2 / No NAT Gateway in Primary Deployment"]
        end
    end
    IGW --> PubSub
    BE -->|"HTTPS via IAM Instance Profile (no static keys)"| S3["Amazon S3 Bucket (AWS-Managed, Outside VPC - PLANNED)"]
```

---

## C. VPC Architecture (TERRAFORM-DEFINED — NOT DEPLOYED)

Defined in [infrastructure/terraform/network.tf](file:///c:/Users/Dell/Aiu-findit/infrastructure/terraform/network.tf) and [infrastructure/terraform/variables.tf](file:///c:/Users/Dell/Aiu-findit/infrastructure/terraform/variables.tf):

| Resource | Terraform Name | Configured Value | Status |
| --- | --- | --- | --- |
| VPC | `aws_vpc.main` | `10.0.0.0/16`, DNS support & hostnames enabled | Terraform-defined |
| Public Subnet | `aws_subnet.public` | `10.0.1.0/24`, `map_public_ip_on_launch = true` | Terraform-defined |
| Private Subnet | `aws_subnet.private` | `10.0.2.0/24`, `map_public_ip_on_launch = false` | Terraform-defined |
| Internet Gateway | `aws_internet_gateway.main` | Attached to `aws_vpc.main` | Terraform-defined |
| Public Route Table | `aws_route_table.public` | `0.0.0.0/0 -> aws_internet_gateway.main.id` (associated with `aws_subnet.public`) | Terraform-defined |
| Private Route Table | `aws_route_table.private` | Local VPC route only (`10.0.0.0/16 -> local`), associated with `aws_subnet.private` | Terraform-defined |
| Security Group | `aws_security_group.app` | Attached to `aws_vpc.main`; inbound TCP `80` and `22` only | Terraform-defined |

### Design Rationale
- **Why a dedicated VPC:** Isolates AIU FindIt network traffic, provides deterministic private IP addressing (`10.0.0.0/16`), and enforces explicit routing and firewall boundaries.
- **Public vs. Private Subnets:** Separates internet-facing compute (`10.0.1.0/24`, hosting the EC2 instance) from reserved internal-only space (`10.0.2.0/24`). Terraform `lifecycle { precondition {} }` blocks in `network.tf` mathematically guarantee both subnets are contained inside `vpc_cidr` and never overlap (compatible with Terraform `>= 1.5.0`).
- **How traffic reaches EC2:** Client HTTP (`:80`) and admin SSH (`:22`) enter through `aws_internet_gateway.main`, route via `aws_route_table.public` to the EC2 instance's public IP in `aws_subnet.public`, and are filtered by `aws_security_group.app`.
- **Why no NAT Gateway:** The private subnet currently hosts no workloads in the primary single-EC2 architecture, and an AWS NAT Gateway incurs hourly + per-GB charges that would unnecessarily drain AWS Academy Learner Lab credits.
- **Inside vs. Outside the VPC:** The EC2 instance, Security Group, subnets, and attached EBS volume live inside the VPC/AZ. **Amazon S3 is an AWS-managed regional service outside the VPC**; the EC2 instance reaches S3 over HTTPS via the Internet Gateway using temporary IAM credentials.

### VPC Network Diagram (PLANNED)

```mermaid
flowchart TB
    IGW["Internet Gateway (aiu-findit-igw)"]
    subgraph VPC["VPC: 10.0.0.0/16 (aiu-findit-vpc)"]
        PubRT["Public Route Table: 0.0.0.0/0 -> IGW"]
        PrivRT["Private Route Table: 10.0.0.0/16 -> local only"]
        PubSub["Public Subnet: 10.0.1.0/24 (Public IP on launch)"]
        PrivSub["Private Subnet: 10.0.2.0/24 (No Public IP, No NAT)"]
        EC2["EC2 Host + Security Group aiu-findit-app-sg"]
        PubRT --> PubSub
        PrivRT --> PrivSub
        PubSub --> EC2
    end
    IGW --> PubRT
    S3["Amazon S3 (Outside VPC - AWS Managed)"]
    EC2 -.->|"HTTPS via IGW + IAM Role"| S3
```

---

## D. EC2 Architecture (TERRAFORM-DEFINED — NOT DEPLOYED)

Defined in [infrastructure/terraform/compute.tf](file:///c:/Users/Dell/Aiu-findit/infrastructure/terraform/compute.tf), [infrastructure/terraform/security.tf](file:///c:/Users/Dell/Aiu-findit/infrastructure/terraform/security.tf), and [infrastructure/terraform/outputs.tf](file:///c:/Users/Dell/Aiu-findit/infrastructure/terraform/outputs.tf):

| Setting | Terraform Configuration | Purpose |
| --- | --- | --- |
| **AMI** | `data.aws_ami.al2023` (`owners = ["amazon"]`, `al2023-ami-2023.*-x86_64`, `hvm`, `ebs`) | Latest official Amazon Linux 2023 x86_64 image without hardcoding regional AMI IDs. |
| **Instance Type** | `var.instance_type` (default `t3.small`, 2 vCPU / 2 GiB RAM) | Runs Docker Compose (`db`, `backend`, `frontend`) + builds; configurable if Learner Lab limits apply. |
| **Subnet & Public IP** | `subnet_id = aws_subnet.public.id`, `associate_public_ip_address = true` | Places EC2 in the public subnet (and automatically aligns its AZ with `aws_ebs_volume.pgdata`). |
| **SSH Key Pair** | `key_name = var.key_name` (required, no default; example `vockey`) | Matches the Learner Lab PEM key pair in EC2 > Key Pairs. |
| **IAM Instance Profile** | `iam_instance_profile = var.iam_instance_profile` (default `LabInstanceProfile`) | Grants S3 access via existing Learner Lab profile without creating IAM roles. |
| **IMDSv2** | `http_endpoint = "enabled"`, `http_tokens = "required"`, `http_put_response_hop_limit = 2` | Enforces token-authenticated IMDSv2 while allowing `boto3` inside the Docker bridge network to reach `169.254.169.254`. |
| **Root EBS Volume** | `gp3`, `20` GiB, `encrypted = true`, `delete_on_termination = true` | Encrypted OS disk with room for Docker Engine and image layers. |
| **Security Group (`aiu-findit-app-sg`)** | Inbound: TCP `80` (`0.0.0.0/0`), TCP `22` (`var.admin_cidr`, blocks `0.0.0.0/0`). Outbound: all (`-1`, `0.0.0.0/0`). | Exposes only Nginx HTTP and restricted admin SSH; ports `5432` and `8000` are never opened. |
| **Outputs** | `ec2_instance_id`, `ec2_public_ip`, `ec2_public_dns`, `ec2_availability_zone` | Provides connection and verification values after future `terraform apply`. |

**Intended Role:** EC2 acts as the single Linux host executing `compose.prod.yaml` (Nginx + FastAPI + PostgreSQL). *Note: This EC2 instance is defined in Terraform and has not yet been provisioned or started.*

---

## E. S3 Storage Architecture

### Terraform Design ([infrastructure/terraform/storage.tf](file:///c:/Users/Dell/Aiu-findit/infrastructure/terraform/storage.tf) — NOT DEPLOYED)
- **Bucket (`aws_s3_bucket.images`):** Uses required variable `var.s3_bucket_name` (regex-validated 3–63 lowercase alphanumeric/hyphen) and `lifecycle { prevent_destroy = true }` to guard against accidental deletion.
- **Versioning (`aws_s3_bucket_versioning.images`):** `Enabled`.
- **Encryption (`aws_s3_bucket_server_side_encryption_configuration.images`):** `AES256` (SSE-S3).
- **Public Access Block (`aws_s3_bucket_public_access_block.images`):** All four settings `true` (`block_public_acls`, `block_public_policy`, `ignore_public_acls`, `restrict_public_buckets`).
- **Ownership Controls (`aws_s3_bucket_ownership_controls.images`):** `BucketOwnerEnforced` (ACLs disabled; no public bucket policies).

### Backend & Frontend Implementation (IMPLEMENTED & UNIT-TESTED WITH MOCKED `boto3`)
- **Upload Endpoint (`POST /api/v1/uploads/images` in [backend/app/api/uploads.py](file:///c:/Users/Dell/Aiu-findit/backend/app/api/uploads.py)):**
  - Requires `get_current_user` (`STUDENT` or `STAFF`).
  - Reads multipart `file` in `64 KB` chunks up to a strict `5 MB` limit (`413` if exceeded, `400` if empty).
  - Verifies actual JPEG (`\xff\xd8\xff`), PNG (`\x89PNG\r\n\x1a\n`), or WebP (`RIFF...WEBP`) magic bytes and declared `Content-Type` (`415` on mismatch).
  - Generates server-controlled keys `items/{current_user.id}/{uuid}.{ext}` (ignoring client filenames) and uploads via `upload_image_bytes` ([backend/app/services/s3_service.py](file:///c:/Users/Dell/Aiu-findit/backend/app/services/s3_service.py)) without any public ACL.
  - Item creation/update (`backend/app/api/items.py`) validates that attached `image_key` values match the server format and belong to the uploading user (`403` on another user's key).
- **Presigned GET URLs (`generate_presigned_get_url` in `s3_service.py`):** Generates short-lived presigned URLs (`S3_PRESIGNED_URL_EXPIRE_SECONDS`, validated `1..3600`, default `300`). *(Note: Backend helper is implemented and tested; exposing presigned GET URLs to the frontend for rendering uploaded images is a follow-up step.)*
- **Credential Hygiene:** `boto3.client("s3", region_name=...)` uses the default AWS credential chain (`LabInstanceProfile` on EC2). No AWS access keys are stored in code, `.env`, or Docker images. Actual live S3 uploads depend on deploying the bucket and verifying `LabInstanceProfile` S3 permissions.

---

## F. EBS Storage Architecture (TERRAFORM-DEFINED — NOT DEPLOYED)

### Terraform Design ([storage.tf](file:///c:/Users/Dell/Aiu-findit/infrastructure/terraform/storage.tf), [compute.tf](file:///c:/Users/Dell/Aiu-findit/infrastructure/terraform/compute.tf))
- **Why persistent storage is required:** Container filesystems are ephemeral; storing PostgreSQL data on a separate EBS volume ensures records survive container recreation, image rebuilds, and EC2 reboots.
- **Volume (`aws_ebs_volume.pgdata`):** `20` GiB (`var.ebs_volume_size_gb`, validated `8..100`), `gp3` (`var.ebs_volume_type`), `encrypted = true`, and `availability_zone = aws_subnet.public.availability_zone` (guaranteed to match `aws_instance.app`).
- **Attachment (`aws_volume_attachment.pgdata`):** Attaches `aws_ebs_volume.pgdata.id` to `aws_instance.app.id` at requested device `/dev/sdf`.
- **Integration with `compose.prod.yaml`:** Mounts `/mnt/pgdata:/var/lib/postgresql/data` with `PGDATA: /var/lib/postgresql/data/pgdata` so ext4's `lost+found/` directory does not block PostgreSQL's initial `initdb`.

### Pending Manual Disk Preparation on EC2 (Not Yet Executed)
After `terraform apply` and SSH login (`ec2-user@<ec2_public_ip>`):
1. Identify the attached Nitro NVMe device (typically `/dev/nvme1n1` for `/dev/sdf`) using `lsblk`.
2. Verify it has no existing filesystem (`sudo file -s /dev/<device>`); format **only on first setup** with `sudo mkfs.ext4 /dev/<device>`.
3. Create `/mnt/pgdata` (`sudo mkdir -p /mnt/pgdata`) and mount it (`sudo mount /dev/<device> /mnt/pgdata`).
4. Obtain the filesystem UUID via `sudo blkid /dev/<device>` and append a `UUID=<uuid> /mnt/pgdata ext4 defaults,nofail 0 2` entry to `/etc/fstab`, then test with `sudo mount -a`.

---

## G. Docker and Local Deployment

### Container Architecture
- **Root [.dockerignore](file:///c:/Users/Dell/Aiu-findit/.dockerignore):** Applied to both builds (`context: .`), excluding `.git`, `.github`, `.env` / `**/.env` (while keeping `!**/.env.example`), `**/.venv`, `frontend/node_modules`, `frontend/dist`, `__pycache__`, and Terraform state/tfvars.
- **Backend ([docker/backend.Dockerfile](file:///c:/Users/Dell/Aiu-findit/docker/backend.Dockerfile)):** `python:3.10-slim`, installs `backend/requirements.txt`, copies only `alembic.ini`, `migrations/`, and `app/` (never `.env`), creates and runs as non-root `appuser`, exposes `8000`, starts `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
- **Frontend ([docker/frontend.Dockerfile](file:///c:/Users/Dell/Aiu-findit/docker/frontend.Dockerfile)):** Multi-stage build — Stage 1 (`node:20-alpine`) runs `npm ci && npm run build`; Stage 2 (`nginx:1.27-alpine`) copies `/app/dist` to `/usr/share/nginx/html` and [docker/nginx.conf](file:///c:/Users/Dell/Aiu-findit/docker/nginx.conf) to `/etc/nginx/conf.d/default.conf`, exposing port `80`.
- **Nginx ([docker/nginx.conf](file:///c:/Users/Dell/Aiu-findit/docker/nginx.conf)):** Serves React SPA (`try_files $uri $uri/ /index.html`), sets `client_max_body_size 6m`, adds `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `Permissions-Policy` headers with `always`, and proxies `/api/` to `http://backend:8000/api/`.

### Local vs. Production Compose Comparison

| Feature | Local ([compose.yaml](file:///c:/Users/Dell/Aiu-findit/compose.yaml)) | Production ([compose.prod.yaml](file:///c:/Users/Dell/Aiu-findit/compose.prod.yaml)) |
| --- | --- | --- |
| `db` host ports | `127.0.0.1:5432:5432` (localhost only) | **None** (internal Docker network only) |
| `db` storage | Named volume `postgres_data` | EBS host bind mount `/mnt/pgdata` (`PGDATA=/var/lib/postgresql/data/pgdata`) |
| `db` env vars | `env_file: ./backend/.env` | Explicit least-privilege `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` (required interpolation) + `PGDATA` |
| `backend` | Internal `expose: ["8000"]`, `POSTGRES_HOST: db`, Python `urllib` healthcheck on `/health` | Same |
| `frontend` | `ports: ["80:80"]`, `depends_on: backend: service_healthy`, `wget` healthcheck | Same |
| Migrations | Explicit `alembic upgrade head` (never auto-run on container startup) | Same |

### Verified Local Commands (PowerShell / Bash)

```bash
# 1. Create local backend/.env from example (first time only)
cp backend/.env.example backend/.env

# 2. Validate Compose configuration without starting containers
docker compose -f compose.yaml config -q

# 3. Build and start all three services
docker compose up -d --build

# 4. Apply Alembic database migrations explicitly
docker compose exec backend alembic upgrade head

# 5. Check running container health
docker compose ps

# 6. Stop containers while preserving the postgres_data volume
docker compose down
```

---

## H. Vertical Slice Demonstration

The implemented end-to-end vertical slice spans React (`frontend/src/`), FastAPI (`backend/app/api/`), SQLAlchemy 2.0 (`backend/app/models/`), and PostgreSQL (`alembic` head `60e2f8b80bac`):

| Step | User Action | Implemented API Endpoint | Auth / Role | Result |
| --- | --- | --- | --- | --- |
| 1 | Student registers | `POST /api/v1/auth/register` | Public | Creates `User` with Argon2 hash and forced `UserRole.STUDENT` (`201`). |
| 2 | Student / Staff logs in | `POST /api/v1/auth/login` | Public | Verifies Argon2 hash + `is_active`, returns Bearer JWT (`sub`, `role`, `iat`, `exp`). |
| 3 | Frontend restores profile | `GET /api/v1/auth/me` | Authenticated | Returns safe `UserResponse` (`id`, `full_name`, `email`, `role`, `is_active`, `created_at`). |
| 4 | Report Lost/Found item | `POST /api/v1/items` | Authenticated | Persists `Item` (`status=OPEN`, `created_by_user_id=current_user.id`) in PostgreSQL (`201`). |
| 5 | Browse & view item | `GET /api/v1/items`, `GET /api/v1/items/{item_id}` | Public | Lists newest-first with optional `item_type` & `status` filters; retrieves single item (`200` / `404`). |
| 6 | Submit ownership claim | `POST /api/v1/items/{item_id}/claims` | Authenticated | Creates `PENDING` claim on `FOUND` + `OPEN` items (`claimant_user_id=current_user.id`, `201`; `409` if ineligible). |
| 7 | Track own claims | `GET /api/v1/claims/my` | Authenticated | Returns only caller's claims (`claimant_user_id == current_user.id`), excluding legacy `NULL`s. |
| 8 | Staff reviews claim | `GET /api/v1/claims`, `PATCH /api/v1/claims/{claim_id}/review` | `STAFF` only | Approving atomically locks item/claim (`FOR UPDATE`), sets claim `APPROVED`, transitions item `OPEN -> CLAIMED`, and auto-rejects competing `PENDING` claims. |
| 9 | Mark item returned | `PATCH /api/v1/items/{item_id}/status` | `STAFF` only | Transitions `CLAIMED -> RETURNED` only if an `APPROVED` claim exists (`409` otherwise; direct `OPEN -> CLAIMED` blocked). |

**Image Upload Behavior:** `POST /api/v1/uploads/images` and `ReportItemPage.jsx` are implemented and verified with mocked `boto3` (`93`/`95` tests). When tested locally without `AWS_REGION` and `S3_BUCKET_NAME` configured, the backend safely returns `503 Service Unavailable` (`"Image storage is not configured."`).

---

## I. Security and Access Control

- **Authentication & Password Storage:** Argon2id via `pwdlib.PasswordHash.recommended()` (`backend/app/core/security.py`); signed HS256 JWTs (`PyJWT`) with `sub`, `role`, `iat`, `exp` and no hardcoded fallback `SECRET_KEY`; frontend stores JWT in `sessionStorage` (never `localStorage`, never stores passwords) and clears session on `401`.
- **RBAC & Ownership:** `STUDENT` and `STAFF` roles enforced via `get_current_user` and `require_staff` (`backend/app/api/deps.py`). Staff-only endpoints (`GET /claims`, `GET /items/{id}/claims`, `PATCH /claims/{id}/review`, `PATCH /items/{id}`, `PATCH /items/{id}/status`) return `401` unauthenticated and `403` for students. Frontend route guards in `App.jsx` mirror these restrictions for UX.
- **Database Integrity:** Partial unique index `uq_claims_one_approved_per_item` enforces at most one `APPROVED` claim per item on both PostgreSQL and SQLite; `db` has no public host ports in `compose.prod.yaml` and receives only PostgreSQL env vars (not `SECRET_KEY` or AWS vars).
- **Secure S3 Uploads:** Magic-byte validation (JPEG/PNG/WebP), MIME check, bounded `64 KB` chunk reads capped at `5 MB`, server-generated `items/{user_id}/{uuid}.{ext}` keys, cross-user `image_key` rejection (`403`), private S3 bucket with Block Public Access, SSE-S3 `AES256`, and IAM Instance Profile (`IMDSv2` + hop limit `2`).
- **Remaining Security Requirement — HTTPS/TLS:** Currently `docker/nginx.conf` and `security.tf` expose HTTP port `80` only for the initial university demonstration. Before real public production use, TLS termination (HTTPS on TCP `443` with a domain and certificate) must be added so passwords and JWTs are encrypted in transit.

---

## J. CI/CD and Validation Evidence

- **GitHub Actions ([.github/workflows/main.yml](file:///c:/Users/Dell/Aiu-findit/.github/workflows/main.yml)):** Triggers on `push` and `pull_request` to `main` on `ubuntu-latest` (`timeout-minutes: 20`). Sets up Python `3.10`, Node.js `20`, Terraform (`terraform_wrapper: false`), and FluentCI (`fluentci-io/setup-fluentci@next`), verifies `fluentci --version`, and runs `fluentci --check-update=false run`.
- **FluentCI Pipeline ([fluentci.toml](file:///c:/Users/Dell/Aiu-findit/fluentci.toml)):**
  1. `backend-tests` (`backend/`): installs `requirements.txt` and runs `python -m pytest -v` (95 tests).
  2. `frontend-build` (`frontend/`): runs `npm ci && npm run build`.
  3. `docker-compose-validate` (`.`): copies `backend/.env.example` to `backend/.env` if absent, then runs `docker compose -f compose.yaml config -q`.
  4. `terraform-validate` (`infrastructure/terraform/`): when `.tf` files exist, runs `terraform fmt -check -recursive`, `terraform init -backend=false`, and `terraform validate`.

### Latest Verified CI Run
- **Commit:** `9a2760c`
- **Workflow:** `AIU FindIt CI`
- **Result (user-verified):** **Success**
- **Duration:** `1m 14s`

> **Important:** CI performs static validation, unit/API tests, and builds only. It does **not** hold AWS credentials and does **not** run `terraform apply` or deploy infrastructure. Infrastructure provisioning remains a manual, explicitly approved Terraform operation.

---

## K. AWS Academy Learner Lab Constraints

- **Temporary Lab Sessions & Credentials:** Learner Lab sessions expire after a fixed duration; temporary `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and `AWS_SESSION_TOKEN` must be refreshed before any Terraform `plan`/`apply`.
- **`LabRole` / `LabInstanceProfile` Restrictions:** AWS Academy restricts `iam:CreateRole` and `iam:CreateInstanceProfile`, so Terraform attaches the pre-existing `LabInstanceProfile` instead of creating new IAM roles. **Action required:** Verify after deployment that `LabInstanceProfile` has `s3:PutObject` and `s3:GetObject` permissions on the created bucket.
- **Service & Budget Limits:** Learner Lab accounts have a strict credit budget and service allow-list; paid add-ons (NAT Gateway, RDS, Elastic IP, custom KMS keys) were intentionally avoided.
- **Stop vs. Terminate & Dynamic Public IP:** Stopping an EC2 instance preserves the instance and attached EBS data (and stops compute charges, though EBS storage still accrues minimal cost), but assigns a **new public IPv4 address** upon restart. Terminating the EC2 instance destroys the root volume (`delete_on_termination = true`) while the separate EBS volume persists unless destroyed by Terraform.

---

## L. Technical Risks and Mitigations

| Risk | Impact | Current Status | Mitigation / Next Action |
| --- | --- | --- | --- |
| **AWS Learner Lab IAM restrictions** | `LabInstanceProfile` may lack S3 permissions or block specific actions. | Unverified (not deployed) | Test `aws s3 ls` / upload from EC2 after `terraform apply`; document any lab limitation. |
| **Budget consumption** | Leaving EC2 running across idle days drains Learner Lab credits. | Mitigated by design | Use `t3.small` (no NAT/RDS/EIP); stop EC2 between lab sessions. |
| **EC2 resource limitations** | Docker image builds (Node/Python) on 2 GiB RAM (`t3.small`) could hit memory pressure. | Open | Monitor RAM during `docker compose build`; add swap file on EC2 or switch `instance_type` to `t3.medium` if allowed. |
| **Missing HTTPS / TLS** | Passwords and Bearer JWTs travel unencrypted over HTTP port `80`. | Open (documented) | Acceptable for initial demo; add domain + Let's Encrypt TLS on port `443` before real campus rollout. |
| **EBS mounting & persistence** | Formatting the wrong device destroys data; missing `/etc/fstab` breaks DB on reboot; ext4 `lost+found` blocks `initdb`. | Mitigated in design | Verify device with `lsblk`, use UUID in `/etc/fstab`, and keep `PGDATA=/var/lib/postgresql/data/pgdata` in `compose.prod.yaml`. |
| **S3 permissions & orphan objects** | Failed S3 uploads return `502`; abandoned uploads leave unreferenced objects. | Handled safely in API | Verify `LabInstanceProfile` S3 access on EC2; add S3 lifecycle rule or cleanup job in a future phase. |
| **Temporary AWS credentials** | Expired session tokens interrupt Terraform `plan`/`apply`. | Operational | Refresh credentials from AWS Academy Learner Lab portal immediately before running Terraform. |
| **Dynamic EC2 public IP** | EC2 restart changes public IP, requiring `CORS_ORIGINS` update in `backend/.env`. | Operational | Update `CORS_ORIGINS` on EC2 after restart (or use relative `/api/` via Nginx, which avoids cross-origin calls). |
| **No NAT Gateway for private subnet** | Private subnet has no outbound internet access. | Intentional | Primary deployment places EC2 in public subnet; private subnet is reserved only. |
| **Terraform local state protection** | Losing `terraform.tfstate` orphans AWS resources; committing it leaks metadata. | Mitigated | `*.tfstate*` is gitignored; back up state securely outside Git during the lab. |
| **Database backup & recovery** | No automated backup schedule for PostgreSQL on EBS yet. | Open | Use periodic `pg_dump` or EBS snapshots (if allowed by Learner Lab) before final demo. |

---

## M. Milestone B Acceptance Checklist

| # | Milestone B Requirement | Status | Actual Evidence Available | What Is Still Missing |
| --- | --- | --- | --- | --- |
| 1 | Working local multi-container system | **Completed** | `compose.yaml` (`db`, `backend`, `frontend`), `docker/backend.Dockerfile`, `docker/frontend.Dockerfile`, `docker/nginx.conf`, `.dockerignore`, `docker compose -f compose.yaml config -q` passing in CI (`9a2760c`). | Live screenshot/log of all 3 containers running together on local Docker Desktop (if required for presentation). |
| 2 | Initial Dockerfile and Compose file | **Completed** | `docker/backend.Dockerfile` (non-root `python:3.10-slim`), `docker/frontend.Dockerfile` (multi-stage `node:20-alpine` -> `nginx:1.27-alpine`), `compose.yaml`, and standalone `compose.prod.yaml`. | None. |
| 3 | Evidence of EC2 / VPC setup | **Partially Completed** | Terraform IaC files (`versions.tf`, `variables.tf`, `network.tf`, `security.tf`, `storage.tf`, `compute.tf`, `outputs.tf`) validated in CI (`terraform fmt`, `init -backend=false`, `validate`). | Running `terraform plan` & `terraform apply` in AWS Academy Learner Lab and capturing live AWS Console evidence (VPC, subnets, EC2, EBS, S3). |
| 4 | Small vertical slice demonstrating data creation/retrieval | **Completed** | Full auth + items + claims + review + status workflow across FastAPI + PostgreSQL + React, verified by 95 passing `pytest` tests and passing `npm run build` in CI (`9a2760c`). | Live demo on the deployed EC2 instance (plus optional frontend "Mark as Returned" button and presigned GET image rendering). |
| 5 | Remaining access restrictions and technical risks | **Completed** | Documented in Sections I, K, and L of this checkpoint document and in `docs/architecture.md`. | Post-deployment verification of `LabInstanceProfile` S3 permissions. |

### Final Milestone Readiness Assessment
**Locally & CI Ready; AWS Deployment Pending.** All application code, Dockerfiles, Compose configurations, Terraform IaC, automated tests (95 passing), and CI pipelines (`9a2760c` green) are complete. To mark Requirement #3 ("Evidence of EC2/VPC setup") as fully completed, the team must execute the controlled Terraform deployment in AWS Academy Learner Lab and capture live AWS Console and endpoint verification evidence.

---

## N. Remaining Work and Next Steps

### 1. Before AWS Deployment
- Review this checkpoint document and verify all local variables in gitignored `infrastructure/terraform/terraform.tfvars` (`admin_cidr`, unique `s3_bucket_name`, `key_name = "vockey"`).
- Prepare the evidence checklist (AWS Console views for VPC, subnets, Security Group, EC2, EBS volume, S3 bucket, and live app UI).
- Ensure local Docker Desktop validation screenshot/smoke test is captured if needed.

### 2. During AWS Deployment (Manual, Explicitly Approved)
1. Start AWS Academy Learner Lab and export fresh temporary AWS credentials in the shell.
2. From `infrastructure/terraform/`, run `terraform plan` and review every resource to be created.
3. Obtain explicit approval, then run `terraform apply`.
4. Verify created VPC, public/private subnets, Security Group (`80` & `22` only), EC2 instance, EBS attachment, and S3 bucket in the AWS Console.
5. SSH into EC2 (`ec2-user@<ec2_public_ip>`), install Docker & Docker Compose plugin, identify the EBS device (`lsblk`), format (`mkfs.ext4`), mount at `/mnt/pgdata`, and add its UUID to `/etc/fstab`.
6. Clone the repo, create production `backend/.env` (strong `POSTGRES_PASSWORD`, random `SECRET_KEY`, `APP_ENV=production`, `DEBUG=false`, `AWS_REGION`, `S3_BUCKET_NAME`, no AWS keys).
7. Start the stack: `docker compose --env-file ./backend/.env -f compose.prod.yaml up -d --build`.
8. Apply migrations: `docker compose --env-file ./backend/.env -f compose.prod.yaml exec backend alembic upgrade head`.
9. Verify application connectivity on `http://<ec2_public_ip>`, confirm port `5432` is unreachable externally, test S3 upload via `LabInstanceProfile`, and verify DB persistence across container restart.

### 3. Before Final Presentation
- Capture AWS Console screenshots (VPC, subnets/route tables, Security Group, EC2 instance details/IMDSv2, EBS attachment, S3 bucket).
- Rehearse the live vertical slice demo (register -> login -> report item -> browse -> submit claim -> staff approve -> verify status & persistence).
- Present the documented Learner Lab constraints, HTTP-only limitation (pending TLS), and future roadmap (presigned GET image preview, "Mark as Returned" UI button, orphan S3 cleanup).
