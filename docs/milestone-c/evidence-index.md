# AIU FindIt — Milestone C Requirement-to-Evidence Checklist & Evidence Index

This index maps every **CSE363 Milestone C requirement (R1–R8)** and **verification test (T1–T8)** to its exact implementation files and captured evidence, and explicitly separates **available evidence** from **missing/required evidence**.

---

## 1. Requirement-to-Evidence Matrix (CSE363 R1–R8)

| Req | Requirement Summary | Implementation Files | Evidence Available | Status |
| :---: | :--- | :--- | :--- | :--- |
| **R1** | EC2 compute, AMI/type rationale, bootstrap, SG rules, live endpoint | `infrastructure/terraform/compute.tf`, `security.tf`, `docs/EC2_DEPLOYMENT_GUIDE.md` | T1 screenshots (`http://32.198.86.79`), T7 `DescribeInstances` (`i-0567a7e6f2444cdc6`, `t3.small`, `us-east-1f`) | **Completed** |
| **R2** | Custom VPC (`10.0.0.0/16`), public & private subnets, IGW, 1 allowed + 2 blocked paths | `infrastructure/terraform/network.tf`, `security.tf`, `docs/milestone-c/architecture-diagram.svg` | T6 PowerShell `Test-NetConnection`: Port `80` allowed (`True`), Ports `5432` & `8000` blocked (`False`) | **Completed** *(VPC Console screenshot recommended)* |
| **R3** | IAM permission matrix, EC2 instance role (`LabRole`), no static keys, allowed + denied test | `infrastructure/terraform/compute.tf`, `backend/app/services/s3_service.py` | T6 `sts get-caller-identity` (`LabRole`), `s3api head-bucket`, `s3 ls`, `iam get-role`, S3 delete marker test (allowed), and non-destructive `aws organizations describe-organization --output json` (`AccessDeniedException`) | **Completed** |
| **R4** | Separate EBS volume mounted at `/mnt/pgdata`, survives container recreation, snapshot + restore | `infrastructure/terraform/storage.tf`, `compute.tf`, `compose.prod.yaml`, `docs/EC2_EBS_SETUP.md` | T3 DB container recreation (`count = 2` preserved on `vol-07dec23aa2ac05d94`); T5 snapshot `snap-07deb358379e8a460` restored to `vol-08e911297637a038e` (`/dev/sdg` → `/dev/nvme2n1`), mounted read-only at `/mnt/pgdata-restore`, verified `PG_VERSION`, `base/`, `global/`, `pg_wal/` | **Completed** *(read-only data-directory verification; restored DB not started)* |
| **R5** | Private S3 bucket, versioning, Block Public Access, presigned URLs, EBS vs. S3 rationale | `infrastructure/terraform/storage.tf`, `backend/app/services/s3_service.py`, `backend/app/api/items.py`, `uploads.py` | T4 screenshots: versioning `Enabled`, all 4 BPA `true`, AES256, direct URL `HTTP 403`, presigned URL working in UI/browser | **Completed** *(two-version same-key CLI screenshot recommended)* |
| **R6** | Multi-container Docker Compose, custom Dockerfiles, `.dockerignore`, `.env.example`, health checks, 2+ quality improvements | `docker/backend.Dockerfile`, `docker/frontend.Dockerfile`, `docker/nginx.conf`, `.dockerignore`, `compose.yaml`, `compose.prod.yaml`, `backend/.env.example` | T2 screenshots (`compose.prod.yaml ps` all `healthy`, `frontend -> backend`, `backend -> db SELECT 1`, logs), T8 recovery (`2s`), 98 passing `pytest` tests | **Completed** |
| **R7** | AWS CLI: ≥3 operations across ≥2 services, reusable script with error handling, no keys, CLI vs. Console analysis | `scripts/milestone-c-check.sh`, `docs/milestone-c/aws-cli-automation.md` | T7 screenshots (`5/5 PASS` across STS, EC2, EBS, S3) | **Completed** |
| **R8** | Monitoring/logs, failure/recovery demo, cost table (`us-east-1`), hidden charges, cleanup checklist | `docs/milestone-c/cost-analysis.md`, `docs/milestone-c/test-results.md` | T2 container logs, T8 frontend stop/start recovery (`2s`) | **Completed** *(`docker stats` screenshot recommended)* |

---

## 2. Complete Screenshot Inventory (`TEST Project/`)

| Test | Screenshot File | What It Proves |
| :---: | :--- | :--- |
| **T1** | `TEST Project/T1 – Reachability/Screenshot 2026-12-19 143313.png` | Live landing page at `http://32.198.86.79`, authenticated as student `yousef khaled` |
| **T1** | `TEST Project/T1 – Reachability/Screenshot 2026-12-19 143728.png` | Report Item form filled (`Backpack`, `Lost`, `Building 8`, `images (1).jpg` preview) |
| **T1** | `TEST Project/T1 – Reachability/Screenshot 2026-12-19 144057.png` | Browse Items displaying `Backpack` and `Airpods` with live S3 presigned image previews |
| **T1** | `TEST Project/T1 – Reachability/Screenshot 2026-12-19 144406.png` | Item Details page for `Airpods` with presigned image and Submit a Claim form |
| **T2** | `TEST Project/T2 – Container Cooperation/Screenshot 2026-12-19 144746.png` | `compose.prod.yaml ps`: all 3 containers `healthy`; only port `80` published |
| **T2** | `TEST Project/T2 – Container Cooperation/Screenshot 2026-12-19 144826.png` | `frontend` → `http://backend:8000/health` returns `HTTP/1.1 200 OK` over Compose network |
| **T2** | `TEST Project/T2 – Container Cooperation/Screenshot 2026-12-19 144927.png` | `backend` → PostgreSQL SQLAlchemy `SELECT 1` returns `1` |
| **T2** | `TEST Project/T2 – Container Cooperation/Screenshot 2026-12-19 145031.png` | Live container logs from `aiu-findit-db`, `aiu-findit-backend`, and `aiu-findit-frontend` |
| **T3** | `TEST Project/T3 – Persistence/Screenshot 2026-12-19 153813.png` | `SELECT COUNT(*) FROM items` = `2` before and after `--force-recreate db` |
| **T4** | `TEST Project/T4 – Storage Protection/Screenshot 2026-12-19 154125.png` | S3 `get-bucket-versioning` (`Enabled`), `get-public-access-block` (all `true`), `get-bucket-encryption` (`AES256`) |
| **T4** | `TEST Project/T4 – Storage Protection/Screenshot 2026-12-19 154138.png` | S3 `list-object-versions` showing version IDs for uploaded objects (part 1) |
| **T4** | `TEST Project/T4 – Storage Protection/Screenshot 2026-12-19 154206.png` | S3 `list-object-versions` showing version IDs for uploaded objects (part 2) |
| **T4** | `TEST Project/T4 – Storage Protection/Screenshot 2026-12-19 155646.png` | Presigned S3 URL opening item image directly in browser |
| **T4** | `TEST Project/T4 – Storage Protection/Screenshot 2026-12-19 155703.png` | Chrome DevTools Network tab showing presigned JPEG image responses (`8.1 kB`) |
| **T4** | `TEST Project/T4 – Storage Protection/Screenshot 2026-12-19 155720.png` | Unauthenticated `curl` to direct S3 URL returning HTTP `403` (blocked) |
| **T5** | `TEST Project/T5 – Recovery (Backup & Restore)/Screenshot 2026-12-19 161533.png` | AWS Console Snapshots: `snap-07deb358379e8a460` (`Aiu-Findit-S`, 20 GiB, 513.5 MiB, `Completed`) |
| **T5** | `TEST Project/T5 – Recovery (Backup & Restore)/Screenshot 2026-12-19 161701.png` | AWS Console Volumes showing original PostgreSQL volume (`vol-07dec23aa2ac05d94`) and root volume (`vol-081cb2526e928e516`) |
| **T5** | *(Verified CLI recovery evidence — see `test-results.md`)* | Temporary recovery volume `vol-08e911297637a038e` from `snap-07deb358379e8a460` attached at `/dev/sdg` → `/dev/nvme2n1`, mounted read-only at `/mnt/pgdata-restore` (`ro,relatime,seclabel,norecovery`), verified `PG_VERSION`, `base/`, `global/`, `pg_wal/` |
| **T6** | `TEST Project/T6 – Network Security & IAM/Screenshot 2026-12-19 162524.png` | PowerShell `Test-NetConnection`: Port `80` `True`; Ports `5432` & `8000` `False` (Network Security: **PASS**) |
| **T6** | `TEST Project/T6 – Network Security & IAM/Screenshot 2026-12-19 164903.png` | `aws iam get-role --role-name LabRole` succeeded from EC2 (IAM Allowed: **PASS**) |
| **T6** | *(Verified CLI outputs — see `test-results.md`)* | `sts get-caller-identity` (`assumed-role/LabRole/i-0567a7e6f2444cdc6`), `s3api head-bucket`, `s3 ls` (`deployment-test/`, `items/`), S3 delete test on `milestone-c/iam-denied-test.txt` (allowed, Delete Marker), and `aws organizations describe-organization --output json` (`AccessDeniedException` — **PASS**) |
| **T7** | `TEST Project/T7 – AWS CLI Automation/Screenshot 2026-12-19 170128.png` | `scripts/milestone-c-check.sh` execution output (Checks 1–4) |
| **T7** | `TEST Project/T7 – AWS CLI Automation/Screenshot 2026-12-19 170136.png` | `scripts/milestone-c-check.sh` execution output (Checks 3–5 & `5/5 PASS`) |
| **T8** | `TEST Project/T8 – Operational Failure & Recovery/Screenshot 2026-12-19 170534.png` | Frontend stop, stopped verification, restart, and measured `Recovery time: 2 seconds` |

---

## 3. Missing / Required Evidence Still Needed Before Final Submission

The following items are **not yet present** in `TEST Project/` and must be captured (never fabricated) if full marks on every sub-criterion are targeted:

1. **T6 — Supplemental Terminal Screenshot (Low Priority — Test Already PASS):**
   - Save a terminal screenshot of `aws organizations describe-organization --output json` returning `AccessDeniedException` into `TEST Project/T6 – Network Security & IAM/` alongside the existing T6 screenshots.
2. **T5 — Supplemental Terminal Screenshot (Medium Priority — Test Already PASS):**
   - Save terminal screenshot(s) of the `lsblk` SERIAL mapping (`/dev/nvme2n1` → `vol08e911297637a038e`), `findmnt /mnt/pgdata-restore` (`ro,relatime,seclabel,norecovery`), and `ls -la /mnt/pgdata-restore/pgdata` (`PG_VERSION`, `base/`, `global/`, `pg_wal/`) into `TEST Project/T5 – Recovery (Backup & Restore)/`.
3. **T4 — Two Versions of the Same Object Key (Medium Priority — Supplemental):**
   - Capture one CLI screenshot of `aws s3api list-object-versions --bucket aiu-findit-images-eg --prefix <same-key>` showing two `VersionId` entries for the same key.
4. **R8 — `docker stats` Resource Utilization (Medium Priority — Supplemental):**
   - Capture one screenshot of `sudo docker stats --no-stream` on EC2 showing CPU/memory usage of the three containers.
5. **R2 / R4 — VPC & Host Mount Screenshots (Low Priority — Supplemental):**
   - AWS Console VPC Resource Map (showing public + private subnets and IGW) and `findmnt /mnt/pgdata` output on EC2.
6. **Course Administrative Appendices (Required by CSE363 Section 7):**
   - Team of 6 **Individual Contribution Log** (member names, tasks, dates, commits/evidence) — placeholder table provided in the Final Report for the team to fill in with actual member names.
   - **AI-Assistance Declaration** — template included in the Final Report.
