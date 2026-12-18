locals {
  vpc_prefix     = tonumber(split("/", var.vpc_cidr)[1])
  public_ip      = split("/", var.public_subnet_cidr)[0]
  public_prefix  = tonumber(split("/", var.public_subnet_cidr)[1])
  private_ip     = split("/", var.private_subnet_cidr)[0]
  private_prefix = tonumber(split("/", var.private_subnet_cidr)[1])

  vpc_network = cidrsubnet(var.vpc_cidr, 0, 0)

  public_in_vpc = (
    local.public_prefix >= local.vpc_prefix &&
    cidrsubnet("${local.public_ip}/${local.vpc_prefix}", 0, 0) == local.vpc_network
  )

  private_in_vpc = (
    local.private_prefix >= local.vpc_prefix &&
    cidrsubnet("${local.private_ip}/${local.vpc_prefix}", 0, 0) == local.vpc_network
  )

  min_subnet_prefix = min(local.public_prefix, local.private_prefix)
  subnets_non_overlapping = (
    cidrsubnet("${local.public_ip}/${local.min_subnet_prefix}", 0, 0) !=
    cidrsubnet("${local.private_ip}/${local.min_subnet_prefix}", 0, 0)
  )
}

resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = "${var.project_name}-vpc"
  }
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name = "${var.project_name}-igw"
  }
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = var.public_subnet_cidr
  map_public_ip_on_launch = true

  lifecycle {
    precondition {
      condition     = local.public_in_vpc
      error_message = "public_subnet_cidr (${var.public_subnet_cidr}) must be contained within vpc_cidr (${var.vpc_cidr})."
    }
  }

  tags = {
    Name = "${var.project_name}-public-subnet"
    Tier = "public"
  }
}

resource "aws_subnet" "private" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = var.private_subnet_cidr
  map_public_ip_on_launch = false

  lifecycle {
    precondition {
      condition     = local.private_in_vpc
      error_message = "private_subnet_cidr (${var.private_subnet_cidr}) must be contained within vpc_cidr (${var.vpc_cidr})."
    }

    precondition {
      condition     = local.subnets_non_overlapping
      error_message = "public_subnet_cidr (${var.public_subnet_cidr}) and private_subnet_cidr (${var.private_subnet_cidr}) must not overlap."
    }
  }

  tags = {
    Name = "${var.project_name}-private-subnet"
    Tier = "private"
  }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }

  tags = {
    Name = "${var.project_name}-public-rt"
  }
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id

  # Intentionally has no 0.0.0.0/0 route and no NAT Gateway (local VPC traffic only).
  tags = {
    Name = "${var.project_name}-private-rt"
  }
}

resource "aws_route_table_association" "private" {
  subnet_id      = aws_subnet.private.id
  route_table_id = aws_route_table.private.id
}
