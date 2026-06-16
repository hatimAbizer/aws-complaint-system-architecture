# ─────────────────────────────────────────────
# API Gateway REST API
# ─────────────────────────────────────────────
resource "aws_api_gateway_rest_api" "complaint_api" {
  name        = "ComplaintAPI"
  description = "Multilingual Smart Complaint Management System API"

  endpoint_configuration {
    types = ["REGIONAL"]
  }

  tags = {
    Name    = "ComplaintAPI"
    Project = var.project_name
  }
}

# ─────────────────────────────────────────────
# /complaint resource
# ─────────────────────────────────────────────
resource "aws_api_gateway_resource" "complaint" {
  rest_api_id = aws_api_gateway_rest_api.complaint_api.id
  parent_id   = aws_api_gateway_rest_api.complaint_api.root_resource_id
  path_part   = "complaint"
}

# ─────────────────────────────────────────────
# POST method
# ─────────────────────────────────────────────
resource "aws_api_gateway_method" "post" {
  rest_api_id   = aws_api_gateway_rest_api.complaint_api.id
  resource_id   = aws_api_gateway_resource.complaint.id
  http_method   = "POST"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "post" {
  rest_api_id             = aws_api_gateway_rest_api.complaint_api.id
  resource_id             = aws_api_gateway_resource.complaint.id
  http_method             = aws_api_gateway_method.post.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.complaint_processor.invoke_arn
}

# ─────────────────────────────────────────────
# GET method
# ─────────────────────────────────────────────
resource "aws_api_gateway_method" "get" {
  rest_api_id   = aws_api_gateway_rest_api.complaint_api.id
  resource_id   = aws_api_gateway_resource.complaint.id
  http_method   = "GET"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "get" {
  rest_api_id             = aws_api_gateway_rest_api.complaint_api.id
  resource_id             = aws_api_gateway_resource.complaint.id
  http_method             = aws_api_gateway_method.get.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.complaint_processor.invoke_arn
}

# ─────────────────────────────────────────────
# OPTIONS method (CORS preflight)
# ─────────────────────────────────────────────
resource "aws_api_gateway_method" "options" {
  rest_api_id   = aws_api_gateway_rest_api.complaint_api.id
  resource_id   = aws_api_gateway_resource.complaint.id
  http_method   = "OPTIONS"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "options" {
  rest_api_id = aws_api_gateway_rest_api.complaint_api.id
  resource_id = aws_api_gateway_resource.complaint.id
  http_method = aws_api_gateway_method.options.http_method
  type        = "MOCK"

  request_templates = {
    "application/json" = "{\"statusCode\": 200}"
  }
}

resource "aws_api_gateway_method_response" "options_200" {
  rest_api_id = aws_api_gateway_rest_api.complaint_api.id
  resource_id = aws_api_gateway_resource.complaint.id
  http_method = aws_api_gateway_method.options.http_method
  status_code = "200"

  response_parameters = {
    "method.response.header.Access-Control-Allow-Headers" = true
    "method.response.header.Access-Control-Allow-Methods" = true
    "method.response.header.Access-Control-Allow-Origin"  = true
  }

  response_models = {
    "application/json" = "Empty"
  }
}

resource "aws_api_gateway_integration_response" "options" {
  rest_api_id = aws_api_gateway_rest_api.complaint_api.id
  resource_id = aws_api_gateway_resource.complaint.id
  http_method = aws_api_gateway_method.options.http_method
  status_code = aws_api_gateway_method_response.options_200.status_code

  response_parameters = {
    "method.response.header.Access-Control-Allow-Headers" = "'Content-Type,X-Amz-Date,Authorization,X-Api-Key'"
    "method.response.header.Access-Control-Allow-Methods" = "'GET,POST,OPTIONS'"
    "method.response.header.Access-Control-Allow-Origin"  = "'*'" //Add cloudfront URL, better practise.
  }
}

# ─────────────────────────────────────────────
# Deployment and Stage
# ─────────────────────────────────────────────
resource "aws_api_gateway_deployment" "prod" {
  rest_api_id = aws_api_gateway_rest_api.complaint_api.id

  triggers = {
    redeployment = sha1(jsonencode([
      aws_api_gateway_resource.complaint.id,
      aws_api_gateway_method.post.id,
      aws_api_gateway_method.get.id,
      aws_api_gateway_method.options.id,
      aws_api_gateway_integration.post.id,
      aws_api_gateway_integration.get.id,
      aws_api_gateway_integration.options.id,
    ]))
  }

  lifecycle {
    create_before_destroy = true
  }

  depends_on = [
    aws_api_gateway_integration.post,
    aws_api_gateway_integration.get,
    aws_api_gateway_integration.options,
    aws_api_gateway_integration_response.options
  ]
}

resource "aws_api_gateway_stage" "prod" {
  deployment_id = aws_api_gateway_deployment.prod.id
  rest_api_id   = aws_api_gateway_rest_api.complaint_api.id
  stage_name    = "prod"

  tags = {
    Name    = "prod"
    Project = var.project_name
  }
}
