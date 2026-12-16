# Development Plan

This document outlines the main implementation phases of AIU FindIt, aligned with the approved project proposal. See [architecture.md](architecture.md) for the full architecture description.

| # | Phase                                        | Status         |
| - | -------------------------------------------- | -------------- |
| 1 | Repository and project setup                 | 🚧 In progress |
| 2 | Backend and database development             | ⏳ Not started |
| 3 | Frontend development                         | ⏳ Not started |
| 4 | Docker and local integration                 | ⏳ Not started |
| 5 | AWS infrastructure                           | ⏳ Not started |
| 6 | AWS deployment and integration               | ⏳ Not started |
| 7 | Testing, documentation, and final validation | ⏳ Not started |

---

## Phase 1 – Repository and Project Setup

- Create the GitHub repository and clone it locally.
- Create the project directory structure.
- Add initial documentation (`README.md`, architecture, development plan).
- Add base configuration files (`.gitignore`, `.env.example`, `compose.yaml`).

## Phase 2 – Backend and Database Development

- Set up the FastAPI application and configuration.
- Configure the PostgreSQL connection using SQLAlchemy.
- Create database models for users, items, and claims.
- Implement API endpoints for:
  - Reporting lost and found items.
  - Searching and filtering items.
  - Submitting and reviewing claims.
  - Marking items as returned.
- Add image upload support (Amazon S3) using boto3, relying on the default AWS credential chain (no access keys in code).
- Write basic backend tests.

## Phase 3 – Frontend Development

- Set up the React + Vite project.
- Build pages for reporting, searching, viewing, and claiming items.
- Build a claim review view and returned-item handling.
- Connect the frontend to the backend API.

## Phase 4 – Docker and Local Integration

- Write Dockerfiles for the backend and frontend.
- Add services (frontend, backend, PostgreSQL) to `compose.yaml`.
- Keep PostgreSQL on the internal Docker network only (do not publish port 5432).
- Make the PostgreSQL data directory configurable so it can use a local Docker volume locally and the EBS mount path on EC2.
- Run the full application locally with Docker Compose.
- Verify end-to-end workflows locally.

## Phase 5 – AWS Infrastructure (Terraform)

Write Terraform configuration in `infrastructure/terraform/` for the approved architecture, within the permissions of the AWS Academy Learner Lab.

- **VPC and networking**
  - Create one VPC.
  - Create one **public subnet** and one **private subnet**.
  - Create and attach an **Internet Gateway**.
  - Public route table with `0.0.0.0/0 → Internet Gateway`, associated with the public subnet.
  - Private route table with local VPC routes only, associated with the private subnet (no NAT Gateway).
- **Security Group** for the EC2 instance
  - Allow HTTP (80) and HTTPS (443) from the Internet.
  - Allow SSH (22) only from the administrator's IP address.
  - Do **not** open the PostgreSQL port (5432).
- **IAM**
  - Reference the **existing IAM instance profile/role provided by the Learner Lab** (e.g. `LabInstanceProfile`) instead of creating a new role.
  - Confirm the role has permission to access the project S3 bucket.
- **EC2**
  - Create **one** Linux EC2 instance in the public subnet, attached to the instance profile.
  - Use a user-data script (or a documented manual step) to install Docker and Docker Compose.
- **EBS**
  - Create a **separate EBS volume** in the same Availability Zone as the EC2 instance.
  - Attach the volume to the EC2 instance.
- **S3**
  - Create one S3 bucket for item images.
  - Enable **Block Public Access**.
- **Variables and outputs**
  - Use variables (region, instance type, admin IP, bucket name, etc.) and outputs (public IP, bucket name).
  - Keep secrets and `*.tfvars` files out of the repository.
- **Validation**
  - Run `terraform fmt`, `terraform validate`, and `terraform plan`, then `terraform apply` in the Learner Lab.
  - Document any resource that cannot be managed by Terraform because of Learner Lab restrictions, and the manual step used instead.

## Phase 6 – AWS Deployment and Integration

- Connect to the EC2 instance (SSH from the allowed IP).
- **Prepare the EBS volume:** format it (first time only), mount it at a fixed path (e.g. `/mnt/pgdata`), and add it to `/etc/fstab` so it is mounted automatically after a reboot.
- Copy or clone the project onto the EC2 instance.
- Create the `.env` file on the instance with production values (database password, S3 bucket name, AWS region). Do **not** add AWS access keys.
- Configure the PostgreSQL container to store its data on the EBS mount path.
- Build and start the containers with Docker Compose.
- Verify:
  - The application is reachable through the EC2 public IP / DNS on port 80 (or 443).
  - Image uploads are stored in S3 using the IAM instance profile.
  - Port 5432 is **not** reachable from the Internet.
  - Database data persists after restarting the containers and after rebooting the EC2 instance.

## Phase 7 – Testing, Documentation, and Final Validation

- Add GitHub Actions CI workflows (backend tests, frontend build, Docker image builds, Terraform `fmt`/`validate`).
- Complete testing of all main workflows on the deployed EC2 environment.
- Review security: no secrets in the repository, Security Group rules, S3 Block Public Access, database not exposed.
- Finalize documentation and setup/deployment instructions.
- Prepare the final project demonstration and report.

---

## Optional Enhancements (Not Part of the Approved Scope)

These items are **optional** and would only be added if time allows and if approved. They may add cost or be restricted in the Learner Lab:

- *(Optional)* Elastic IP for a fixed public IP address.
- *(Optional)* EBS snapshots for database backups.
- *(Optional)* Moving PostgreSQL to a second EC2 instance in the private subnet.
