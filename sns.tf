# ─────────────────────────────────────────────
# SNS Topic — High severity alerts
# ─────────────────────────────────────────────
resource "aws_sns_topic" "high_severity" {
  name = "HighSeverityComplaints"

  tags = {
    Name    = "HighSeverityComplaints"
    Project = var.project_name
  }
}

resource "aws_sns_topic_subscription" "email_alert" {
  topic_arn = aws_sns_topic.high_severity.arn
  protocol  = "email"
  endpoint  = var.alert_email
}
