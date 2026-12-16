# Architecture Overview

This document describes the **planned** high-level architecture of AIU FindIt, aligned with the approved university project proposal. Implementation details may be refined during development, but the primary AWS deployment design described in Section 5 is the approved target.

---

## 1. Components

| Component      | Technology              | Responsibility                                              |
| -------------- | ----------------------- | ----------------------------------------------------------- |
| Frontend       | React + Vite            | User interface for reporting, searching, and claiming items |
| Backend API    | Python + FastAPI        | REST API, validation, business logic                        |
| ORM            | SQLAlchemy              | Maps Python classes to database tables                      |
| Database       | PostgreSQL (container)  | Stores users, items, and claims                             |
| Image Storage  | Amazon S3               | Stores uploaded item images                                 |
| Containers     | Docker + Docker Compose | Runs the application and database containers               |
| Compute        | Amazon EC2 (Linux)      | Single host that runs Docker Compose in AWS                 |
| DB Storage     | Amazon EBS              | Separate volume for persistent PostgreSQL data              |
| Infrastructure | Terraform               | Defines AWS resources as code                               |
| CI             | GitHub Actions          | Runs automated checks on every push / pull request          |

---

## 2. Request Flow

```text
User ──▶ Frontend (React) ──▶ Backend API (FastAPI) ──▶ PostgreSQL
                                     │
                                     └──────────────▶ Amazon S3 (images)
```

1. The user interacts with the React frontend in the browser.
2. The frontend sends HTTP requests (JSON) to the FastAPI backend.
3. The backend validates input, applies business rules, and reads/writes data in PostgreSQL through SQLAlchemy.
4. When an image is uploaded, the backend stores it in Amazon S3 and saves only the image reference (object key) in the database.

---

## 3. Backend Structure

The backend follows a simple layered structure:

| Folder          | Purpose                                                        |
| --------------- | -------------------------------------------------------------- |
| `app/api/`      | API route definitions (endpoints)                              |
| `app/core/`     | Application configuration and settings (read from environment) |
| `app/models/`   | SQLAlchemy models (database tables)                            |
| `app/schemas/`  | Request and response schemas (data validation)                 |
| `app/services/` | Business logic (e.g. claim approval, S3 uploads)               |
| `app/db/`       | Database engine and session setup                              |
| `tests/`        | Automated backend tests                                        |

---

## 4. Planned Core Data Entities

These are initial ideas and will be finalized during backend development.

- **User** – a student, staff member, or administrator.
- **Item** – a lost or found item (title, description, category, location, date, image, status).
- **Claim** – a request by a user to claim a found item (status: pending, approved, rejected).

**Item status lifecycle (planned):**

```text
Reported (Lost / Found) ──▶ Claimed (pending review) ──▶ Returned
```

---

## 5. AWS Deployment Architecture (Primary – Approved)

The approved deployment uses **one Linux EC2 instance** running **Docker Compose**. The application containers and the PostgreSQL database container all run on this single instance. PostgreSQL data is stored on a **separate EBS volume**, and item images are stored in **Amazon S3**.

### 5.1 Diagram

```text
                         Internet (users)
                               │  HTTP/HTTPS (80/443)
                               ▼
                     ┌───────────────────┐
                     │ Internet Gateway  │
                     └─────────┬─────────┘
                               │
┌──────────────────────────────┼─────────────────────────────────┐
│ VPC                          ▼                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ Public Subnet  (route 0.0.0.0/0 ──▶ Internet Gateway)    │  │
│  │                                                          │  │
│  │  ┌────────────────────────────────────────────────────┐  │  │
│  │  │ EC2 Instance (Linux)     Security Group: app-sg    │  │  │
│  │  │ IAM Instance Profile (provided Learner Lab role)   │  │  │
│  │  │                                                    │  │  │
│  │  │  Docker Compose (internal Docker network)          │  │  │
│  │  │  ┌──────────┐    ┌──────────┐    ┌────────────┐    │  │  │
│  │  │  │ frontend │──▶ │ backend  │──▶ │ postgres   │    │  │  │
│  │  │  └──────────┘    └──────────┘    └─────┬──────┘    │  │  │
│  │  │                                        │           │  │  │
│  │  │                         mounted at /mnt/pgdata     │  │  │
│  │  └────────────────────────────────────────┼───────────┘  │  │
│  │                                           ▼              │  │
│  │                               ┌──────────────────────┐   │  │
│  │                               │ EBS Data Volume      │   │  │
│  │                               │ (PostgreSQL data)    │   │  │
│  │                               └──────────────────────┘   │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ Private Subnet  (local VPC routes only, no Internet)     │  │
│  │ No EC2 instance in the primary deployment                │  │
│  └──────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────┘

  backend (on EC2) ──HTTPS, temporary IAM role credentials──▶ ┌──────────────────┐
                                                              │ Amazon S3 Bucket │
                                                              │ (item images)    │
                                                              └──────────────────┘
```

### 5.2 Amazon EC2 (Compute)

- **One** Linux EC2 instance (e.g. Amazon Linux or Ubuntu) in the **public subnet**.
- Docker and Docker Compose are installed on the instance.
- Docker Compose runs:
  - the **frontend** container (serves the React build),
  - the **backend** container (FastAPI),
  - the **PostgreSQL** container.
- The instance size will be chosen within the limits allowed by the Learner Lab.

### 5.3 Amazon EBS (Persistent Database Storage)

- A **separate EBS volume** (in addition to the instance's root volume) is attached to the EC2 instance.
- The volume is formatted and mounted on the host, for example at `/mnt/pgdata`.
- The PostgreSQL container stores its data directory on this mounted path (via a Docker bind mount).
- This keeps the database data separate from the operating system disk. If containers are recreated, the data is kept.
- *(Optional)* EBS snapshots may be used for backups if allowed by the Learner Lab.

### 5.4 Amazon S3 (Image Storage)

- One S3 bucket stores uploaded item images.
- **Block Public Access** is enabled; the bucket is not publicly writable.
- The backend uploads images and stores only the object key in PostgreSQL.
- Images are served to users through the backend (for example, using short-lived pre-signed URLs).

### 5.5 IAM (Access to S3)

- The EC2 instance uses the **IAM instance profile/role provided by the Learner Lab** (for example, `LabInstanceProfile` / `LabRole`).
- The backend uses the AWS SDK for Python (boto3), which automatically obtains temporary credentials from the instance profile.
- **No AWS access keys are stored** in code, in `.env` files, in Docker images, or in the repository.

### 5.6 VPC and Networking

| Element          | Design                                                                                     |
| ---------------- | ------------------------------------------------------------------------------------------ |
| VPC              | One dedicated VPC for the project                                                          |
| Public subnet    | Hosts the EC2 instance; has a route to the Internet Gateway                                |
| Private subnet   | Included in the network design; no direct route to the Internet; no instance in the primary deployment |
| Internet Gateway | Attached to the VPC so the public subnet can reach the Internet                            |
| Route tables     | Public route table: `0.0.0.0/0 → Internet Gateway`. Private route table: local VPC traffic only |

> **Note:** The private subnet is part of the approved network design to show proper public/private separation. The primary deployment does **not** require a second EC2 instance in the private subnet, and no NAT Gateway is planned (it is a paid service).

### 5.7 Security Groups

**EC2 Security Group (`app-sg`) – inbound rules:**

| Port | Protocol | Source                     | Purpose                         |
| ---- | -------- | -------------------------- | ------------------------------- |
| 80   | TCP      | `0.0.0.0/0`                | HTTP access to the application  |
| 443  | TCP      | `0.0.0.0/0`                | HTTPS (if configured)           |
| 22   | TCP      | Administrator's IP only    | SSH for administration          |

- **Outbound:** allowed (needed for S3 access, package updates, and pulling Docker images).
- **PostgreSQL port 5432 is NOT opened** in the Security Group.

### 5.8 Database Isolation

- The PostgreSQL container is reachable **only** on the internal Docker Compose network.
- The database port is **not published** to the EC2 host (no `ports:` mapping for PostgreSQL in `compose.yaml`).
- Only the backend container connects to the database.
- The database password is supplied through a `.env` file on the EC2 instance, which is never committed.

---

## 6. Environments

### Local Development
- All services (frontend, backend, PostgreSQL) run with Docker Compose using `compose.yaml`.
- Configuration is provided through a local `.env` file (based on `.env.example`).
- PostgreSQL data is stored in a local Docker volume.

### AWS (Primary Deployment)
- The same Docker Compose setup runs on the single EC2 instance described in Section 5.
- PostgreSQL data is stored on the attached EBS volume.
- Images are stored in S3 and accessed through the IAM instance profile.

---

## 7. Infrastructure as Code (Terraform)

All AWS resources will be defined in `infrastructure/terraform/`:

- VPC, public subnet, private subnet, Internet Gateway, and route tables
- Security Group for the EC2 instance
- EC2 instance using the provided IAM instance profile
- Separate EBS volume and its attachment to the EC2 instance
- S3 bucket with Block Public Access enabled

> **Learner Lab restrictions:** The AWS Academy Learner Lab limits some actions (for example, creating new IAM roles, and certain instance types or regions). The Terraform configuration will be written to work within these limits, for example by referencing the **existing** Lab instance profile instead of creating a new IAM role. If a resource cannot be created through Terraform in the Learner Lab, this will be documented together with the manual step used instead.

---

## 8. Continuous Integration

GitHub Actions workflows (in `.github/workflows/`) will be added to:

- Run backend tests and linting.
- Build the frontend.
- Build Docker images.
- Validate Terraform formatting and configuration (`terraform fmt -check`, `terraform validate`).

---

## 9. Security Principles

- No secrets or credentials are stored in the repository.
- Configuration is passed through environment variables (`.env` on the host, never committed).
- AWS access from EC2 uses the IAM instance profile; **no AWS access keys** are embedded anywhere.
- The PostgreSQL port is not publicly exposed and not opened in the Security Group.
- SSH access is restricted to the administrator's IP address.
- The S3 bucket has Block Public Access enabled and is not publicly writable.

---

## 10. Optional Alternatives (Not Part of the Primary Architecture)

The following are **optional** ideas only. They are **not** part of the approved primary deployment and would require separate approval (and may add cost or be restricted in the Learner Lab):

- *(Optional)* Moving the PostgreSQL container to a second EC2 instance in the private subnet.
- *(Optional)* Using an Elastic IP to keep a fixed public IP address for the EC2 instance.
- *(Optional)* Automated EBS snapshots for database backups.
