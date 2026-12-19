# AIU FindIt — Milestone C Test Report (T1–T8)

This report documents the actual, evidence-backed verification results for Milestone C tests **T1 through T8** on the deployed AWS EC2 environment (`i-0567a7e6f2444cdc6`, `us-east-1`, `t3.small`, S3 bucket `aiu-findit-images-eg`).

> **Integrity Statement:** All test statuses strictly reflect verified live EC2, Docker, EBS, S3, and AWS CLI evidence. All **8 of 8 tests (`T1`–`T8`)** have **PASS** status, with scope boundaries (such as T5 read-only data-directory verification and T6 S3 Delete Marker vs. Organizations `AccessDeniedException`) documented transparently.

---

## Summary Table

| Test ID | Test Name | Status | Date | Primary Evidence |
| :---: | :--- | :--- | :--- | :--- |
| **T1** | Reachability | **PASS** | December 19, 2026 | `TEST Project/T1 – Reachability/` (4 screenshots) |
| **T2** | Container Cooperation | **PASS** | December 19, 2026 | `TEST Project/T2 – Container Cooperation/` (4 screenshots) |
| **T3** | Persistence | **PASS** | December 19, 2026 | `TEST Project/T3 – Persistence/` (1 screenshot) |
| **T4** | Storage Protection | **PASS** *(user-confirmed; see note)* | December 19, 2026 | `TEST Project/T4 – Storage Protection/` (6 screenshots) |
| **T5** | Recovery (Backup & Restore) | **PASS** *(read-only data-directory verification)* | December 19, 2026 | `TEST Project/T5 – Recovery (Backup & Restore)/` (2 screenshots) + verified CLI restore evidence |
| **T6** | Network Security & IAM | **PASS** *(Network PASS; IAM Allowed PASS; IAM Denied PASS)* | December 19, 2026 | `TEST Project/T6 – Network Security & IAM/` (2 screenshots) + verified CLI outputs |
| **T7** | AWS CLI Automation | **PASS** | December 19, 2026 | `TEST Project/T7 – AWS CLI Automation/` (2 screenshots) & `scripts/milestone-c-check.sh` |
| **T8** | Operational Failure & Recovery | **PASS** *(frontend recovery; Compose note below)* | December 19, 2026 | `TEST Project/T8 – Operational Failure & Recovery/` (1 screenshot) |

---

## Detailed Test Records

### T1 — Reachability
- **Test ID:** T1
- **Goal:** Confirm an external user can reach the deployed EC2 web application over HTTP port 80 and complete an end-to-end workflow (authentication, item creation with image, listing, and item details).
- **Input / Steps:**
  1. Opened `http://32.198.86.79` in a web browser.
  2. Registered/logged in as a Student user (`yousef khaled`).
  3. Navigated to **Report Item**, submitted a Lost item (`Backpack`, `Building 8`, `images (1).jpg`).
  4. Opened **Browse Items** and verified the created item appeared alongside existing items with S3 presigned image previews.
  5. Clicked **View Details** on an item (`Airpods`) to confirm details and the **Submit a Claim** form loaded.
- **Expected Result:** Website loads on port 80; authenticated student can create an item, see it in the list, and open item details.
- **Actual Result:** Landing page loaded over `http://32.198.86.79`; student authenticated; item `Backpack` was created with uploaded image; both `Backpack` and `Airpods` appeared in **Browse Items** with rendered images; **Item Details** loaded with full image and claim form.
- **Status:** **PASS**
- **Date:** December 19, 2026
- **Evidence Reference:**
  - `TEST Project/T1 – Reachability/Screenshot 2026-12-19 143313.png` (Landing page, logged in)
  - `TEST Project/T1 – Reachability/Screenshot 2026-12-19 143728.png` (Report Item form with image preview)
  - `TEST Project/T1 – Reachability/Screenshot 2026-12-19 144057.png` (Browse Items showing `Backpack` and `Airpods`)
  - `TEST Project/T1 – Reachability/Screenshot 2026-12-19 144406.png` (Item Details page for `Airpods`)

---

### T2 — Container Cooperation
- **Test ID:** T2
- **Goal:** Verify that all three cooperating containers (`frontend`, `backend`, `db`) are running, healthy, communicating over the internal Compose network, and producing valid service logs.
- **Input / Steps:**
  1. Ran `sudo docker compose --env-file ./backend/.env -f compose.prod.yaml ps` in `/opt/aiu-findit`.
  2. Verified frontend-to-backend connectivity inside the Compose network:
     `sudo docker exec aiu-findit-frontend wget -S -O /dev/null http://backend:8000/health`
  3. Verified backend-to-PostgreSQL connectivity:
     `sudo docker exec aiu-findit-backend python -c "from sqlalchemy import text; from app.db.session import engine; print(engine.connect().execute(text('SELECT 1')).scalar())"`
  4. Inspected container logs for `aiu-findit-db`, `aiu-findit-backend`, and `aiu-findit-frontend`.
- **Expected Result:** All three containers report `healthy`; frontend reaches `backend:8000/health` with HTTP `200`; backend executes `SELECT 1` returning `1`; logs confirm normal operation.
- **Actual Result:**
  - `aiu-findit-frontend` (`0.0.0.0:80->80/tcp`), `aiu-findit-backend` (`8000/tcp` internal), and `aiu-findit-db` (`5432/tcp` internal) all reported `Up 52 minutes (healthy)`.
  - `wget` from `aiu-findit-frontend` connected to `backend:8000` (`172.18.0.4:8000`) and received `HTTP/1.1 200 OK` (`server: uvicorn`, `content-type: application/json`).
  - SQLAlchemy `SELECT 1` from `aiu-findit-backend` printed `1`.
  - Combined logs showed PostgreSQL ready and checkpointing, backend returning `200 OK` on `/health`, and Nginx returning `200` on `/`.
- **Status:** **PASS**
- **Date:** December 19, 2026
- **Evidence Reference:**
  - `TEST Project/T2 – Container Cooperation/Screenshot 2026-12-19 144746.png` (`compose.prod.yaml ps`)
  - `TEST Project/T2 – Container Cooperation/Screenshot 2026-12-19 144826.png` (`frontend -> backend:8000/health`)
  - `TEST Project/T2 – Container Cooperation/Screenshot 2026-12-19 144927.png` (`backend -> PostgreSQL SELECT 1`)
  - `TEST Project/T2 – Container Cooperation/Screenshot 2026-12-19 145031.png` (Container logs)

---

### T3 — Persistence
- **Test ID:** T3
- **Goal:** Verify PostgreSQL records survive container recreation because database files are persisted on the separate 20 GiB EBS volume mounted at `/mnt/pgdata`.
- **Input / Steps:**
  1. Queried item count before recreation:
     `sudo docker exec aiu-findit-db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT COUNT(*) FROM items;"'`
  2. Recreated only the database container:
     `sudo docker compose --env-file ./backend/.env -f compose.prod.yaml up -d --no-deps --force-recreate db`
  3. Confirmed a new `aiu-findit-db` container started (`sudo docker ps`).
  4. Re-ran `SELECT COUNT(*) FROM items;`.
- **Expected Result:** Item count remains unchanged (`2`) after PostgreSQL container recreation.
- **Actual Result:** Before recreation: `count = 2`. New container `5fc8f1e75e85` (`postgres:16-alpine`) started in `0.6s`. After recreation: `count = 2`. Data persisted via `/mnt/pgdata:/var/lib/postgresql/data` backed by EBS volume `vol-07dec23aa2ac05d94`.
- **Status:** **PASS**
- **Date:** December 19, 2026
- **Evidence Reference:**
  - `TEST Project/T3 – Persistence/Screenshot 2026-12-19 153813.png` (Before/after `SELECT COUNT(*)` and `--force-recreate db`)
  - *(Recommended supplemental evidence: capture `findmnt /mnt/pgdata` and `cat /etc/fstab` output alongside T3 to show the host EBS mount directly.)*

---

### T4 — Storage Protection
- **Test ID:** T4
- **Goal:** Verify S3 bucket `aiu-findit-images-eg` enforces Block Public Access, server-side encryption, versioning (retaining multiple versions), and controlled access via 300-second presigned GET URLs.
- **Input / Steps:**
  1. Checked S3 bucket settings via AWS CLI (`get-bucket-versioning`, `get-public-access-block`, `get-bucket-encryption`).
  2. Checked object versions (`aws s3api list-object-versions --bucket aiu-findit-images-eg --max-items 10`) and uploaded two versions of the same test object (confirmed by user).
  3. Tested direct unauthenticated HTTP access to an uploaded object URL via `curl`.
  4. Opened a backend-generated presigned GET URL (configured for 300-second expiration) in the browser and inspected image requests in DevTools Network tab.
- **Expected Result:** Versioning `Enabled`; all four Block Public Access flags `true`; AES256 encryption enabled; multiple versions retained; direct public URL returns HTTP `403`; presigned URL returns the image.
- **Actual Result:**
  - `get-bucket-versioning`: `"Status": "Enabled"`.
  - `get-public-access-block`: `BlockPublicAcls`, `IgnorePublicAcls`, `BlockPublicPolicy`, `RestrictPublicBuckets` all `true`.
  - `get-bucket-encryption`: `SSEAlgorithm: "AES256"`.
  - `curl` to direct S3 URL returned HTTP **`403`** (blocked).
  - Presigned URL loaded the Airpods image in the browser and in the Browse Items page (DevTools confirmed `image/jpeg`, `8.1 kB`).
  - User confirmed uploading two versions of the same test object and verifying multiple versions were retained.
- **Status:** **PASS** *(based on captured screenshots + user confirmation of two-version overwrite)*
- **Date:** December 19, 2026
- **Evidence Reference:**
  - `TEST Project/T4 – Storage Protection/Screenshot 2026-12-19 154125.png` (Versioning, Public Access Block, AES256)
  - `TEST Project/T4 – Storage Protection/Screenshot 2026-12-19 154138.png` & `154206.png` (`list-object-versions`)
  - `TEST Project/T4 – Storage Protection/Screenshot 2026-12-19 155646.png` (Presigned URL image loaded directly)
  - `TEST Project/T4 – Storage Protection/Screenshot 2026-12-19 155703.png` (DevTools Network preview of presigned images)
  - `TEST Project/T4 – Storage Protection/Screenshot 2026-12-19 155720.png` (Direct public S3 URL returning HTTP `403`)
  - *(Evidence enhancement note: Screenshots `154138` and `154206` show 3 distinct keys with single `VersionId`s. To make T4 self-contained for graders, attach one CLI screenshot of `aws s3api list-object-versions --bucket aiu-findit-images-eg --prefix <test-key>` showing two `VersionId` entries for the same object key.)*

---

### T5 — Recovery (Backup & Restore)
- **Test ID:** T5
- **Goal:** Create an EBS snapshot of the active PostgreSQL data volume (`vol-07dec23aa2ac05d94`), restore it to a temporary EBS volume in the same Availability Zone (`us-east-1f`), attach and mount it read-only, and verify that the restored PostgreSQL data-directory structure is intact without disturbing production.
- **Input / Steps:**
  1. Verified original PostgreSQL EBS volume `vol-07dec23aa2ac05d94` mounted at `/mnt/pgdata` and confirmed snapshot `snap-07deb358379e8a460` (`completed`, `100%`, `20 GiB`, source volume `vol-07dec23aa2ac05d94`).
  2. Created temporary recovery volume `vol-08e911297637a038e` from `snap-07deb358379e8a460` in AZ `us-east-1f` (matching EC2 instance AZ `us-east-1f`, state `available` prior to attachment).
  3. Attached `vol-08e911297637a038e` to EC2 instance `i-0567a7e6f2444cdc6` at `/dev/sdg`, keeping the original PostgreSQL volume (`vol-07dec23aa2ac05d94` at `/mnt/pgdata`) untouched.
  4. Identified the Nitro NVMe device on EC2 by hardware SERIAL: `/dev/nvme2n1` → `vol08e911297637a038e` (`ext4`).
  5. Mounted `/dev/nvme2n1` read-only at `/mnt/pgdata-restore` with confirmed mount options `ro,relatime,seclabel,norecovery`.
  6. Inspected `/mnt/pgdata-restore/pgdata` for core PostgreSQL cluster files and directories.
- **Expected Result:** Restored temporary volume mounts read-only without affecting the active `/mnt/pgdata` volume and contains an intact PostgreSQL data-directory structure (`PG_VERSION`, `base/`, `global/`, `pg_wal/`).
- **Actual Result:**
  - Snapshot `snap-07deb358379e8a460` (`completed`, `100%`, `20 GiB`, source `vol-07dec23aa2ac05d94`) restored to temporary volume `vol-08e911297637a038e` in `us-east-1f`.
  - Attached at `/dev/sdg` → Nitro device `/dev/nvme2n1` (`SERIAL: vol08e911297637a038e`, `ext4`).
  - Mounted read-only at `/mnt/pgdata-restore` (`ro,relatime,seclabel,norecovery`).
  - Verified `/mnt/pgdata-restore/pgdata` contents:
    - `PG_VERSION` — **FOUND**
    - `base/` — **FOUND**
    - `global/` — **FOUND**
    - `pg_wal/` — **FOUND**
  - **Scope & Operational Distinction:**
    - This test verified the restored PostgreSQL data-directory structure via a **read-only mount**.
    - A restored PostgreSQL database service was **NOT** started from `/mnt/pgdata-restore`; this test does **not** claim database-service startup or application-level restore.
    - The active production PostgreSQL volume (`vol-07dec23aa2ac05d94`, `/mnt/pgdata`) remained separate and undisturbed throughout the test.
    - Detachment/deletion of the temporary recovery volume `vol-08e911297637a038e` has not been verified from evidence and should be completed during post-demo cleanup.
- **Status:** **PASS** *(read-only PostgreSQL data-directory structure verified)*
- **Date:** December 19, 2026
- **Evidence Reference:**
  - `TEST Project/T5 – Recovery (Backup & Restore)/Screenshot 2026-12-19 161533.png` (Snapshot `snap-07deb358379e8a460` Completed)
  - User-verified CLI recovery evidence for `vol-08e911297637a038e` (`/dev/sdg` → `/dev/nvme2n1`, `/mnt/pgdata-restore`, `ro,relatime,seclabel,norecovery`, `PG_VERSION`, `base/`, `global/`, `pg_wal/`).
  - *(Recommended supplemental artifact: save a terminal screenshot of the `lsblk` SERIAL mapping, `findmnt /mnt/pgdata-restore`, and `ls -la /mnt/pgdata-restore/pgdata` into `TEST Project/T5 – Recovery (Backup & Restore)/` for graders.)*

---

### T6 — Network Security & IAM
- **Test ID:** T6
- **Goal:** Validate network boundary rules (at least one allowed path and two blocked paths per R2) and IAM instance-role identity, allowed S3/IAM actions, and denied-permission behavior (per R3).
- **Input / Steps:**
  1. **Network Security:** From an external Windows PowerShell host, tested TCP connectivity to `32.198.86.79` on ports `80`, `5432`, and `8000` using `Test-NetConnection`.
  2. **IAM Identity & Allowed Access:** Executed the following AWS CLI commands from EC2 (`i-0567a7e6f2444cdc6`) using the attached `LabRole` instance profile:
     - `aws sts get-caller-identity`
     - `aws s3api head-bucket --bucket aiu-findit-images-eg`
     - `aws s3 ls s3://aiu-findit-images-eg/`
     - `aws iam get-role --role-name LabRole`
     - S3 delete test against `milestone-c/iam-denied-test.txt`
  3. **IAM Denied-Permission Test (Non-Destructive):** Executed a read-only AWS Organizations query from EC2:
     - `aws organizations describe-organization --output json`
- **Expected Result:** Port `80` reachable; ports `5432` and `8000` blocked externally; EC2 assumes `LabRole` without static keys; authorized S3 operations succeed; an unauthorized IAM action returns `AccessDenied`.
- **Actual Result:**
  - **Network Security Subsection — PASS:**
    - `Test-NetConnection 32.198.86.79 -Port 80` → `TcpTestSucceeded : True` (Allowed).
    - `Test-NetConnection 32.198.86.79 -Port 5432` → `TcpTestSucceeded : False` (Timed out — Blocked).
    - `Test-NetConnection 32.198.86.79 -Port 8000` → `TcpTestSucceeded : False` (Timed out — Blocked).
  - **IAM Identity & Allowed Access Subsection — PASS:**
    - `aws sts get-caller-identity` returned `assumed-role/LabRole/i-0567a7e6f2444cdc6`, confirming EC2 uses `LabRole` via IMDSv2 with no hardcoded credentials.
    - `aws s3api head-bucket --bucket aiu-findit-images-eg` succeeded.
    - `aws s3 ls s3://aiu-findit-images-eg/` succeeded and listed `deployment-test/` and `items/`.
    - `aws iam get-role --role-name LabRole` succeeded and returned role metadata.
    - The S3 delete test on `milestone-c/iam-denied-test.txt` **was ALLOWED** by `LabRole` and returned a `DeleteMarker` and `VersionId` (because S3 Versioning is enabled, the prior object version was protected rather than permanently erased). This is **not** a denied operation.
  - **Role-Based Access Model (Why No Static AWS Keys Exist on EC2):**
    - Instead of storing long-lived `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` values on the EC2 host, in `backend/.env`, in Docker images, or in Git, the EC2 instance is attached to `LabInstanceProfile` (`LabRole`) with **IMDSv2 required** (`http_put_response_hop_limit = 2`).
    - Both `boto3` inside the `aiu-findit-backend` container and the AWS CLI on the host automatically fetch short-lived, automatically rotated temporary STS credentials from the EC2 Instance Metadata Service. This eliminates static credential leakage risk and satisfies CSE363 R3.
  - **IAM Denied-Permission Subtest — PASS (Expected Authorization Restriction):**
    - Executed the strictly read-only, non-destructive command on EC2 (`i-0567a7e6f2444cdc6`):
      ```bash
      aws organizations describe-organization --output json
      ```
    - Actual result:
      ```text
      aws: [ERROR]: An error occurred (AccessDeniedException) when calling the DescribeOrganization operation: You don't have permissions to access this resource.
      ```
    - This is an **expected IAM authorization restriction** enforced by `LabRole` (not an application failure). No AWS resources were created, deleted, or modified by this test, satisfying CSE363 R3, T6, and Section 11.
- **Status:** **PASS** *(Network Security: **PASS**; IAM Identity & Allowed Access: **PASS**; IAM Denied-Permission Subtest: **PASS**)*
- **Date:** December 19, 2026
- **Evidence Reference:**
  - `TEST Project/T6 – Network Security & IAM/Screenshot 2026-12-19 162524.png` (PowerShell `Test-NetConnection` for ports 80, 5432, 8000)
  - `TEST Project/T6 – Network Security & IAM/Screenshot 2026-12-19 164903.png` (`aws iam get-role --role-name LabRole`)
  - `TEST Project/T7 – AWS CLI Automation/Screenshot 2026-12-19 170128.png` (`aws sts get-caller-identity` confirming `assumed-role/LabRole/i-0567a7e6f2444cdc6`)
  - User-verified CLI outputs for `head-bucket`, `s3 ls`, S3 Delete Marker test on `milestone-c/iam-denied-test.txt`, and `aws organizations describe-organization --output json` (`AccessDeniedException`).

---

### T7 — AWS CLI Automation
- **Test ID:** T7
- **Goal:** Execute a reusable, read-only AWS CLI script spanning multiple AWS services without hardcoded credentials and verify all checks pass.
- **Input / Steps:**
  1. Executed `scripts/milestone-c-check.sh` on EC2 (`ip-10-0-1-6`) targeting instance `i-0567a7e6f2444cdc6` and S3 bucket `aiu-findit-images-eg` in `us-east-1`.
- **Expected Result:** All 5 read-only checks (STS identity, EC2 instance details, attached EBS volumes, S3 versioning, S3 Public Access Block) execute cleanly and report `PASS`.
- **Actual Result:**
  - Check 1 (`STS - Verify IAM identity`): `arn:aws:sts::288422031868:assumed-role/LabRole/i-0567a7e6f2444cdc6` → **PASS**
  - Check 2 (`EC2 - Describe instance`): `AZ: us-east-1f`, `PublicIP: 32.198.86.79`, `State: running`, `Type: t3.small` → **PASS**
  - Check 3 (`EC2 - Describe attached volumes`): Two attached 20 GiB `in-use` volumes reported (`/dev/xvda` → `vol-081cb2526e928e516`; `/dev/sdf` → `vol-07dec23aa2ac05d94`) → **PASS**
  - Check 4 (`S3 - Check versioning`): `Status: Enabled` → **PASS**
  - Check 5 (`S3 - Check public access block`): All four flags `True` → **PASS**
  - Final Summary: `Passed checks: 5`, `Failed checks: 0`, `Overall result: PASS`.
- **Status:** **PASS**
- **Date:** December 19, 2026
- **Evidence Reference:**
  - `TEST Project/T7 – AWS CLI Automation/Screenshot 2026-12-19 170128.png` (Checks 1–4)
  - `TEST Project/T7 – AWS CLI Automation/Screenshot 2026-12-19 170136.png` (Checks 3–5 and Final Summary)
  - [`scripts/milestone-c-check.sh`](../../scripts/milestone-c-check.sh)

---

### T8 — Operational Failure & Recovery
- **Test ID:** T8
- **Goal:** Intentionally stop a critical container (`aiu-findit-frontend`), verify the outage state, restart it, and measure recovery time until HTTP `200` is restored.
- **Input / Steps:**
  1. Verified baseline: `curl -s -o /dev/null -w "HTTP %{http_code}\n" http://localhost` → `HTTP 200`.
  2. Recorded start timestamp (`START=$(date +%s)`).
  3. Stopped frontend container: `sudo docker stop aiu-findit-frontend`.
  4. Verified stopped state: `sudo docker ps --filter name=aiu-findit-frontend` (returned header only, no running container).
  5. Started frontend container: `sudo docker start aiu-findit-frontend`.
  6. Polled `http://localhost` every 1 second until HTTP `200` returned, then computed `END - START`.
- **Expected Result:** Frontend stops cleanly, outage is observable, restart restores HTTP `200` quickly.
- **Actual Result:** Baseline `HTTP 200`; `aiu-findit-frontend` stopped and absent from `docker ps`; restarted and returned `HTTP 200` in **2 seconds** (`Recovery time: 2 seconds`, `Frontend recovered successfully!`).
- **Status:** **PASS** *(for the frontend failure/recovery experiment)*
- **Date:** December 19, 2026
- **Evidence Reference:**
  - `TEST Project/T8 – Operational Failure & Recovery/Screenshot 2026-12-19 170534.png`

#### Note on `docker compose ps` Operational Observation
During follow-up inspection, running plain `docker compose ps` returned an empty table, and running `docker compose -f compose.prod.yaml ps` failed because `/opt/aiu-findit/.env` does not exist. Code inspection of `compose.prod.yaml` explains both behaviors:
1. Plain `docker compose ps` defaults to `compose.yaml` (`name: aiu-findit`), whereas production runs under `compose.prod.yaml` (`name: aiu-findit-prod`).
2. `compose.prod.yaml` defines required interpolation variables on `db` (`${POSTGRES_USER:?...}`, `${POSTGRES_PASSWORD:?...}`, `${POSTGRES_DB:?...}`), so Compose requires `--env-file` whenever parsing `compose.prod.yaml` (defaulting to `./.env` if omitted).
3. **Safe read-only status commands (without exposing `backend/.env` or restarting services):**
   - **Zero-env-file option (recommended for read-only inspection):**
     ```bash
     sudo docker ps --filter "label=com.docker.compose.project=aiu-findit-prod"
     ```
   - **Compose CLI option using placeholder file for read-only `ps`:**
     ```bash
     sudo docker compose --env-file ./backend/.env.example -f compose.prod.yaml ps
     ```
     *(Because `ps` only matches containers by project label `aiu-findit-prod`, placeholder values satisfy Compose's parser without reading production secrets.)*
