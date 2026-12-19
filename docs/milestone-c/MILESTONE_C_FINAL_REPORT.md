# AIU FindIt — Cloud Computing Capstone Final Report (Milestone C)

**Course:** CSE363 — Cloud Computing Project  
**Project Title:** AIU FindIt — Campus Lost-and-Found Platform  
**Cloud Platform:** Amazon Web Services (`us-east-1`, AWS Academy Learner Lab)  
**Repository:** https://github.com/yousef00khaled/Aiu-findit  
**Submission Milestone:** Milestone C — Final Submission (Week 14)  
**Verification Date:** December 19, 2026  

---

## 1. Title Page & Executive Summary

**AIU FindIt** is a containerized, cloud-deployed campus lost-and-found web platform built for university students and staff. The system was designed, provisioned with Infrastructure as Code (Terraform), containerized using Docker Compose, verified on a live Amazon EC2 deployment in `us-east-1`, and validated through automated tests, AWS CLI scripts, and operational failure/recovery experiments.

**Milestone C Verification Snapshot (December 19, 2026):**
- **8 of 8 tests passed (`T1`, `T2`, `T3`, `T4`, `T5`, `T6`, `T7`, `T8`)** with live EC2, Docker, EBS, S3, Network, and IAM evidence.
- **T5 (Recovery) — PASS:** EBS snapshot `snap-07deb358379e8a460` (`vol-07dec23aa2ac05d94`, 20 GiB) was restored to temporary volume `vol-08e911297637a038e` (`/dev/sdg` → `/dev/nvme2n1`), mounted read-only at `/mnt/pgdata-restore`, and verified to contain the intact PostgreSQL data-directory structure (`PG_VERSION`, `base/`, `global/`, `pg_wal/`). The restored PostgreSQL service was not started, and the production volume (`/mnt/pgdata`) remained untouched.
- **T6 (Network Security & IAM) — PASS:** Network boundaries passed (`80` allowed; `5432` and `8000` blocked), IAM role identity and allowed S3/IAM operations passed (`assumed-role/LabRole/i-0567a7e6f2444cdc6`, `head-bucket`, `s3 ls`, `iam get-role`, S3 Delete Marker under versioning), and the non-destructive IAM denied-permission test (`aws organizations describe-organization --output json`) returned the expected `AccessDeniedException`.

---

## 2. Project Overview

### 2.1 Problem Statement
Campus lost-and-found workflows frequently rely on informal social-media posts or manual desk logs, making it difficult for students to search found belongings, submit verifiable ownership claims, or track whether an item has been returned.

### 2.2 Application Scope & User Workflows
AIU FindIt provides a centralized web platform with role-based access control (`STUDENT` and `STAFF`) supporting four core workflows:
1. **Authentication & Accounts:** Students register and sign in securely using Argon2 password hashing and JWT Bearer tokens.
2. **Item Reporting & Browsing:** Authenticated users report `LOST` or `FOUND` items with optional JPEG/PNG/WebP photos (up to 5 MB) stored in private Amazon S3 and displayed via 300-second presigned GET URLs; anyone can browse and filter listings.
3. **Claim Submission & Tracking:** Authenticated users submit ownership claims on `OPEN` `FOUND` items and monitor their submissions under **My Claims**.
4. **Staff Review & Return Lifecycle:** Staff review pending claims in the **Staff Review** dashboard; approving a claim moves the item to `CLAIMED`, automatically rejects competing pending claims, and enables staff to mark the item `RETURNED` upon handover.

### 2.3 Technology Stack
- **Frontend:** React + Vite, served in production by Nginx (`nginx:1.27-alpine`) with reverse proxying (`/api/`) and baseline HTTP security headers.
- **Backend:** Python 3.10 + FastAPI (`python:3.10-slim`, non-root `appuser`), SQLAlchemy 2.0, Alembic migrations, PyJWT, `pwdlib` (Argon2), and `boto3`.
- **Database:** PostgreSQL 16 (`postgres:16-alpine`) persisted on a dedicated encrypted 20 GiB EBS `gp3` volume.
- **Cloud & IaC:** AWS (`us-east-1`) — VPC, EC2, EBS, S3, IAM (`LabRole`), defined with Terraform (`infrastructure/terraform/`).
- **CI & Automation:** GitHub Actions + FluentCI (`fluentci.toml`), plus read-only AWS CLI verification (`scripts/milestone-c-check.sh`).

---

## 3. Architecture and Deployment

### 3.1 Deployed AWS Architecture
The live deployment runs on a single Linux EC2 instance (`i-0567a7e6f2444cdc6`, `t3.small`, Amazon Linux 2023) in a custom VPC public subnet (`10.0.1.0/24`, AZ `us-east-1f`), with a reserved private subnet (`10.0.2.0/24`, local routes only, no NAT Gateway) and a private Amazon S3 bucket (`aiu-findit-images-eg`) outside the VPC.

```mermaid
flowchart TB
    User["Internet Users<br/>HTTP :80 | Admin SSH :22"] --> IGW["Internet Gateway"]
    subgraph VPC["AWS VPC (10.0.0.0/16) — us-east-1"]
        subgraph Pub["Public Subnet (10.0.1.0/24, us-east-1f)"]
            subgraph SG["Security Group: aiu-findit-app-sg (Allow 80, Admin 22; Block 8000, 5432)"]
                subgraph EC2["EC2 i-0567a7e6f2444cdc6 (t3.small, AL2023, IMDSv2 Hop 2, LabRole)"]
                    FE["Frontend: React + Nginx (:80)"] -->|"/api/"| BE["Backend: FastAPI (:8000 internal)"]
                    BE -->|"SQL"| DB["PostgreSQL 16 (:5432 internal)"]
                end
                DB -->|"/mnt/pgdata"| DataEBS["EBS 20 GiB gp3 (vol-07dec23aa2ac05d94)"]
                EC2 --- RootEBS["Root EBS 20 GiB gp3 (vol-081cb2526e928e516)"]
            end
        end
        Priv["Private Subnet (10.0.2.0/24) — RESERVED / PLANNED<br/>Local routes only, No IGW, No NAT Gateway"]
    end
    IAM["IAM Role: LabRole (No Hardcoded Keys)"] -.-> EC2
    BE -.->|"boto3 PutObject / Presign (300s)"| S3["Amazon S3: aiu-findit-images-eg<br/>Private | Block Public Access | Versioning | AES256"]
```

*(A high-resolution vector version is provided in [`docs/milestone-c/architecture-diagram.svg`](./architecture-diagram.svg) and [`docs/milestone-c/architecture-diagram.md`](./architecture-diagram.md).)*

### 3.2 Deployed Resource Inventory & Security Boundaries
- **VPC & Routing:** Custom VPC `10.0.0.0/16`, Public Subnet `10.0.1.0/24` (`0.0.0.0/0` → Internet Gateway), Reserved Private Subnet `10.0.2.0/24` (local VPC routes only).
- **Security Group (`aiu-findit-app-sg`):** Allows inbound TCP `80` (`0.0.0.0/0`) and TCP `22` (restricted to `admin_cidr`). Outbound traffic is allowed for S3 API calls, OS updates, and image pulls. Ports `8000` and `5432` have **no** inbound rules and are not published on the host.
- **IAM Permission Matrix & Role-Based Access Model (R3):** The EC2 instance attaches `LabInstanceProfile` (`LabRole`) with IMDSv2 required (`hop_limit = 2`), so both `boto3` (inside `aiu-findit-backend`) and the AWS CLI automatically obtain short-lived, rotated STS credentials—avoiding any static AWS access keys on EC2, in `backend/.env`, in Docker images, or in Git.

| Actor / Principal | Mechanism | Required / Observed Permissions | Credential Handling |
| :--- | :--- | :--- | :--- |
| **EC2 Workload (`backend` + AWS CLI)** | `LabInstanceProfile` (`LabRole`) via IMDSv2 (`hop_limit = 2`) | `s3:PutObject`, `s3:GetObject`, `s3:ListBucket` on `aiu-findit-images-eg`; read-only `sts:GetCallerIdentity`, `ec2:Describe*`, `s3:GetBucket*` | Temporary IMDSv2 credentials only; **no static keys** |
| **Students / Campus Users** | Application JWT + 300s S3 presigned GET URLs | HTTP `80` access to Nginx; read-only time-limited access to authorized item images | Never receive AWS credentials |
| **Project Administrators** | Learner Lab temporary credentials + SSH key pair | Terraform provisioning, SSH administration (`admin_cidr` only), EBS setup | Temporary session credentials; `.env` & `*.tfvars` gitignored |

---

## 4. Implementation Details

- **EC2 Compute & Bootstrap (`infrastructure/terraform/compute.tf`):** Uses the latest official Amazon Linux 2023 `x86_64` AMI on `t3.small` with IMDSv2 required (`http_put_response_hop_limit = 2` so Docker containers can obtain IAM role credentials). A non-secret `user_data` script installs Docker Engine, Git, and the Docker Compose v2 CLI plugin (`v2.32.4`), creates `/opt/aiu-findit` and `/mnt/pgdata`, and clones the repository without embedding any secrets or auto-formatting disks.
- **EBS Storage (`storage.tf`, `docs/EC2_EBS_SETUP.md`):** A separate encrypted 20 GiB `gp3` EBS volume (`vol-07dec23aa2ac05d94`) in `us-east-1f` is attached at `/dev/sdf` (exposed as a Nitro NVMe device), formatted as `ext4`, mounted at `/mnt/pgdata` with UUID persistence in `/etc/fstab`, and bind-mounted into `aiu-findit-db` with `PGDATA=/var/lib/postgresql/data/pgdata` (preventing `ext4`'s `lost+found/` directory from blocking `initdb`).
- **Amazon S3 (`storage.tf`, `backend/app/services/s3_service.py`):** Bucket `aiu-findit-images-eg` enforces all four Block Public Access settings, `BucketOwnerEnforced` ownership, AES256 server-side encryption, and S3 Versioning. Uploads validate actual magic bytes (JPEG, PNG, WebP) with a strict 5 MB streaming limit, store server-generated keys (`items/{user_id}/{uuid}.{ext}`), and serve previews via 300-second presigned GET URLs with graceful degradation if S3 is unavailable.
- **Docker Engineering (`docker/`, `compose.prod.yaml`):**
  - *Quality Improvement 1 — Multi-Stage Frontend Build:* `docker/frontend.Dockerfile` builds the Vite bundle in `node:20-alpine` and copies only static assets into `nginx:1.27-alpine`, excluding Node.js and `node_modules` from production.
  - *Quality Improvement 2 — Non-Root Backend & Root `.dockerignore`:* `docker/backend.Dockerfile` runs Uvicorn as non-root `appuser`, and root `.dockerignore` excludes `.env`, `.git`, `.venv`, and `node_modules` from build contexts.
  - *Quality Improvement 3 — Health-Based Startup & Least-Privilege Env Passing:* `compose.prod.yaml` uses `depends_on: condition: service_healthy`, passes only `POSTGRES_USER`/`POSTGRES_PASSWORD`/`POSTGRES_DB` to `db`, and keeps `backend` and `db` on an internal Compose network.
- **Automated Testing & CI:** 98 backend `pytest` unit/API tests pass locally, Vite production build passes (`416ms`), and `.github/workflows/main.yml` + `fluentci.toml` validate backend tests, frontend build, both `compose.yaml` and `compose.prod.yaml`, and Terraform `fmt`/`validate`.

---

## 5. Milestone C Test Results (T1–T8)

Full step-by-step records appear in [`docs/milestone-c/test-results.md`](./test-results.md). All deployed tests below were executed on **December 19, 2026** against `i-0567a7e6f2444cdc6` (`32.198.86.79`).

| ID | Goal | Input / Steps | Expected Result | Actual Result | Status | Date | Evidence Reference |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **T1** | External reachability & full user workflow | Open `http://32.198.86.79`, login as Student, create Lost item (`Backpack`) with photo, browse list, open `Airpods` details | Site loads; item created, listed with image, details + claim form open | All steps succeeded; both `Backpack` & `Airpods` rendered with S3 presigned images | **PASS** | Dec 19, 2026 | `TEST Project/T1 – Reachability/` (4 screenshots) |
| **T2** | Multi-container cooperation, health & logs | Run `compose.prod.yaml ps`, `wget http://backend:8000/health` from frontend, SQLAlchemy `SELECT 1` from backend, inspect logs | 3 containers `healthy`; HTTP `200`; `SELECT 1` returns `1`; clean logs | All 3 containers `Up 52m (healthy)`; `wget` returned `200 OK`; `SELECT 1` returned `1`; logs verified | **PASS** | Dec 19, 2026 | `TEST Project/T2 – Container Cooperation/` (4 screenshots) |
| **T3** | Database persistence across container recreation | Run `SELECT COUNT(*) FROM items;`, run `--force-recreate db`, re-run `SELECT COUNT(*)` | Count remains `2` after DB container recreation | Count remained `2` before and after `aiu-findit-db` recreated (`0.6s`) on `/mnt/pgdata` | **PASS** | Dec 19, 2026 | `TEST Project/T3 – Persistence/Screenshot 2026-12-19 153813.png` |
| **T4** | S3 protection, versioning & presigned URLs | Check versioning, Block Public Access, AES256, upload 2 versions of test object, `curl` direct URL, open 300s presigned URL | Versioning `Enabled`, all 4 BPA `true`, direct URL `403`, presigned URL loads image | All CLI checks passed; direct URL returned `403`; presigned URL loaded image; 2-version retention confirmed by user | **PASS** *(see note)* | Dec 19, 2026 | `TEST Project/T4 – Storage Protection/` (6 screenshots) |
| **T5** | EBS snapshot & read-only restore verification | Create snapshot `snap-07deb358379e8a460` of `vol-07dec23aa2ac05d94`; restore to temporary volume `vol-08e911297637a038e` in `us-east-1f`; attach `/dev/sdg` → `/dev/nvme2n1`; mount read-only at `/mnt/pgdata-restore`; inspect `/mnt/pgdata-restore/pgdata` | Restored volume mounts read-only without affecting `/mnt/pgdata` and contains PostgreSQL cluster files | Snapshot `completed` (100%, 20 GiB); `vol-08e911297637a038e` matched by SERIAL (`vol08e911297637a038e`, `ext4`), mounted read-only (`ro,relatime,seclabel,norecovery`); `PG_VERSION`, `base/`, `global/`, `pg_wal/` all **FOUND** *(restored DB service not started; detachment not yet verified)* | **PASS** | Dec 19, 2026 | `TEST Project/T5 – Recovery (Backup & Restore)/` + verified CLI restore evidence |
| **T6** | Network isolation & IAM role verification | External PowerShell `Test-NetConnection` on ports `80`, `5432`, `8000`; EC2 `LabRole` checks (`sts get-caller-identity`, `s3api head-bucket`, `s3 ls`, `iam get-role`, S3 delete on `milestone-c/iam-denied-test.txt`, and `aws organizations describe-organization --output json`) | Port `80` open; `5432` & `8000` blocked; `LabRole` assumed & S3 allowed; unauthorized IAM action returns `AccessDeniedException` | **Network: PASS** (`80` `True`; `5432`, `8000` `False`). **IAM Allowed: PASS** (`assumed-role/LabRole/i-0567a7e6f2444cdc6`, `head-bucket`, `s3 ls`, `iam get-role` succeeded; S3 delete was **ALLOWED** and created a Delete Marker via versioning). **IAM Denied: PASS** (`aws organizations describe-organization --output json` returned expected `AccessDeniedException`) | **PASS** | Dec 19, 2026 | `TEST Project/T6 – Network Security & IAM/` (2 screenshots) + verified CLI outputs |
| **T7** | Read-only AWS CLI automation | Run `scripts/milestone-c-check.sh` on EC2 using IAM role | All 5 checks across STS, EC2, EBS, S3 pass with 0 failures | `Passed checks: 5`, `Failed checks: 0`, `Overall result: PASS` (2 attached 20 GiB volumes observed) | **PASS** | Dec 19, 2026 | `TEST Project/T7 – AWS CLI Automation/` (2 screenshots) |
| **T8** | Operational failure & recovery | Stop `aiu-findit-frontend`, verify stopped state, restart, time until HTTP `200` | Outage verified; service recovers to HTTP `200` quickly | Initial `HTTP 200` → stopped verified → restarted → `HTTP 200` in **2 seconds** | **PASS** | Dec 19, 2026 | `TEST Project/T8 – Operational Failure & Recovery/Screenshot 2026-12-19 170534.png` |

---

## 6. Engineering Decisions (Summary of 3 Required Decisions)

Full decision records with comparison matrices and citations are documented in [`docs/milestone-c/engineering-decisions.md`](./engineering-decisions.md).

1. **Decision 1 — Compute Architecture (`Amazon EC2 + Docker Compose` vs. `ECS Fargate` vs. `Elastic Beanstalk`):**
   Selected **Amazon EC2 (`t3.small`) + Docker Compose** `[Engineering Judgment]` for full IaaS visibility (VPC, SG, EBS mounts, IMDSv2), compatibility with Learner Lab's `LabInstanceProfile` `[Measured]`, and low cost (~\$6.43/mo Learner Lab vs. \$25–\$50+/mo Fargate + ALB + RDS `[Estimated]`). Trade-off: single-host SPOF and manual scaling.
2. **Decision 2 — Database & Storage Architecture (`PostgreSQL on EBS + S3 Images` vs. `Amazon RDS + S3` vs. `S3 for Active DB`):**
   Selected **dedicated encrypted 20 GiB `gp3` EBS (`/mnt/pgdata`) for PostgreSQL + private versioned S3 (`aiu-findit-images-eg`) for images** `[Engineering Judgment]`. EBS provides POSIX random block I/O (surviving container recreation in `T3` `[Measured]`), while S3 provides private HTTP object storage with 300s presigned URLs (`T4` `[Measured]`) at <\$0.05/mo `[Estimated]`. Trade-off: manual snapshots/restore (`T5`) and single-AZ EBS binding.
3. **Decision 3 — Container Deployment Architecture (`Multi-Container Compose` vs. `Single Combined Container` vs. `Managed Orchestration/EKS`):**
   Selected **three cooperating containers via Docker Compose (`compose.prod.yaml`)** `[Engineering Judgment]`. Isolates Nginx, non-root FastAPI, and internal-only PostgreSQL (`T2`, `T6` `[Measured]`), supports independent restarts (`T3`: DB recreated in `0.6s`; `T8`: frontend recovered in `2s` `[Measured]`), and avoids EKS's ~\$73/mo control-plane cost `[Estimated]`.

---

## 7. Measured Experiment: Frontend Failure & Recovery (T8)

- **Environment:** EC2 `i-0567a7e6f2444cdc6` (`t3.small`, Amazon Linux 2023), `compose.prod.yaml` stack running on `localhost:80`.
- **Procedure (Executed December 19, 2026):**
  1. Verified baseline: `curl -s -o /dev/null -w "HTTP %{http_code}\n" http://localhost` → **`HTTP 200`** `[Measured]`.
  2. Captured `START=$(date +%s)` and intentionally stopped the frontend: `sudo docker stop aiu-findit-frontend`.
  3. Verified outage: `sudo docker ps --filter name=aiu-findit-frontend` returned no running container `[Measured]`.
  4. Restarted the container (`sudo docker start aiu-findit-frontend`) and polled `http://localhost` every 1 second until HTTP `200` returned.
- **Result `[Measured]`:** Final HTTP status **`200`**; measured recovery time: **`2 seconds`** (`TEST Project/T8 – Operational Failure & Recovery/Screenshot 2026-12-19 170534.png`).
- **Interpretation:** Because Nginx serves pre-built static React assets with no runtime build step and independent of the backend/DB lifecycle, service recovery after a container crash/stop is near-instantaneous (2 seconds).

---

## 8. AWS CLI Automation

[`scripts/milestone-c-check.sh`](../../scripts/milestone-c-check.sh) implements five read-only verification checks spanning **STS, EC2, EBS, and S3** using `LabRole` with zero embedded credentials, strict error handling (`set -uo pipefail`), and configurable arguments (`INSTANCE_ID`, `BUCKET_NAME`, `AWS_REGION`). On December 19, 2026 (`T7`), all **5/5 checks passed**.

- **CLI Advantage over Console:** Repeatable, scriptable, deterministic exit codes across multiple services in one execution.
- **CLI Limitation vs. Console:** Requires memorizing subcommands/JMESPath queries and lacks visual topology diagrams or interactive metric graphs.

*(Full documentation: [`docs/milestone-c/aws-cli-automation.md`](./aws-cli-automation.md).)*

---

## 9. Monitoring and Operational Recovery

- **Health & Logs:** All three containers include built-in Docker health checks (`pg_isready`, FastAPI `/health`, Nginx `wget`) verified in `T2` alongside live container logs.
- **Safe Read-Only Compose Status Resolution (T8 Observation):** Plain `docker compose ps` returned empty because it defaults to `compose.yaml` (`aiu-findit`), whereas production runs under `compose.prod.yaml` (`aiu-findit-prod`), and `compose.prod.yaml` requires `--env-file` for `db` variable interpolation. To inspect status safely without exposing `backend/.env` or restarting services:
  ```bash
  sudo docker ps --filter "label=com.docker.compose.project=aiu-findit-prod"
  # or via Compose CLI using placeholder values for read-only ps:
  sudo docker compose --env-file ./backend/.env.example -f compose.prod.yaml ps
  ```
- **Resource Utilization (`docker stats`):** Live `docker stats --no-stream` capture is listed as recommended supplemental evidence before final presentation.

---

## 10. Cost Analysis (`us-east-1`)

Detailed pricing breakdown and cleanup checklist are in [`docs/milestone-c/cost-analysis.md`](./cost-analysis.md).

| Resource | Rate (`us-east-1`) `[Estimated]` | Learner Lab (~60 hrs/mo) | Always-On (730 hrs/mo) |
| :--- | :--- | :---: | :---: |
| EC2 `t3.small` (`i-0567a7e6f2444cdc6`) | \$0.0208/hr | \$1.25 | \$15.18 |
| Active EBS (2 × 20 GiB `gp3`: Root + PG) | \$0.08/GiB-mo | \$3.20 | \$3.20 |
| Temporary Recovery EBS (`vol-08e911297637a038e`, 20 GiB) | \$0.08/GiB-mo | \$1.60 | \$1.60 |
| EBS Snapshot (`snap-07deb358379e8a460`, ~0.51 GiB) | \$0.05/GiB-mo | \$0.03 | \$0.03 |
| Public IPv4 Address (in-use) | \$0.005/hr | \$0.30 | \$3.65 |
| S3 (`aiu-findit-images-eg`) & Data Transfer | ~0.1 GB + <5 GB egress (free tier) | < \$0.05 | < \$0.05 |
| **Estimated Monthly Total** | | **~\$6.43 / month** | **~\$23.71 / month** |

**Key Cost Controls:** No NAT Gateway (saves ~\$32.85/mo), no idle Elastic IP, and unmounting/detaching/deleting the temporary 20 GiB recovery volume (`vol-08e911297637a038e`) during cleanup saves \$1.60/mo. Full teardown steps are documented in [`cost-analysis.md`](./cost-analysis.md#4-cleanup-checklist-do-not-execute-until-after-final-demonstration).

---

## 11. Limitations and Future Improvements

1. **Learner Lab IAM Scope Limitation:** AWS Academy Learner Lab prevents creating custom fine-grained IAM policies, so `LabRole` allows `s3:DeleteObject` (mitigated by S3 Versioning Delete Markers); in production outside Learner Lab, a dedicated least-privilege EC2 IAM role scoped only to `s3:PutObject` and `s3:GetObject` on `aiu-findit-images-eg` should replace `LabRole`.
2. **T5 Full Service-Level Restore & Temporary Volume Cleanup:** T5 verified the restored PostgreSQL data-directory structure via a read-only mount (`/mnt/pgdata-restore`) without starting a second PostgreSQL service; temporary recovery volume `vol-08e911297637a038e` should be unmounted, detached, and deleted during cleanup.
3. **HTTPS / TLS:** Add a custom domain, port `443`, and TLS certificate (Let's Encrypt or ALB + ACM) before public campus use.
4. **High Availability & Managed DB:** Migrate PostgreSQL to Multi-AZ Amazon RDS in the private subnet and move stateless containers to ECS Fargate behind an ALB.
5. **Lifecycle & Startup Hardening:** Add an S3 lifecycle policy for noncurrent versions/orphan uploads and validate `SECRET_KEY` eagerly at FastAPI startup.

---

## 12. Conclusion

AIU FindIt demonstrates a complete, secure, reproducible multi-container cloud deployment on AWS. The application is live on EC2, isolated behind Security Groups and internal Docker networking, backed by persistent EBS storage (with verified read-only snapshot recovery in `T5`) and private versioned S3 image previews via IAM instance profiles (with verified allowed and denied authorization boundaries in `T6`), and validated by 98 automated backend tests, CI checks, and a 5/5 passing AWS CLI verification script. All **eight of eight Milestone C tests (`T1`–`T8`)** have **PASS** status.

---

## 13. References

1. AWS Documentation — *Amazon EC2 Instance Types & Pricing*: https://aws.amazon.com/ec2/pricing/on-demand/
2. AWS Documentation — *IAM Roles for Amazon EC2*: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-roles-for-amazon-ec2.html
3. AWS Documentation — *Restoring an Amazon EBS Volume from a Snapshot*: https://docs.aws.amazon.com/ebs/latest/userguide/ebs-restoring-volume.html
4. AWS Documentation — *Blocking Public Access to Amazon S3 Storage*: https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html
5. AWS Documentation — *Sharing Objects with Presigned URLs*: https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html
6. AWS Documentation — *Amazon ECS on AWS Fargate*: https://docs.aws.amazon.com/AmazonECS/latest/developerguide/AWS_Fargate.html
7. AWS Documentation — *Amazon RDS for PostgreSQL*: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_PostgreSQL.html
8. Docker Documentation — *Compose Overview & Networking*: https://docs.docker.com/compose/
9. Docker Documentation — *Best Practices for Writing Dockerfiles*: https://docs.docker.com/build/building/best-practices/
10. AWS Pricing Calculator: https://calculator.aws/

---

## 14. Evidence Index & Course Appendices

### 14.1 Milestone C Deliverable Files
- [`docs/milestone-c/MILESTONE_C_FINAL_REPORT.md`](./MILESTONE_C_FINAL_REPORT.md) — Final Submission Report (Markdown)
- [`docs/milestone-c/MILESTONE_C_FINAL_REPORT.pdf`](./MILESTONE_C_FINAL_REPORT.pdf) — Final Submission Report (PDF)
- [`docs/milestone-c/architecture-diagram.svg`](./architecture-diagram.svg) & [`architecture-diagram.md`](./architecture-diagram.md) — Deployed AWS Architecture Diagram
- [`docs/milestone-c/test-results.md`](./test-results.md) — Detailed T1–T8 Test Report
- [`docs/milestone-c/engineering-decisions.md`](./engineering-decisions.md) — Three Engineering Decisions
- [`docs/milestone-c/aws-cli-automation.md`](./aws-cli-automation.md) — AWS CLI Script Reference
- [`docs/milestone-c/cost-analysis.md`](./cost-analysis.md) — Monitoring, Cost Table & Cleanup Checklist
- [`docs/milestone-c/evidence-index.md`](./evidence-index.md) — Requirement-to-Evidence Checklist & 22-Screenshot Catalog
- [`scripts/milestone-c-check.sh`](../../scripts/milestone-c-check.sh) — Reusable Read-Only AWS CLI Verification Script

### 14.2 Individual Contribution Log (To Be Completed by Team of 6 Before Canvas Upload)

| Team Member | CSE363 Lead Area | Key Tasks Completed | Dates | Evidence / Commits |
| :--- | :--- | :--- | :--- | :--- |
| *(Member 1 Name)* | 1. Solution Architect / Researcher | Architecture, 3 engineering decisions, integration review | *(Dates)* | `docs/milestone-c/engineering-decisions.md` |
| *(Member 2 Name)* | 2. AWS Compute & Networking | VPC, subnets, IGW, SG, EC2 `t3.small` Terraform & verification | *(Dates)* | `infrastructure/terraform/network.tf`, `security.tf`, `compute.tf` |
| *(Member 3 Name)* | 3. Identity & Storage | IAM `LabRole`, EBS `/mnt/pgdata`, S3 versioning & presigned URLs | *(Dates)* | `storage.tf`, `s3_service.py`, `T3`–`T6` |
| *(Member 4 Name)* | 4. Docker & Deployment | Dockerfiles, Nginx proxy, `compose.yaml`, `compose.prod.yaml` | *(Dates)* | `docker/`, `compose.prod.yaml`, `T1`, `T2` |
| *(Member 5 Name)* | 5. Automation & Cost | `milestone-c-check.sh`, CI/FluentCI, monitoring & cost analysis | *(Dates)* | `scripts/milestone-c-check.sh`, `cost-analysis.md`, `T7` |
| *(Member 6 Name)* | 6. Testing & Documentation | T1–T8 verification, backend `pytest` suite, final report | *(Dates)* | `backend/tests/`, `docs/milestone-c/`, `T8` |

### 14.3 AI-Assistance Declaration (CSE363 Section 11)
Generative AI coding and documentation assistants were used to assist with boilerplate code review, Terraform/Docker configuration audits, test scaffolding, and technical documentation formatting. All architecture decisions, live AWS deployments, CLI executions, and verification tests (`T1`–`T8`) were reviewed, executed, and validated directly by the project team on our authorized AWS Academy Learner Lab environment.
