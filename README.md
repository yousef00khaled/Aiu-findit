# AIU FindIt – Campus Lost-and-Found Platform

AIU FindIt is a cloud-based web platform that helps students and staff at AIU report, search for, and recover lost items on campus. It is developed as a university cloud computing project and is designed to run on AWS using containers and Infrastructure as Code.

---

## Problem Statement

Lost items on campus are usually handled informally: posts in group chats, notes on boards, or a physical lost-and-found desk with limited hours. This makes it hard to:

- Know whether a lost item has already been found.
- Search through found items quickly.
- Verify that the person claiming an item is the real owner.
- Track which items have been successfully returned.

AIU FindIt provides a single, centralized, and searchable place to manage the whole lost-and-found process.

---

## Project Objectives

- Provide a simple web interface to report lost and found items.
- Allow users to search and filter items by keyword, category, location, and date.
- Support a claim process so owners can request items and reviewers can approve or reject claims.
- Track the full lifecycle of an item until it is marked as returned.
- Store item images securely in cloud storage (Amazon S3).
- Package the application with Docker for consistent local and cloud environments.
- Provision cloud infrastructure on AWS using Terraform.
- Automate checks with a CI pipeline using GitHub Actions.

---

## Main User Workflows

### 1. Report Lost or Found Items
A user creates a report describing an item they lost or found, including title, description, category, location, date, and an optional image.

### 2. Search for Items
Users browse and search reported items using keywords and filters (category, location, date, lost/found type) to find possible matches.

### 3. Submit and Review Claims
A user who believes a found item belongs to them submits a claim with supporting details. The reporter or an administrator reviews the claim and approves or rejects it.

### 4. Mark Items as Returned
Once an approved claim is completed and the item is handed over, the item is marked as **Returned** and removed from the active listings.

---

## Technology Stack

| Layer                  | Technology               |
| ---------------------- | ------------------------ |
| Frontend               | React + Vite             |
| Backend                | Python + FastAPI         |
| Database               | PostgreSQL               |
| ORM                    | SQLAlchemy               |
| Containers             | Docker + Docker Compose  |
| Cloud Provider         | AWS                      |
| Infrastructure as Code | Terraform                |
| Continuous Integration | GitHub Actions           |
| Image Storage          | Amazon S3                |

---

## High-Level Architecture

```text
   Browser (User)
        │
        ▼
 ┌───────────────┐        ┌──────────────────┐
 │   Frontend    │  HTTP  │     Backend      │
 │ React + Vite  │ ─────▶ │ FastAPI (Python) │
 └───────────────┘  REST  └──────────────────┘
                              │          │
                   SQLAlchemy │          │ AWS SDK
                              ▼          ▼
                     ┌────────────┐  ┌───────────┐
                     │ PostgreSQL │  │ Amazon S3 │
                     │  Database  │  │  (Images) │
                     └────────────┘  └───────────┘
```

- The **frontend** is a single-page React application that calls the backend REST API.
- The **backend** contains the business logic, validates requests, and talks to the database and S3.
- **PostgreSQL** stores users, items, and claims.
- **Amazon S3** stores uploaded item images.
- All services run in **Docker** containers locally and are deployed to **AWS**, with infrastructure defined in **Terraform**.

See [docs/architecture.md](docs/architecture.md) for more details.

---

## Repository Structure

```text
aiu-findit/
├── frontend/                 # React + Vite web application
├── backend/                  # FastAPI backend service
│   ├── app/
│   │   ├── api/              # API routes / endpoints
│   │   ├── core/             # Configuration and settings
│   │   ├── models/           # SQLAlchemy database models
│   │   ├── schemas/          # Request/response schemas
│   │   ├── services/         # Business logic
│   │   └── db/               # Database connection and session
│   └── tests/                # Backend tests
├── infrastructure/
│   └── terraform/            # AWS infrastructure as code
├── docker/                   # Docker-related files
├── docs/                     # Project documentation
├── scripts/                  # Helper scripts
├── .github/workflows/        # GitHub Actions CI pipelines
├── .env.example              # Example environment variables
├── compose.yaml              # Docker Compose configuration
└── README.md
```

---

## Current Development Status

🚧 **Phase 1 – Repository and project setup (in progress)**

- [x] Project directory structure created
- [x] Initial documentation added
- [x] Base configuration files added (`.gitignore`, `.env.example`, `compose.yaml`)
- [ ] Backend and database development
- [ ] Frontend development
- [ ] Docker and local integration
- [ ] AWS infrastructure
- [ ] AWS deployment and integration
- [ ] Testing, documentation, and final validation

See [docs/development-plan.md](docs/development-plan.md) for the full plan.

---

## Getting Started

Setup instructions will be added once the backend, frontend, and Docker configuration are implemented.

1. Copy `.env.example` to `.env` and fill in your own local values.
2. Never commit the `.env` file or any real credentials.
