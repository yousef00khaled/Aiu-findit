data "aws_ami" "al2023" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-x86_64"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }

  filter {
    name   = "root-device-type"
    values = ["ebs"]
  }
}

resource "aws_instance" "app" {
  ami                         = data.aws_ami.al2023.id
  instance_type               = var.instance_type
  subnet_id                   = aws_subnet.public.id
  vpc_security_group_ids      = [aws_security_group.app.id]
  key_name                    = var.key_name
  iam_instance_profile        = var.iam_instance_profile
  associate_public_ip_address = true

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 2
  }

  user_data = <<-EOF
    #!/bin/bash
    set -euxo pipefail

    # Install Docker Engine and Git
    dnf install -y docker git

    # Install Docker Compose v2 CLI plugin
    mkdir -p /usr/local/lib/docker/cli-plugins
    curl -fsSL "https://github.com/docker/compose/releases/download/v2.32.4/docker-compose-linux-x86_64" \
      -o /usr/local/lib/docker/cli-plugins/docker-compose
    chmod 0755 /usr/local/lib/docker/cli-plugins/docker-compose

    # Enable and start Docker, and grant docker access to ec2-user
    systemctl enable --now docker
    usermod -aG docker ec2-user

    # Prepare application directory and PostgreSQL EBS mount point (without formatting/mounting)
    mkdir -p /opt/aiu-findit /mnt/pgdata
    chmod 0755 /opt/aiu-findit /mnt/pgdata

    # Clone the public AIU FindIt repository if not already present
    if [ ! -d /opt/aiu-findit/.git ]; then
      git clone https://github.com/yousef00khaled/Aiu-findit.git /opt/aiu-findit
    fi
    chown -R ec2-user:ec2-user /opt/aiu-findit
  EOF

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 20
    encrypted             = true
    delete_on_termination = true
  }

  tags = {
    Name = "${var.project_name}-ec2"
  }
}

resource "aws_volume_attachment" "pgdata" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.pgdata.id
  instance_id = aws_instance.app.id
}
