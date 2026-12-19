# AIU FindIt — Deployed AWS Architecture Diagram

This document describes the **actual deployed AWS architecture** of AIU FindIt in `us-east-1`, clearly distinguishing **implemented and running** components from **reserved/planned** components.

A presentation-ready vector diagram is also provided at [`docs/milestone-c/architecture-diagram.svg`](./architecture-diagram.svg).

---

## 1. Architecture Diagram (Mermaid)

```mermaid
flowchart TB
    User["Internet Users (Students & Staff)<br/>HTTP :80 | Admin SSH :22"]
    IGW["Internet Gateway<br/>(Implemented)"]

    subgraph VPC["AWS VPC: 10.0.0.0/16 — Region: us-east-1 (Implemented)"]
        subgraph PubSubnet["Public Subnet: 10.0.1.0/24 — AZ: us-east-1f (Implemented)"]
            subgraph SG["Security Group: aiu-findit-app-sg<br/>Allow TCP 80 (0.0.0.0/0), TCP 22 (admin_cidr)<br/>Blocked: TCP 8000, TCP 5432"]
                subgraph EC2["EC2 Instance: i-0567a7e6f2444cdc6 (t3.small, AL2023)<br/>Private IP: 10.0.1.6 | IMDSv2 Hop Limit: 2 | IAM: LabRole"]
                    subgraph Compose["Docker Compose (compose.prod.yaml — aiu-findit-prod)"]
                        FE["Frontend Container<br/>React + Nginx (:80)<br/>Healthy (wget)"]
                        BE["Backend Container<br/>FastAPI (Internal :8000)<br/>Healthy (/health)"]
                        DB["Database Container<br/>PostgreSQL 16 (Internal :5432)<br/>Healthy (pg_isready)"]
                        FE -->|"/api/ reverse proxy"| BE
                        BE -->|"SQLAlchemy / psycopg"| DB
                    end
                end
                RootEBS["Root EBS Volume (/dev/xvda)<br/>20 GiB gp3 Encrypted<br/>vol-081cb2526e928e516"]
                DataEBS["PostgreSQL EBS Volume (/dev/sdf)<br/>20 GiB gp3 Encrypted, ext4<br/>Mounted at /mnt/pgdata<br/>vol-07dec23aa2ac05d94"]
                EC2 --- RootEBS
                DB -->|"Bind mount /mnt/pgdata"| DataEBS
            end
        end

        PrivSubnet["Private Subnet: 10.0.2.0/24<br/>(RESERVED / PLANNED TIER)<br/>Local VPC routes only — No IGW, No NAT Gateway,<br/>No EC2 instance in primary deployment"]
    end

    IAM["AWS IAM Role: LabRole<br/>(LabInstanceProfile — Temporary IMDSv2 Creds)<br/>No Hardcoded AWS Keys"]
    S3["Amazon S3 Bucket: aiu-findit-images-eg<br/>(Implemented, Outside VPC)<br/>Private | Block Public Access (All 4)<br/>Versioning Enabled | AES256 Encryption<br/>Presigned GET URLs (300s)"]

    User -->|"HTTP :80"| IGW
    IGW -->|"Public Route Table 0.0.0.0/0"| FE
    IAM -.->|"Attached Instance Profile"| EC2
    BE -.->|"HTTPS via boto3 + IAM Role"| S3
    User -.->|"Short-lived Presigned GET URL (300s)"| S3
```

---

## 2. Implemented vs. Planned / Reserved Components

| Component | Status | Actual Configuration / Role |
| :--- | :--- | :--- |
| **VPC (`10.0.0.0/16`) & IGW** | **Implemented** | Dedicated VPC with DNS support/hostnames enabled and attached Internet Gateway. |
| **Public Subnet (`10.0.1.0/24`)** | **Implemented** | Located in `us-east-1f`; routes `0.0.0.0/0` to the Internet Gateway and hosts the EC2 instance. |
| **Private Subnet (`10.0.2.0/24`)** | **Reserved / Planned** | Created in VPC with local-only route table (no IGW, no NAT Gateway). Hosts no EC2 instance in the primary single-EC2 deployment; reserved for future isolated database placement. |
| **Security Group (`aiu-findit-app-sg`)** | **Implemented** | Inbound TCP `80` (`0.0.0.0/0`) and TCP `22` (`admin_cidr`) only; TCP `8000` and TCP `5432` are blocked externally. |
| **EC2 (`i-0567a7e6f2444cdc6`)** | **Implemented** | `t3.small` running Amazon Linux 2023 (`10.0.1.6`), IMDSv2 required (`hop_limit = 2`), attached `LabInstanceProfile` (`LabRole`). |
| **Docker Compose Stack** | **Implemented** | Three cooperating containers (`aiu-findit-frontend`, `aiu-findit-backend`, `aiu-findit-db`) on an isolated Compose network using `compose.prod.yaml`. |
| **PostgreSQL EBS (`vol-07dec23aa2ac05d94`)** | **Implemented** | Separate 20 GiB encrypted `gp3` volume in `us-east-1f`, attached at `/dev/sdf` (Nitro NVMe), mounted at `/mnt/pgdata` for PostgreSQL persistence. |
| **Amazon S3 (`aiu-findit-images-eg`)** | **Implemented** | Private bucket outside the VPC with all 4 Block Public Access settings, Versioning, and AES256 encryption enabled; images served via 300-second presigned GET URLs. |
| **HTTPS / TLS (Port 443)** | **Planned (Future)** | Current demonstration runs over HTTP port `80`; TLS with a domain name and certificate is planned for production campus rollout. |
| **EBS Snapshot Restore Verification** | **Implemented / PASS (T5)** | Snapshot `snap-07deb358379e8a460` (`vol-07dec23aa2ac05d94`) restored to temporary volume `vol-08e911297637a038e` (`/dev/sdg` → `/dev/nvme2n1`), mounted read-only at `/mnt/pgdata-restore`, and verified PostgreSQL data directory (`PG_VERSION`, `base/`, `global/`, `pg_wal/`); restored DB service was not started (see [`test-results.md`](./test-results.md)). |
