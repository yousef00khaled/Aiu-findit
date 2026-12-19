# AIU FindIt — Operational Monitoring & AWS Cost Analysis

## 1. Operational Monitoring Summary

Because AWS Academy Learner Lab restricts Billing/Cost Explorer and certain CloudWatch operations, operational health is monitored using EC2 status checks, Docker Compose health checks, container logs, and Docker runtime statistics (per CSE363 Section 11 pre-approved alternatives).

### Observed Operational State (December 19, 2026)
- **EC2 Instance (`i-0567a7e6f2444cdc6`):** `running`, `t3.small` (2 vCPU, 2 GiB RAM), AZ `us-east-1f`, private IP `10.0.1.6`, public IP `32.198.86.79` (`T7`).
- **Docker Container Health (`T2`):**
  - `aiu-findit-frontend` (`nginx:1.27-alpine` + React build): `healthy` (`wget` check on `http://127.0.0.1/` every 15s), port `80:80`.
  - `aiu-findit-backend` (`python:3.10-slim` + FastAPI, non-root `appuser`): `healthy` (`http://127.0.0.1:8000/health` every 10s), internal port `8000`.
  - `aiu-findit-db` (`postgres:16-alpine`): `healthy` (`pg_isready` every 10s), internal port `5432`, mounted to `/mnt/pgdata`.
- **Container Logs (`T2`):** Verified live logs confirming PostgreSQL readiness & checkpoints, backend `GET /health 200 OK` responses, and Nginx `GET / 200` responses (`TEST Project/T2 – Container Cooperation/Screenshot 2026-12-19 145031.png`).
- **EBS Storage Architecture:** Root OS volume (`/dev/xvda`, 20 GiB `gp3`, `vol-081cb2526e928e516`) + dedicated PostgreSQL volume (`/dev/sdf`, 20 GiB `gp3`, `vol-07dec23aa2ac05d94`, mounted at `/mnt/pgdata`) + temporary T5 recovery volume (`vol-08e911297637a038e`, 20 GiB `gp3`, attached at `/dev/sdg` → `/dev/nvme2n1`, mounted read-only at `/mnt/pgdata-restore`; detachment not yet verified) + snapshot (`snap-07deb358379e8a460`, 513.5 MiB). *(Any other unused temporary volumes from earlier tests, such as `vol-007402bf75d2a5a35` if still present, should be removed during cleanup.)*
- **S3 Security Configuration (`T4`, `T7`):** `aiu-findit-images-eg` has all 4 Block Public Access settings enabled, Versioning enabled, AES256 encryption enabled, and direct public access blocked (`HTTP 403`).
- **Resource Utilization (`docker stats`):** Live `docker stats --no-stream` output has **not yet been captured** as a screenshot; recommended read-only command to capture before final submission:
  ```bash
  sudo docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}"
  ```

---

## 2. AWS Cost Estimation (`us-east-1`, On-Demand Pricing)

> **Pricing Disclaimer `[Estimated]`:** Figures below are estimates based on published AWS On-Demand pricing for **US East (N. Virginia) `us-east-1`** (AWS Pricing Calculator / official AWS service pricing pages). Exact billing cannot be verified directly inside AWS Academy Learner Lab because Billing & Cost Explorer are restricted.

### Pricing Assumptions
- **Region:** `us-east-1` (US East — N. Virginia).
- **Two usage scenarios shown:**
  1. **Scenario A — Learner Lab Active Usage (Typical Student Project):** EC2 running ~60 hours/month (e.g., 4-hour lab sessions × 15 days), stopped otherwise. *(Note: EBS volumes and snapshots still accrue charges 24/7 even while EC2 is stopped!)*
  2. **Scenario B — Always-On 24/7 (730 hours/month):** Full continuous monthly cost if operated nonstop outside Learner Lab.
- **S3 Usage Estimate:** ~0.1 GB stored images + ~2,000 `GET`/`PUT` requests/month.
- **Data Transfer Out:** < 5 GB/month (within the 100 GB/month AWS Free Tier for internet egress; estimated at \$0.00/mo, or \$0.09/GB beyond free tier).

### Estimated Cost Table

| Service / Resource | Configuration & Unit Price (`us-east-1`) | Scenario A: Learner Lab (~60 hrs/mo) `[Estimated]` | Scenario B: Always-On (730 hrs/mo) `[Estimated]` |
| :--- | :--- | :---: | :---: |
| **Amazon EC2** (`i-0567a7e6f2444cdc6`) | `t3.small` Linux On-Demand (\$0.0208/hr) | \$1.25 | \$15.18 |
| **Amazon EBS — Active Volumes** | 2 × 20 GiB `gp3` (Root + PostgreSQL = 40 GiB @ \$0.08/GiB-mo) | \$3.20 | \$3.20 |
| **Amazon EBS — Temporary Recovery Volume** | 1 × 20 GiB `gp3` (`vol-08e911297637a038e` @ \$0.08/GiB-mo) *(T5 cleanup candidate)* | \$1.60 | \$1.60 |
| **Amazon EBS Snapshot** | `snap-07deb358379e8a460` (~0.51 GiB @ \$0.05/GiB-mo) | \$0.03 | \$0.03 |
| **Public IPv4 Address** | In-use EC2 public IPv4 (\$0.005/hr while instance runs) | \$0.30 | \$3.65 |
| **Amazon S3 (`aiu-findit-images-eg`)** | S3 Standard (~0.1 GB @ \$0.023/GB-mo + ~2,000 requests) | < \$0.05 | < \$0.05 |
| **VPC, IGW, Security Groups, IAM** | Custom VPC, 2 subnets, IGW, route tables, SG, `LabRole` | \$0.00 | \$0.00 |
| **NAT Gateway** | Intentionally **not** deployed (saves ~\$32.85/mo + data fees) | \$0.00 | \$0.00 |
| **Data Transfer (Internet Egress)** | Est. < 5 GB/mo (covered by 100 GB/mo free tier; \$0.09/GB above) | \$0.00 | \$0.00 |
| **Estimated Monthly Total** | | **~\$6.43 / month** | **~\$23.71 / month** |

*Unmounting, detaching, and deleting temporary recovery volume(s) (`vol-08e911297637a038e`, and `vol-007402bf75d2a5a35` if still present) during cleanup reduces monthly EBS cost by \$1.60/month per 20 GiB volume (down to ~\$4.83/mo Learner Lab or ~\$22.11/mo 24/7 for the two core volumes).*

---

## 3. Potential Hidden Charges & Learner Lab Limitations

1. **Temporary & Unattached EBS Volumes:** Stopping EC2 stops EC2 compute charges, **not** EBS storage charges. Each temporary 20 GiB recovery volume (`vol-08e911297637a038e`, and any earlier unused volume such as `vol-007402bf75d2a5a35` if still present) costs ~\$1.60/month until deleted.
2. **Public IPv4 Charges:** AWS charges \$0.005/hr for in-use public IPv4 addresses and idle Elastic IPs. No Elastic IP was allocated, keeping costs minimal.
3. **S3 Versioning Storage Accumulation:** Because S3 Versioning is enabled, overwritten or deleted objects retain noncurrent versions and delete markers. Adding an S3 Lifecycle rule to expire noncurrent versions after 30 days prevents gradual storage growth.
4. **NAT Gateway Avoidance:** Omitting a NAT Gateway for the reserved private subnet (`10.0.2.0/24`) avoids ~\$32.85/month in fixed hourly charges.
5. **Learner Lab Session Behavior:** Sessions expire after up to 4 hours, automatically stopping the EC2 instance (EBS and S3 data persist, and the EC2 public IP changes upon restart).

---

## 4. Cleanup Checklist (Do NOT Execute Until After Final Demonstration)

When the course evaluation and live demonstration are fully finished, remove resources in this order to stop all charges:

1. **Verify no active demo is needed** and export any final logs or database dumps if desired.
2. **Unmount, detach, and delete temporary recovery EBS volume(s)** (`vol-08e911297637a038e`, plus any other temporary volume such as `vol-007402bf75d2a5a35` if still present) and **EBS snapshot** (`snap-07deb358379e8a460`) via AWS Console or CLI.
3. **Empty the S3 bucket** (`aiu-findit-images-eg`), including all **object versions and delete markers** (required before deleting a versioned bucket).
4. **Destroy Terraform-managed infrastructure** (after temporarily removing `prevent_destroy = true` on `aws_s3_bucket.images` if tearing down the bucket):
   ```bash
   cd infrastructure/terraform
   terraform destroy
   ```
5. **Confirm zero remaining chargeable resources** in `us-east-1`:
   - EC2 Instances: `0` running/stopped
   - EBS Volumes: `0`
   - EBS Snapshots: `0`
   - Elastic IPs: `0`
   - NAT Gateways / Load Balancers: `0`
   - S3 Buckets: `aiu-findit-images-eg` removed (if full teardown intended)

---

## 5. Official Pricing Sources
- AWS EC2 On-Demand Pricing: https://aws.amazon.com/ec2/pricing/on-demand/
- AWS EBS Pricing: https://aws.amazon.com/ebs/pricing/
- AWS S3 Pricing: https://aws.amazon.com/s3/pricing/
- AWS VPC / Public IPv4 Pricing: https://aws.amazon.com/vpc/pricing/
- AWS Pricing Calculator: https://calculator.aws/
