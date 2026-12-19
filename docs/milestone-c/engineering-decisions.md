# AIU FindIt — Engineering Decisions & Trade-Off Analysis

This document records the **three required engineering decisions** for CSE363 Milestone C. Every claim is explicitly labeled as **`[Measured]`**, **`[Estimated]`**, or **`[Engineering Judgment]`**.

---

## Decision 1: Compute Architecture

- **Decision Question:** Which AWS compute platform should host the containerized AIU FindIt application for our university cloud deployment?
- **Context / Problem:** AIU FindIt consists of three cooperating services (React/Nginx frontend, FastAPI backend, PostgreSQL 16 database) that must run reliably on AWS within AWS Academy Learner Lab permissions, limited lab credits, and CSE363 IaaS learning objectives.

### Alternatives Considered
1. **Amazon EC2 (`t3.small`) with Docker Compose:** A single Linux virtual machine in a custom VPC public subnet running all three containers via `compose.prod.yaml`.
2. **Amazon ECS on AWS Fargate:** Serverless container orchestration where AWS manages the underlying hosts and schedules each container task.
3. **AWS Elastic Beanstalk (Docker platform):** A PaaS wrapper that provisions EC2 instances, load balancing, and deployment pipelines automatically.

### Comparison Matrix

| Criterion | Amazon EC2 + Docker Compose | Amazon ECS Fargate | AWS Elastic Beanstalk |
| :--- | :--- | :--- | :--- |
| **Infrastructure Control** `[Engineering Judgment]` | Full control over VPC, SG, EBS mounts, Docker networking, and OS | High container control; no host OS or EBS block-mount access | Abstracted; less visibility into underlying Linux/EBS setup |
| **Operational Complexity** `[Engineering Judgment]` | Low–Moderate (familiar SSH + Compose workflow) | High (task definitions, ECR repos, ALB, IAM execution roles, EFS/RDS) | Moderate (platform hooks, `.ebextensions`, service roles) |
| **Learner Lab Compatibility** `[Engineering Judgment]` | High (works with pre-provisioned `LabInstanceProfile` / `LabRole`) | Often restricted (requires custom task execution IAM roles and ECR/ALB setup) | Restricted (often requires creating service roles / instance profiles) |
| **Persistent PostgreSQL Fit** `[Engineering Judgment]` | Directly attaches encrypted 20 GiB EBS volume at `/mnt/pgdata` | Fargate is ephemeral; requires Amazon RDS or EFS (higher cost/complexity) | Requires external RDS for safe persistence across environment rebuilds |
| **Monthly Cost (`us-east-1`)** `[Estimated]` | ~\$15.18/mo (24/7 `t3.small` On-Demand) + ~\$3.20/mo (two 20 GiB `gp3` EBS); much lower when stopped between sessions | ~\$25–\$50+/mo once Fargate tasks + ALB + RDS/EFS are combined | Similar to EC2 + ALB (~$\$30+$/mo with load balancer) |

### Selected Solution & Technical Justification
- **Selected:** **Amazon EC2 (`t3.small`, Amazon Linux 2023) with Docker Compose.**
- **Justification:**
  - Directly satisfies CSE363 IaaS learning outcomes (VPC routing, Security Groups, IMDSv2 + IAM instance profiles, EBS attachment/mounting, and Linux container administration) `[Engineering Judgment]`.
  - Runs within AWS Academy Learner Lab constraints using the existing `LabInstanceProfile` (`LabRole`) without needing custom IAM role creation `[Measured]`.
  - Provides low, predictable cost and stops automatically when a Learner Lab session ends while preserving EBS and S3 data `[Estimated]`.
  - Verified live recovery of the frontend container in **2 seconds** on `t3.small` (`T8`) `[Measured]`.

### Trade-Offs and Limitations
- **Single point of failure:** All three containers share one EC2 instance in one Availability Zone (`us-east-1f`), so host failure causes downtime `[Engineering Judgment]`.
- **Manual scaling & patching:** No automatic horizontal scaling or OS patching `[Engineering Judgment]`.
- **When we would choose differently:** For a multi-campus production deployment requiring high availability and zero-downtime rolling deploys, we would migrate stateless frontend/backend containers to **ECS Fargate behind an ALB** and move PostgreSQL to **Multi-AZ Amazon RDS**.

### References
- AWS Documentation — *Amazon EC2 Instance Types*: https://aws.amazon.com/ec2/instance-types/
- AWS Documentation — *IAM Roles for Amazon EC2*: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-roles-for-amazon-ec2.html
- AWS Documentation — *Amazon ECS on AWS Fargate*: https://docs.aws.amazon.com/AmazonECS/latest/developerguide/AWS_Fargate.html
- AWS Documentation — *AWS Elastic Beanstalk*: https://docs.aws.amazon.com/elasticbeanstalk/latest/dg/Welcome.html

---

## Decision 2: Database and Storage Architecture

- **Decision Question:** How should AIU FindIt separate and persist structured relational data (users, items, claims) versus unstructured binary files (uploaded item photos)?
- **Context / Problem:** The platform stores transactional relational records requiring ACID guarantees alongside user-uploaded JPEG/PNG/WebP photos (up to 5 MB each) that must remain private yet displayable in the browser.

### Alternatives Considered
1. **PostgreSQL on a dedicated Amazon EBS `gp3` volume + Amazon S3 for images (Hybrid):** Relational database files live on a separate encrypted 20 GiB EBS volume mounted at `/mnt/pgdata`; item images live in a private versioned S3 bucket served via 300-second presigned GET URLs.
2. **Amazon RDS for PostgreSQL + Amazon S3:** Managed relational database service with automated backups and patching, paired with S3 for images.
3. **Object Storage (Amazon S3) for both images and active database files:** Attempt to persist PostgreSQL data directly on S3 (e.g., via FUSE mount).

### Comparison Matrix

| Criterion | PostgreSQL on EBS + S3 Images | Amazon RDS + S3 Images | S3 for Active DB Files |
| :--- | :--- | :--- | :--- |
| **Access Pattern Fit** `[Engineering Judgment]` | EBS provides low-latency random block I/O required by PostgreSQL WAL/data files; S3 excels at immutable object storage | Same optimal split; RDS uses EBS under the hood | Unsuitable: S3 is HTTP object storage without POSIX random-write/locking semantics |
| **Durability & Persistence** `[Measured]` / `[Engineering Judgment]` | Survives container recreation (`T3`: count stayed `2` `[Measured]`) and EC2 stop/start; supports EBS snapshots | Automated backups, point-in-time recovery, optional Multi-AZ | High object durability (11 9s), but high corruption risk for live DB files |
| **Security & Isolation** `[Measured]` | DB port `5432` never published and blocked externally (`T6` `[Measured]`); S3 private with Block Public Access + 300s presigned URLs (`T4` `[Measured]`) | Runs in private subnet with SG isolation; S3 private | High misconfiguration risk if bucket is shared |
| **Cost (`us-east-1`)** `[Estimated]` | 20 GiB `gp3` EBS ≈ \$1.60/mo; S3 < \$0.05/mo for MVP | `db.t3.micro`/`db.t4g.micro` Single-AZ ≈ \$12–\$15+/mo + storage (runs separately from EC2) | Low storage cost, but operationally non-viable for PostgreSQL |
| **Operational Effort** `[Engineering Judgment]` | Manual EBS formatting, `/etc/fstab` UUID mount, and snapshot restore | Managed backups, patching, and failover | Very high / unsupported by PostgreSQL |

### Selected Solution & Technical Justification
- **Selected:** **PostgreSQL 16 on a dedicated encrypted 20 GiB `gp3` EBS volume (`/mnt/pgdata`) + Private Amazon S3 (`aiu-findit-images-eg`) for uploaded item images.**
- **Justification:**
  - Matches each workload to the correct cloud storage primitive: **block storage (EBS)** for POSIX random-access relational database I/O and **object storage (S3)** for binary media accessed over HTTPS `[Engineering Judgment]`.
  - Keeps database files isolated from the OS root disk (`/dev/xvda`) and container writable layer; verified in `T3` where recreating `aiu-findit-db` preserved all `items` records (`count = 2`) `[Measured]`.
  - Keeps uploaded images completely private (`T4`: direct S3 URL returned HTTP `403`, while 300-second presigned URLs loaded images in the UI) and enables S3 Versioning + AES256 encryption `[Measured]`.
  - Avoids additional RDS instance cost and stays aligned with CSE363 R4 (EBS) and R5 (S3) requirements `[Estimated]`.

### Trade-Offs and Limitations
- **Manual database operations:** Backups (EBS snapshots), restores (`T5`), and PostgreSQL upgrades are administrator-managed rather than automated like RDS `[Engineering Judgment]`.
- **Single-AZ EBS attachment:** An EBS volume is bound to one Availability Zone (`us-east-1f`), limiting cross-AZ failover `[Engineering Judgment]`.
- **When we would choose differently:** For a real university-wide rollout with strict RPO/RTO SLAs, we would migrate PostgreSQL to **Amazon RDS (Multi-AZ)** while keeping **Amazon S3** (optionally fronted by CloudFront) for images.

### References
- AWS Documentation — *Amazon EBS Volume Types (`gp3`)*: https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volume-types.html
- AWS Documentation — *Amazon S3 Block Public Access*: https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html
- AWS Documentation — *Sharing Objects with Presigned URLs*: https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html
- AWS Documentation — *Amazon RDS for PostgreSQL*: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_PostgreSQL.html

---

## Decision 3: Container Deployment Architecture

- **Decision Question:** Should AIU FindIt be packaged as a single combined container, multiple cooperating Docker Compose services, or a managed Kubernetes/ECS cluster?
- **Context / Problem:** The application requires a static React frontend behind a reverse proxy, a Python FastAPI API server, and a PostgreSQL database, with clear network boundaries, health checks, and fast recovery.

### Alternatives Considered
1. **Multiple cooperating containers using Docker Compose (`frontend`, `backend`, `db`):** Each service has its own image/Dockerfile, health check, restart policy (`unless-stopped`), and communicates over an internal Compose bridge network.
2. **Single combined "fat" container:** Bundle Nginx, Uvicorn/FastAPI, and PostgreSQL inside one container managed by `supervisord`.
3. **Managed container orchestration (Amazon EKS / Kubernetes):** Deploy pods, services, StatefulSets, and Ingress controllers across a cluster.

### Comparison Matrix

| Criterion | Multi-Container Docker Compose | Single Combined Container | Managed Orchestration (EKS) |
| :--- | :--- | :--- | :--- |
| **Separation of Concerns** `[Engineering Judgment]` | Clean isolation: Nginx (`nginx:1.27-alpine`), FastAPI (`python:3.10-slim`, non-root `appuser`), PostgreSQL (`postgres:16-alpine`) | Poor: mixed runtimes, conflicting dependencies, root process supervisor | Excellent pod-level isolation |
| **Network Security** `[Measured]` | Only `frontend` publishes port `80`; `backend:8000` and `db:5432` are internal-only (`T2`, `T6` `[Measured]`) | Harder to isolate DB from web tier inside shared localhost namespace | Strong NetworkPolicies, higher config complexity |
| **Health Checks & Recovery** `[Measured]` | Independent health checks (`pg_isready`, `/health`, `wget`) and `depends_on: service_healthy`; `frontend` recovered in **2s** (`T8` `[Measured]`) and `db` recreated in **0.6s** without restarting `frontend`/`backend` (`T3` `[Measured]`) | Restarting one crashed process risks interrupting all services | Automated self-healing and rolling updates |
| **Build Efficiency & Image Quality** `[Engineering Judgment]` | Multi-stage Node→Nginx frontend build + non-root backend build + root `.dockerignore` | Large monolithic image; any UI change forces full rebuild | Same clean images, plus ECR/Helm/manifests overhead |
| **Cost & Complexity** `[Estimated]` | Free on existing EC2; simple YAML (`compose.prod.yaml`) | Free on existing EC2, but anti-pattern for Docker | EKS control plane alone costs ~\$73/mo + worker nodes (violates Learner Lab budget) |

### Selected Solution & Technical Justification
- **Selected:** **Three cooperating containers orchestrated via Docker Compose (`compose.prod.yaml`).**
- **Justification:**
  - Directly satisfies Docker best practices (one primary concern per container) and CSE363 R6 requirements (multi-stage frontend build, non-root backend user `appuser`, `.dockerignore`, health-based startup ordering, internal Compose networking) `[Engineering Judgment]`.
  - Allows independent service lifecycle operations: in `T3`, recreating `aiu-findit-db` (`0.6s`) left `aiu-findit-frontend` and `aiu-findit-backend` untouched; in `T8`, restarting `aiu-findit-frontend` restored HTTP `200` in **2 seconds** `[Measured]`.
  - Provides parity between local development (`compose.yaml`) and EC2 production (`compose.prod.yaml`) `[Engineering Judgment]`.

### Trade-Offs and Limitations
- **Single-host orchestration:** Docker Compose does not reschedule containers onto another host if the EC2 instance itself fails `[Engineering Judgment]`.
- **Brief downtime on container rebuilds:** Recreating `backend` or `frontend` during deployment causes a few seconds of downtime (no blue/green load balancer) `[Engineering Judgment]`.
- **When we would choose differently:** Once multi-node availability, autoscaling, or zero-downtime rolling updates are required, we would reuse the exact same `backend.Dockerfile` and `frontend.Dockerfile` images on **Amazon ECS** or **EKS**.

### References
- Docker Documentation — *Docker Compose Overview*: https://docs.docker.com/compose/
- Docker Documentation — *Best Practices for Writing Dockerfiles (Multi-Stage & Non-Root)*: https://docs.docker.com/build/building/best-practices/
- Docker Documentation — *Networking in Compose*: https://docs.docker.com/compose/how-tos/networking/
