# AIU FindIt — EC2 Production Deployment Guide

This guide provides the concise step-by-step procedure for deploying **AIU FindIt** onto the Terraform-provisioned Amazon Linux 2023 EC2 instance using Docker Compose (`compose.prod.yaml`).

---

## 1. Prerequisites & Automated EC2 Bootstrap

Before starting, ensure Terraform has provisioned the VPC, public subnet, Security Group (TCP `80` and admin SSH `22`), EC2 instance (`t3.small` with `LabInstanceProfile` and IMDSv2 hop limit `2`), 20 GB EBS volume, and private S3 bucket.

On first boot, the EC2 `user_data` script (`infrastructure/terraform/compute.tf`) automatically:
- Installs **Docker Engine** and **Git** via `dnf`.
- Installs the **Docker Compose v2 CLI plugin** (`/usr/local/lib/docker/cli-plugins/docker-compose`).
- Enables and starts the `docker` service and adds `ec2-user` to the `docker` group.
- Creates `/opt/aiu-findit` and `/mnt/pgdata`.
- Clones the public AIU FindIt repository into `/opt/aiu-findit`.

SSH into the EC2 instance and confirm bootstrap completion before proceeding:

```bash
ssh -i <path-to-key.pem> ec2-user@<EC2_PUBLIC_IP>
cloud-init status --wait
docker --version
docker compose version
```

---

## 2. Mount the Persistent EBS Volume (Required First)

PostgreSQL persists its data at `/mnt/pgdata`. Complete the safe manual EBS identification, formatting (new volumes only), mounting, and `/etc/fstab` UUID setup before starting containers:

- See **[docs/EC2_EBS_SETUP.md](./EC2_EBS_SETUP.md)**

Verify the volume is mounted before continuing:

```bash
findmnt /mnt/pgdata
```

---

## 3. Verify or Update the Repository in `/opt/aiu-findit`

The `user_data` script clones the repository automatically. If you need to pull the latest changes (or clone manually if needed):

```bash
cd /opt/aiu-findit
git status
git pull origin main
```

If `/opt/aiu-findit/.git` does not exist for any reason:

```bash
git clone https://github.com/yousef00khaled/Aiu-findit.git /opt/aiu-findit
cd /opt/aiu-findit
```

---

## 4. Create and Configure `backend/.env`

Create `backend/.env` from the example template and restrict file permissions:

```bash
cd /opt/aiu-findit
cp backend/.env.example backend/.env
chmod 600 backend/.env
```

Generate a strong random `SECRET_KEY` (at least 32 bytes / 64 hex characters):

```bash
openssl rand -hex 32
```

Edit `backend/.env` (`nano backend/.env`) and set production values (replace all `<...>` placeholders):

```dotenv
APP_NAME="AIU FindIt API"
APP_VERSION=0.1.0
APP_ENV=production
DEBUG=false

# Set to the EC2 public URL (or comma-separated IP and public DNS)
CORS_ORIGINS=http://<EC2_PUBLIC_IP>

# PostgreSQL credentials (use a strong, unique password)
POSTGRES_USER=aiu_findit_prod
POSTGRES_PASSWORD=<STRONG_DB_PASSWORD>
POSTGRES_DB=aiu_findit

# Must match POSTGRES_USER, POSTGRES_PASSWORD, and POSTGRES_DB above.
# Note: compose.prod.yaml also sets POSTGRES_HOST=db inside the backend container.
DATABASE_URL=postgresql+psycopg://aiu_findit_prod:<STRONG_DB_PASSWORD>@db:5432/aiu_findit

# JWT Authentication (paste the output of `openssl rand -hex 32`)
SECRET_KEY=<GENERATED_SECRET_KEY>
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Amazon S3 (must match the Terraform-created bucket name and region)
AWS_REGION=us-east-1
S3_BUCKET_NAME=<YOUR_S3_BUCKET_NAME>
S3_PRESIGNED_URL_EXPIRE_SECONDS=300
```

> **Security Note — No Hardcoded AWS Keys:**
> Do **not** add `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` to `backend/.env`. The backend (`boto3`) automatically retrieves temporary credentials from the attached EC2 IAM Instance Profile (`LabInstanceProfile`) via IMDSv2 (`http_put_response_hop_limit = 2`).
>
> Also avoid special URL characters (such as `@`, `/`, `:`, `%`) in `<STRONG_DB_PASSWORD>`, or URL-encode them inside `DATABASE_URL`.

---

## 5. Start Production Containers

Always pass `--env-file ./backend/.env` with `compose.prod.yaml` so the `db` service interpolates `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`:

```bash
cd /opt/aiu-findit
docker compose --env-file ./backend/.env -f compose.prod.yaml up -d --build
```

Check container status and wait until `db`, `backend`, and `frontend` all report `healthy`:

```bash
docker compose --env-file ./backend/.env -f compose.prod.yaml ps
```

---

## 6. Run Database Migrations

Migrations are executed explicitly (never automatically on container startup):

```bash
docker compose --env-file ./backend/.env -f compose.prod.yaml exec backend alembic upgrade head
```

---

## 7. Verify the Deployment

1. **Frontend (Nginx + React):**
   ```bash
   curl -I http://localhost/
   ```
   Then open `http://<EC2_PUBLIC_IP>` in your browser and confirm the AIU FindIt landing page loads.

2. **Backend API & Database Health:**
   `/health` and `/db-health` run internally on the backend container (port `8000` is not publicly exposed):
   ```bash
   docker compose --env-file ./backend/.env -f compose.prod.yaml exec backend \
     python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health').read().decode())"

   docker compose --env-file ./backend/.env -f compose.prod.yaml exec backend \
     python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/db-health').read().decode())"
   ```
   Expected output: `environment: "production"` from `/health` and `"database": "reachable"` from `/db-health`.

3. **Nginx `/api/` Reverse Proxy:**
   ```bash
   curl -s http://localhost/api/v1/items
   ```
   Expected output: `[]` (or JSON list of items) with HTTP `200`.

4. **Amazon S3 Configuration & IAM Role Access:**
   Verify from EC2 that the IAM Instance Profile can reach your bucket (without static keys):
   ```bash
   aws s3 ls "s3://<YOUR_S3_BUCKET_NAME>" --region us-east-1
   ```
   Then log in through the web UI and report a test item with a JPEG/PNG/WebP image (under 5 MB) to confirm end-to-end upload through `POST /api/v1/uploads/images`.

---

## 8. Create a Demo `STAFF` Account Safely

Public registration (`POST /api/v1/auth/register`) always creates `STUDENT` accounts by design. To prepare a `STAFF` reviewer account for demonstration without handling plaintext passwords in SQL:

1. Register the user normally through the web UI (`Register` page) so the backend hashes the password with Argon2.
2. Promote only that user to `STAFF` in PostgreSQL:
   ```bash
   docker compose --env-file ./backend/.env -f compose.prod.yaml exec db \
     psql -U aiu_findit_prod -d aiu_findit \
     -c "UPDATE users SET role = 'STAFF' WHERE email = '<staff-email@example.com>';"
   ```
3. Log out and log back in with that account so the new JWT reflects the `STAFF` role, then verify access to the **Staff Review** dashboard.

---

## 9. Troubleshooting

- **EC2 Public IP Changed After Stop/Start (AWS Academy Learner Lab):**
  Stopping and starting an EC2 instance without an Elastic IP assigns a new public IP. Update `CORS_ORIGINS=http://<NEW_EC2_PUBLIC_IP>` in `/opt/aiu-findit/backend/.env`, then recreate the backend container:
  ```bash
  docker compose --env-file ./backend/.env -f compose.prod.yaml up -d --force-recreate backend
  ```
- **Error: `POSTGRES_USER is required`:**
  You ran `compose.prod.yaml` without `--env-file ./backend/.env`. Always include `--env-file ./backend/.env`.
- **`docker: permission denied` right after SSH login:**
  Log out and SSH back in once so the `docker` group membership added by `user_data` takes effect.
- **Database fails to initialize or data disappears after reboot:**
  Confirm `/mnt/pgdata` is mounted to the EBS volume (`findmnt /mnt/pgdata`). See [docs/EC2_EBS_SETUP.md](./EC2_EBS_SETUP.md#8-troubleshooting-notes).
- **S3 image upload fails (`502` / `500` / `AccessDenied`):**
  Check backend logs (`docker compose --env-file ./backend/.env -f compose.prod.yaml logs backend`), confirm `S3_BUCKET_NAME` and `AWS_REGION` in `backend/.env`, verify `LabInstanceProfile` is attached, and confirm EC2 IMDSv2 hop limit is `2`.
- **Container build is slow or runs out of memory on `t3.small`:**
  Monitor memory with `free -h` and `docker stats`. Build one service at a time (`docker compose --env-file ./backend/.env -f compose.prod.yaml build backend` then `frontend`) if needed.
