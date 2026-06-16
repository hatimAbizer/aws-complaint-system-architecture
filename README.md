# Complaint System — Terraform

Provisions the full AWS infrastructure for the Multilingual Smart Complaint Management System.

## What this creates

| Resource | Details |
|---|---|
| S3 (uploads) | Private bucket for audio and image files |
| S3 (frontend) | Private bucket served via CloudFront |
| DynamoDB | `Complaints` table, on-demand billing |
| SNS | `HighSeverityComplaints` topic with email subscription |
| Lambda | `ComplaintProcessor` function, Python 3.12, 512MB, 5min timeout |
| API Gateway | REST API with GET, POST, OPTIONS at `/complaint` |
| CloudFront | HTTPS distribution in front of frontend S3 bucket |
| IAM | Least-privilege role for Lambda |
| CloudWatch | Log group with 14-day retention |

## Prerequisites

- Terraform >= 1.3.0
- AWS CLI configured (`aws configure`)
- `lambda_function.py` in the same directory as these `.tf` files

## Usage

### 1. Copy your Lambda code

```bash
cp /path/to/your/lambda_function.py .
```

### 2. Initialise Terraform

```bash
terraform init
```

### 3. Preview what will be created

```bash
terraform plan -var="your_name=hatim" -var="alert_email=you@example.com"
```

### 4. Deploy everything

```bash
terraform apply -var="your_name=hatim" -var="alert_email=you@example.com"
```

Type `yes` when prompted. Takes about 3-5 minutes (CloudFront is the slow part).

### 5. After apply — follow the `next_steps` output

```bash
terraform output next_steps
```

This tells you:
- The API Gateway URL to put in `index.html`
- The S3 bucket to upload `index.html` to
- Your CloudFront URL

### 6. Upload frontend

```bash
# Update API_URL in index.html first, then:
aws s3 cp index.html s3://complaint-system-frontend-hatim/
```

## Tear down

```bash
terraform destroy -var="your_name=hatim" -var="alert_email=you@example.com"
```

This deletes everything including S3 buckets and DynamoDB data.

## Customise

Edit `variables.tf` to change defaults, or pass `-var` flags at apply time:

```bash
terraform apply \
  -var="aws_region=us-east-1" \
  -var="your_name=yourname" \
  -var="alert_email=you@example.com"
```
