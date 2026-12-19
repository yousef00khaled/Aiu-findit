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
