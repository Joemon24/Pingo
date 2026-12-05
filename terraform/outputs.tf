output "region" {
  description = "All regional resources are restricted to Mumbai."
  value       = "ap-south-1"
}

output "instance_id" {
  description = "Target for Session Manager; not a public application URL."
  value       = aws_instance.pingo.id
}

output "security_group_id" {
  description = "Only this group is used for the documented outbound-443 drill."
  value       = aws_security_group.ec2.id
}

output "ami_id" {
  description = "Latest AL2023 x86-64 AMI resolved when the operator runs plan."
  value       = nonsensitive(data.aws_ssm_parameter.al2023.value)
}

output "availability_zone" {
  value = local.availability_zone
}

output "vpc_id" {
  value = aws_vpc.pingo.id
}

output "public_subnet_id" {
  value = aws_subnet.public.id
}

output "private_subnet_id" {
  description = "Reserved and unused; no NAT or internet default route."
  value       = aws_subnet.private.id
}
