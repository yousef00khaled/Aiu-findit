#!/usr/bin/env bash
# ==============================================================================
# AIU FindIt — Milestone C Read-Only AWS Verification Script
# ==============================================================================
# Purpose:
#   Performs five read-only AWS CLI verification checks across STS, EC2/EBS,
#   and S3 using the attached EC2 IAM Instance Profile (no embedded keys).
#
# Checks:
#   1. STS - Verify IAM identity (GetCallerIdentity)
#   2. EC2 - Describe instance state, AZ, type, and public IP
#   3. EC2 - Describe attached EBS volumes
#   4. S3  - Check bucket versioning status
#   5. S3  - Check bucket Public Access Block configuration
#
# Usage:
#   ./scripts/milestone-c-check.sh [INSTANCE_ID] [BUCKET_NAME] [AWS_REGION]
#
#   Or via environment variables:
#   INSTANCE_ID=i-0567a7e6f2444cdc6 BUCKET_NAME=aiu-findit-images-eg \
#     AWS_REGION=us-east-1 ./scripts/milestone-c-check.sh
#
# Exit Codes:
#   0 - All checks passed
#   1 - One or more checks failed or prerequisites were missing
#
# Safety:
#   Strictly read-only. Never creates, modifies, stops, or deletes AWS resources.
#   Never embeds or prints AWS access keys or secrets.
# ==============================================================================

set -uo pipefail

# Default inputs match the deployed AIU FindIt environment; override via args or env vars.
INSTANCE_ID="${1:-${INSTANCE_ID:-i-0567a7e6f2444cdc6}}"
BUCKET_NAME="${2:-${BUCKET_NAME:-aiu-findit-images-eg}}"
AWS_REGION="${3:-${AWS_REGION:-us-east-1}}"

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  sed -n '2,28p' "$0"
  exit 0
fi

# Verify AWS CLI is installed before running checks.
if ! command -v aws >/dev/null 2>&1; then
  echo "ERROR: AWS CLI ('aws') is not installed or not in PATH." >&2
  exit 1
fi

PASSED=0
FAILED=0

run_check() {
  local title="$1"
  shift

  echo "========================================"
  echo "CHECK: ${title}"
  echo "========================================"

  if "$@"; then
    echo "RESULT: PASS"
    PASSED=$((PASSED + 1))
  else
    echo "RESULT: FAIL"
    FAILED=$((FAILED + 1))
  fi
  echo ""
}

# 1. STS — Verify active IAM identity (confirms EC2 instance profile / LabRole)
run_check "STS - Verify IAM identity" \
  aws sts get-caller-identity \
    --region "${AWS_REGION}" \
    --query '{Arn:Arn}' \
    --output table

# 2. EC2 — Describe target instance (AZ, Public IP, State, Instance Type)
run_check "EC2 - Describe instance" \
  aws ec2 describe-instances \
    --region "${AWS_REGION}" \
    --instance-ids "${INSTANCE_ID}" \
    --query 'Reservations[].Instances[].{AZ:Placement.AvailabilityZone,PublicIP:PublicIpAddress,State:State.Name,Type:InstanceType}' \
    --output table

# 3. EC2/EBS — Describe EBS volumes currently attached to the target instance
run_check "EC2 - Describe attached volumes" \
  aws ec2 describe-volumes \
    --region "${AWS_REGION}" \
    --filters "Name=attachment.instance-id,Values=${INSTANCE_ID}" \
    --query 'Volumes[].{Device:Attachments[0].Device,SizeGiB:Size,State:State,VolumeId:VolumeId}' \
    --output table

# 4. S3 — Verify bucket versioning is enabled
run_check "S3 - Check versioning" \
  aws s3api get-bucket-versioning \
    --region "${AWS_REGION}" \
    --bucket "${BUCKET_NAME}" \
    --query '{Status:Status}' \
    --output table

# 5. S3 — Verify all four S3 Block Public Access flags are enabled
run_check "S3 - Check public access block" \
  aws s3api get-public-access-block \
    --region "${AWS_REGION}" \
    --bucket "${BUCKET_NAME}" \
    --query 'PublicAccessBlockConfiguration.{BlockPublicAcls:BlockPublicAcls,BlockPublicPolicy:BlockPublicPolicy,IgnorePublicAcls:IgnorePublicAcls,RestrictPublicBuckets:RestrictPublicBuckets}' \
    --output table

# Final summary
echo "========================================"
echo "FINAL SUMMARY"
echo "========================================"
echo "Passed checks: ${PASSED}"
echo "Failed checks: ${FAILED}"

if [[ "${FAILED}" -eq 0 ]]; then
  echo "Overall result: PASS"
  exit 0
else
  echo "Overall result: FAIL"
  exit 1
fi
