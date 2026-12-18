variable "aws_region" {
  description = "AWS region where AIU FindIt infrastructure will be provisioned."
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Short project prefix used for resource naming and tags."
  type        = string
  default     = "aiu-findit"
}

variable "vpc_cidr" {
  description = "IPv4 CIDR block for the AIU FindIt VPC."
  type        = string
  default     = "10.0.0.0/16"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR block (for example, 10.0.0.0/16)."
  }
}

variable "public_subnet_cidr" {
  description = "IPv4 CIDR block for the public subnet hosting the EC2 instance."
  type        = string
  default     = "10.0.1.0/24"

  validation {
    condition     = can(cidrnetmask(var.public_subnet_cidr))
    error_message = "public_subnet_cidr must be a valid IPv4 CIDR block (for example, 10.0.1.0/24)."
  }
}

variable "private_subnet_cidr" {
  description = "IPv4 CIDR block for the private subnet (reserved; no NAT Gateway or EC2 in primary deployment)."
  type        = string
  default     = "10.0.2.0/24"

  validation {
    condition     = can(cidrnetmask(var.private_subnet_cidr))
    error_message = "private_subnet_cidr must be a valid IPv4 CIDR block (for example, 10.0.2.0/24)."
  }
}

variable "admin_cidr" {
  description = "Administrator public IPv4 CIDR allowed to SSH into the EC2 instance (for example, 203.0.113.10/32). Must not be 0.0.0.0/0."
  type        = string

  validation {
    condition     = can(cidrnetmask(var.admin_cidr)) && var.admin_cidr != "0.0.0.0/0"
    error_message = "admin_cidr must be a valid IPv4 CIDR block and must not be 0.0.0.0/0."
  }
}

variable "s3_bucket_name" {
  description = "Globally unique Amazon S3 bucket name for AIU FindIt item images (lowercase letters, numbers, and hyphens, 3-63 characters)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.s3_bucket_name))
    error_message = "s3_bucket_name must be 3-63 characters, use only lowercase letters, numbers, and hyphens, and start/end with a letter or number."
  }
}

variable "ebs_volume_size_gb" {
  description = "Size in GiB for the dedicated PostgreSQL EBS volume."
  type        = number
  default     = 20

  validation {
    condition     = var.ebs_volume_size_gb >= 8 && var.ebs_volume_size_gb <= 100
    error_message = "ebs_volume_size_gb must be between 8 and 100 GiB for this project."
  }
}

variable "ebs_volume_type" {
  description = "EBS volume type for PostgreSQL storage (gp3 recommended)."
  type        = string
  default     = "gp3"

  validation {
    condition     = contains(["gp3", "gp2"], var.ebs_volume_type)
    error_message = "ebs_volume_type must be either gp3 or gp2."
  }
}

variable "instance_type" {
  description = "EC2 instance type for the AIU FindIt host. Defaults to t3.small; adjust if needed for Learner Lab restrictions or container memory requirements."
  type        = string
  default     = "t3.small"
}

variable "key_name" {
  description = "Name of an existing EC2 Key Pair in AWS (matching your downloaded Learner Lab PEM file) for SSH access."
  type        = string

  validation {
    condition     = length(trimspace(var.key_name)) > 0
    error_message = "key_name must be a non-empty existing EC2 Key Pair name."
  }
}

variable "iam_instance_profile" {
  description = "Existing IAM Instance Profile attached to the EC2 instance for S3 access (no new IAM roles are created)."
  type        = string
  default     = "LabInstanceProfile"
}
