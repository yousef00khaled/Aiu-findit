# AIU FindIt — AWS CLI Automation Reference

This document describes the reusable, read-only AWS CLI verification script [`scripts/milestone-c-check.sh`](../../scripts/milestone-c-check.sh) used to verify the deployed AIU FindIt cloud infrastructure (CSE363 **R7** and **T7**).

---

## 1. Script Overview

- **Location:** `scripts/milestone-c-check.sh`
- **Services Covered:** AWS STS, Amazon EC2 / EBS, and Amazon S3 (3 AWS services, 5 distinct operations)
- **Authentication:** Uses the EC2 IAM Instance Profile (`LabInstanceProfile` / `LabRole`) via IMDSv2 / default AWS credential chain. **Zero hardcoded credentials or access keys.**
- **Safety:** Strictly **read-only** (`get-*` and `describe-*` calls only). Uses `set -uo pipefail`, checks that `aws` CLI is installed, tracks pass/fail counts, and exits with `0` only if all checks succeed (`1` otherwise).

---

## 2. Inputs & Usage

```bash
# Default invocation (uses the deployed AIU FindIt resources)
./scripts/milestone-c-check.sh

# Custom positional arguments: [INSTANCE_ID] [BUCKET_NAME] [AWS_REGION]
./scripts/milestone-c-check.sh i-0567a7e6f2444cdc6 aiu-findit-images-eg us-east-1

# Or via environment variables
INSTANCE_ID=i-0567a7e6f2444cdc6 BUCKET_NAME=aiu-findit-images-eg AWS_REGION=us-east-1 \
  ./scripts/milestone-c-check.sh

# Show built-in help
./scripts/milestone-c-check.sh --help
```

---

## 3. Checks Performed & Verified T7 Output (December 19, 2026)

| # | AWS Service | AWS CLI Command | Expected Result | Verified Output on EC2 (`T7`) | Status |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | **STS** | `aws sts get-caller-identity` | Returns assumed role ARN for `LabRole` on `i-0567a7e6f2444cdc6` | `arn:aws:sts::288422031868:assumed-role/LabRole/i-0567a7e6f2444cdc6` | **PASS** |
| 2 | **EC2** | `aws ec2 describe-instances` | Instance `running`, `t3.small`, public IP assigned, AZ `us-east-1f` | `AZ: us-east-1f`, `PublicIP: 32.198.86.79`, `State: running`, `Type: t3.small` | **PASS** |
| 3 | **EC2 / EBS** | `aws ec2 describe-volumes` | Lists attached `in-use` EBS volumes for the instance | Two attached 20 GiB `in-use` volumes: `/dev/xvda` (`vol-081cb2526e928e516`) and `/dev/sdf` (`vol-07dec23aa2ac05d94`) | **PASS** |
| 4 | **S3** | `aws s3api get-bucket-versioning` | `Status: Enabled` | `Status: Enabled` | **PASS** |
| 5 | **S3** | `aws s3api get-public-access-block` | All four Public Access Block flags `True` | `BlockPublicAcls: True`, `BlockPublicPolicy: True`, `IgnorePublicAcls: True`, `RestrictPublicBuckets: True` | **PASS** |

**Final Summary Observed (`T7`):**
- `Passed checks: 5`
- `Failed checks: 0`
- `Overall result: PASS`

**Evidence Screenshots:**
- `TEST Project/T7 – AWS CLI Automation/Screenshot 2026-12-19 170128.png`
- `TEST Project/T7 – AWS CLI Automation/Screenshot 2026-12-19 170136.png`

---

## 4. AWS CLI vs. AWS Management Console (R7 Analysis)

- **Key Advantage of AWS CLI:** **Repeatability and automation.** A single script (`milestone-c-check.sh`) verifies five security and operational controls across STS, EC2, EBS, and S3 in seconds with identical formatting and deterministic exit codes—eliminating human clicking errors and enabling future CI or scheduled health checks.
- **Key Limitation of AWS CLI:** **Higher syntax/discovery barrier and weaker visual overview.** Unlike the AWS Management Console, the CLI requires knowing exact service subcommands, JMESPath `--query` expressions, and resource IDs, and does not provide visual topology diagrams or interactive graphs (such as CloudWatch charts or VPC resource maps).
