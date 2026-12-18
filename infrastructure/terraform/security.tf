resource "aws_security_group" "app" {
  name        = "${var.project_name}-app-sg"
  description = "Security group for the AIU FindIt EC2 application host (HTTP and admin SSH only)."
  vpc_id      = aws_vpc.main.id

  tags = {
    Name = "${var.project_name}-app-sg"
  }
}

resource "aws_vpc_security_group_ingress_rule" "http" {
  security_group_id = aws_security_group.app.id
  description       = "Allow public HTTP access to Nginx frontend (initial demonstration)"
  from_port         = 80
  to_port           = 80
  ip_protocol       = "tcp"
  cidr_ipv4         = "0.0.0.0/0"

  tags = {
    Name = "${var.project_name}-allow-http"
  }
}

resource "aws_vpc_security_group_ingress_rule" "ssh" {
  security_group_id = aws_security_group.app.id
  description       = "Allow SSH administration only from the configured admin_cidr"
  from_port         = 22
  to_port           = 22
  ip_protocol       = "tcp"
  cidr_ipv4         = var.admin_cidr

  tags = {
    Name = "${var.project_name}-allow-ssh-admin"
  }
}

resource "aws_vpc_security_group_egress_rule" "all_outbound" {
  security_group_id = aws_security_group.app.id
  description       = "Allow outbound internet access for S3 API, OS updates, and Docker image pulls"
  ip_protocol       = "-1"
  cidr_ipv4         = "0.0.0.0/0"

  tags = {
    Name = "${var.project_name}-allow-all-outbound"
  }
}
