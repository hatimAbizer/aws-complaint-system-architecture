# ─────────────────────────────────────────────
# DynamoDB Table — Complaints
# ─────────────────────────────────────────────
resource "aws_dynamodb_table" "complaints" {
  name         = "Complaints"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "ComplaintID"

  attribute {
    name = "ComplaintID"
    type = "S"
  }

  point_in_time_recovery {
    enabled = true
  }

  tags = {
    Name    = "Complaints"
    Project = var.project_name
  }
}
