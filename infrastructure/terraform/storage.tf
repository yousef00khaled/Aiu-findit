# ---------- Amazon S3 (Private Item Image Storage) ----------

resource "aws_s3_bucket" "images" {
  bucket = var.s3_bucket_name

  lifecycle {
    prevent_destroy = true
  }

  tags = {
    Name = "${var.project_name}-images"
  }
}

resource "aws_s3_bucket_versioning" "images" {
  bucket = aws_s3_bucket.images.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "images" {
  bucket = aws_s3_bucket.images.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "images" {
  bucket = aws_s3_bucket.images.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "images" {
  bucket = aws_s3_bucket.images.id

  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

# ---------- Amazon EBS (Persistent PostgreSQL Storage) ----------

resource "aws_ebs_volume" "pgdata" {
  availability_zone = aws_subnet.public.availability_zone
  size              = var.ebs_volume_size_gb
  type              = var.ebs_volume_type
  encrypted         = true

  tags = {
    Name = "${var.project_name}-pgdata-ebs"
  }
}
