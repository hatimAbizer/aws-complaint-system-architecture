variable "aws_region" {
  description = "AWS region to deploy resources"
  type        = string
  default     = "ap-south-1"
}

variable "project_name" {
  description = "Project name used as prefix for all resources"
  type        = string
  default     = "complaint-system"
}

variable "your_name" {
  description = "Your name suffix for unique bucket names"
  type        = string
  default     = "yourname"
}

variable "alert_email" {
  description = "Email address to receive high-severity complaint alerts"
  type        = string
  default     = "your-email@example.com"
}

variable "bedrock_region" {
  description = "AWS region for Bedrock (us-east-1 has best model availability)"
  type        = string
  default     = "us-east-1"
}
