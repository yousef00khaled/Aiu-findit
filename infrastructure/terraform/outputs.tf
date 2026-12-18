output "ec2_instance_id" {
  description = "ID of the AIU FindIt EC2 application instance."
  value       = aws_instance.app.id
}

output "ec2_public_ip" {
  description = "Public IPv4 address of the AIU FindIt EC2 instance."
  value       = aws_instance.app.public_ip
}

output "ec2_public_dns" {
  description = "Public DNS hostname of the AIU FindIt EC2 instance."
  value       = aws_instance.app.public_dns
}

output "ec2_availability_zone" {
  description = "Availability Zone where the EC2 instance and PostgreSQL EBS volume reside."
  value       = aws_instance.app.availability_zone
}
