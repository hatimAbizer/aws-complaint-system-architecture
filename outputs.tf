output "api_gateway_url" {
  description = "API Gateway invoke URL — use this in your frontend"
  value       = "${aws_api_gateway_stage.prod.invoke_url}/complaint"
}

output "cloudfront_url" {
  description = "CloudFront URL for the frontend"
  value       = "https://${aws_cloudfront_distribution.frontend.domain_name}"
}

output "next_steps" {
  description = "What to do after terraform apply"
  value       = <<-EOT
      Infrastructure deployed. Next steps:

    1. Confirm your SNS email subscription (check your inbox)
    2. Update API_URL in index.html to: ${aws_api_gateway_stage.prod.invoke_url}/complaint
    3. Upload index.html to S3: aws s3 cp index.html s3://${aws_s3_bucket.frontend.bucket}/
    4. Visit your site at: https://${aws_cloudfront_distribution.frontend.domain_name}
  EOT
}
