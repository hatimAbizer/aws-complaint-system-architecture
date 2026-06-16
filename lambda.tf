# ─────────────────────────────────────────────
# Package Lambda code into a zip
# ─────────────────────────────────────────────
data "archive_file" "lambda_zip" {
  type        = "zip"
  source_file = "${path.module}/lambda_function.py"
  output_path = "${path.module}/.build/lambda_function.zip"
}

# ─────────────────────────────────────────────
# Lambda Function
# ─────────────────────────────────────────────
resource "aws_lambda_function" "complaint_processor" {
  function_name    = "ComplaintProcessor"
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  handler          = "lambda_function.lambda_handler"
  runtime          = "python3.12"
  role             = aws_iam_role.lambda.arn
  timeout          = 300
  memory_size      = 512

  environment {
    variables = {
      TABLE_NAME    = aws_dynamodb_table.complaints.name
      BUCKET_NAME   = aws_s3_bucket.uploads.bucket
      SNS_TOPIC_ARN = aws_sns_topic.high_severity.arn
      BEDROCK_REGION = var.bedrock_region
    }
  }

  depends_on = [
    aws_iam_role_policy.lambda_custom,
    data.archive_file.lambda_zip
  ]

  tags = {
    Name    = "ComplaintProcessor"
    Project = var.project_name
  }
}

# ─────────────────────────────────────────────
# CloudWatch Log Group for Lambda
# ─────────────────────────────────────────────
resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${aws_lambda_function.complaint_processor.function_name}"
  retention_in_days = 14

  tags = {
    Project = var.project_name
  }
}

# ─────────────────────────────────────────────
# Allow API Gateway to invoke Lambda
# ─────────────────────────────────────────────
resource "aws_lambda_permission" "api_gateway" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.complaint_processor.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.complaint_api.execution_arn}/*/*"
}
