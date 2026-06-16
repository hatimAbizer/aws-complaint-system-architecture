import json
import boto3
import uuid
import time
from datetime import datetime

s3 = boto3.client('s3')
transcribe = boto3.client('transcribe')
translate = boto3.client('translate')
rekognition = boto3.client('rekognition')
comprehend = boto3.client('comprehend')
bedrock = boto3.client('bedrock-runtime', region_name='us-east-1')
dynamodb = boto3.resource('dynamodb')
sns = boto3.client('sns')

TABLE_NAME = 'Complaints'
BUCKET_NAME = 'complaint-system-uploads-hatim'
SNS_TOPIC_ARN = 'arn:aws:sns:ap-south-1:434636825850:HighSeverityComplaints'


def lambda_handler(event, context):
    print(json.dumps(event))
    http_method = event.get('httpMethod', 'POST')

    if http_method == 'GET':
        table = dynamodb.Table(TABLE_NAME)
        response = table.scan()
        items = response.get('Items', [])
        return {
            'statusCode': 200,
            'headers': {
                'Access-Control-Allow-Origin': '*',
                'Content-Type': 'application/json'
            },
            'body': json.dumps({'items': items})
        }

    body = json.loads(event.get('body', '{}'))
    complaint_text = body.get('complaint_text', '').strip()
    language_code = body.get('language', 'en')
    audio_key = body.get('audio_key', '')
    image_key = body.get('image_key', '')

    if not complaint_text:
        return {
            'statusCode': 400,
            'headers': {'Access-Control-Allow-Origin': '*'},
            'body': json.dumps({'error': 'complaint_text is required'})
        }

    complaint_id = str(uuid.uuid4())
    transcript = ''
    translated_text = ''
    image_labels = []

    if audio_key:
        transcript = transcribe_audio(audio_key, complaint_id)

    full_text = complaint_text
    if transcript:
        full_text = full_text + ' ' + transcript if full_text else transcript

    if language_code != 'en' and full_text:
        response = translate.translate_text(
            Text=full_text,
            SourceLanguageCode=language_code,
            TargetLanguageCode='en'
        )
        translated_text = response['TranslatedText']
        analysis_text = translated_text
    else:
        analysis_text = full_text

    if image_key:
        reko_response = rekognition.detect_labels(
            Image={'S3Object': {'Bucket': BUCKET_NAME, 'Name': image_key}},
            MaxLabels=10,
            MinConfidence=70
        )
        image_labels = [label['Name'] for label in reko_response['Labels']]

    # Step 5: Comprehend sentiment + entities
    sentiment = 'NEUTRAL'
    entities = []
    if analysis_text:
        try:
            sentiment_response = comprehend.detect_sentiment(
                Text=analysis_text[:5000],
                LanguageCode='en'
            )
            sentiment = sentiment_response['Sentiment']

            entity_response = comprehend.detect_entities(
                Text=analysis_text[:5000],
                LanguageCode='en'
            )
            entities = [
                {'text': e['Text'], 'type': e['Type']}
                for e in entity_response['Entities']
            ]
        except Exception as e:
            print(f"Comprehend unavailable, using keyword fallback. Reason: {str(e)}")
            sentiment, entities = keyword_sentiment_fallback(analysis_text)

    summary, severity, resolution, engine = generate_ai_report(
    analysis_text,
    image_labels,
    sentiment,
    entities
    )
    table = dynamodb.Table(TABLE_NAME)
    table.put_item(Item={
        'ComplaintID': complaint_id,
        'Timestamp': datetime.utcnow().isoformat(),
        'OriginalComplaint': complaint_text,
        'Transcript': transcript,
        'TranslatedComplaint': translated_text,
        'Sentiment': sentiment,
        'ImageLabels': image_labels,
        'Summary': summary,
        'Severity': severity,
        'Resolution': resolution,
        'Engine': engine
    })

    if severity == 'High':
        sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=f'High Severity Complaint: {complaint_id}',
            Message=f'Complaint ID: {complaint_id}\n\nSummary: {summary}\n\nResolution: {resolution}'
        )

    return {
        'statusCode': 200,
        'headers': {'Access-Control-Allow-Origin': '*'},
        'body': json.dumps({
            'complaint_id': complaint_id,
            'sentiment': sentiment,
            'image_labels': image_labels,
            'summary': summary,
            'severity': severity,
            'resolution': resolution,
            'engine': engine
        })
    }


def transcribe_audio(audio_key, complaint_id):
    job_name = f'complaint-{complaint_id}'
    audio_uri = f's3://{BUCKET_NAME}/{audio_key}'

    transcribe.start_transcription_job(
        TranscriptionJobName=job_name,
        Media={'MediaFileUri': audio_uri},
        MediaFormat=audio_key.split('.')[-1].lower(),
        LanguageCode='en-US'
    )

    for _ in range(30):
        time.sleep(3)
        status = transcribe.get_transcription_job(TranscriptionJobName=job_name)
        job_status = status['TranscriptionJob']['TranscriptionJobStatus']
        if job_status == 'COMPLETED':
            transcript_uri = status['TranscriptionJob']['Transcript']['TranscriptFileUri']
            import urllib.request
            with urllib.request.urlopen(transcript_uri) as f:
                result = json.loads(f.read())
            return result['results']['transcripts'][0]['transcript']
        elif job_status == 'FAILED':
            return ''
    return ''


def generate_ai_report(complaint_text, image_labels, sentiment, entities):
    try:
        image_info = ', '.join(image_labels) if image_labels else 'No image provided'
        entity_info = ', '.join([f"{e['text']} ({e['type']})" for e in entities[:5]]) if entities else 'None'

        prompt = f"""You are a customer support AI. Analyze this complaint and respond ONLY with a JSON object.

Complaint: {complaint_text}
Image labels: {image_info}
Detected sentiment: {sentiment}
Entities: {entity_info}

Respond with exactly this JSON structure:
{{
  "summary": "2-3 sentence overview of the complaint",
  "severity": "Low or Medium or High",
  "resolution": "Specific recommended action for support team"
}}

Severity guide:
- High: safety issue, damaged product, service outage, very negative sentiment
- Medium: product defect, billing issue, delayed service
- Low: general feedback, minor inconvenience"""

        response = bedrock.invoke_model(
            modelId='anthropic.claude-3-haiku-20240307-v1:0',
            body=json.dumps({
                'anthropic_version': 'bedrock-2023-05-31',
                'max_tokens': 500,
                'messages': [{'role': 'user', 'content': prompt}]
            })
        )

        result = json.loads(response['body'].read())
        text = result['content'][0]['text'].strip()

        if '```json' in text:
            text = text.split('```json')[1].split('```')[0].strip()
        elif '```' in text:
            text = text.split('```')[1].split('```')[0].strip()

        parsed = json.loads(text)
        return parsed.get('summary', ''), parsed.get('severity', 'Low'), parsed.get('resolution', ''), 'bedrock'

    except Exception as e:
        print(f"Bedrock unavailable, using rule-based fallback. Reason: {str(e)}")
        return rule_based_fallback(complaint_text, image_labels, sentiment)
    
def keyword_sentiment_fallback(text):
    text_lower = text.lower()

    negative_words = [
        'angry', 'furious', 'terrible', 'horrible', 'awful', 'disgusting',
        'unacceptable', 'worst', 'pathetic', 'useless', 'broken', 'cracked',
        'damaged', 'fraud', 'scam', 'disappointed', 'frustrated', 'unhappy',
        'refund', 'never again', 'waste', 'defective', 'not working', 'failed'
    ]
    positive_words = [
        'good', 'great', 'excellent', 'amazing', 'happy', 'satisfied',
        'thank', 'appreciate', 'wonderful', 'fantastic', 'love', 'perfect'
    ]

    neg_count = sum(1 for word in negative_words if word in text_lower)
    pos_count = sum(1 for word in positive_words if word in text_lower)

    if neg_count >= 2:
        sentiment = 'NEGATIVE'
    elif neg_count == 1 and pos_count == 0:
        sentiment = 'NEGATIVE'
    elif pos_count >= 1 and neg_count == 0:
        sentiment = 'POSITIVE'
    elif pos_count >= 1 and neg_count >= 1:
        sentiment = 'MIXED'
    else:
        sentiment = 'NEUTRAL'

    # Simple entity extraction — pull capitalised words as potential product/org names
    import re
    words = re.findall(r'\b[A-Z][a-z]{2,}\b', text)
    skip = {'I', 'My', 'The', 'This', 'They', 'We', 'Our', 'Your', 'Please', 'Thank'}
    entities = [
        {'text': w, 'type': 'OTHER'}
        for w in dict.fromkeys(words)  # deduplicate while preserving order
        if w not in skip
    ][:5]

    return sentiment, entities


def rule_based_fallback(complaint_text, image_labels, sentiment):
    text_lower = complaint_text.lower() if complaint_text else ''

    high_keywords = [
        'cracked', 'broken', 'damaged', 'not working', 'stopped working',
        'dangerous', 'injury', 'fire', 'smoke', 'explode', 'fraud',
        'stolen', 'refund', 'urgent', 'immediately', 'lawsuit', 'outage'
    ]
    medium_keywords = [
        'defective', 'malfunction', 'slow', 'delay', 'delayed', 'missing',
        'wrong', 'incorrect', 'billing', 'charge', 'overcharged', 'late',
        'poor quality', 'not received', 'damaged packaging'
    ]
    high_image_labels = ['Broken', 'Damaged', 'Crack', 'Fire', 'Smoke', 'Weapon']
    medium_image_labels = ['Package', 'Box', 'Stain', 'Scratch']

    severity = 'Low'

    if sentiment == 'NEGATIVE':
        severity = 'Medium'
    if any(kw in text_lower for kw in medium_keywords):
        severity = 'Medium'
    if any(kw in text_lower for kw in high_keywords):
        severity = 'High'
    if any(label in high_image_labels for label in image_labels):
        severity = 'High'
    elif any(label in medium_image_labels for label in image_labels):
        if severity == 'Low':
            severity = 'Medium'
    if sentiment in ('NEGATIVE', 'MIXED') and severity == 'Low':
        severity = 'Medium'

    image_note = ''
    if image_labels:
        image_note = f" Uploaded image shows: {', '.join(image_labels[:3])}."

    summary = (
        f"Customer submitted a {sentiment.lower()} complaint regarding: "
        f"\"{complaint_text[:120]}{'...' if len(complaint_text) > 120 else ''}\".{image_note} "
        f"Sentiment analysis indicates {sentiment.lower()} customer experience. "
        f"Classified as {severity} severity based on complaint content."
    )

    resolution_map = {
        'High': (
            "Escalate immediately to senior support team. "
            "Contact customer within 2 hours. "
            "Initiate replacement or refund process if product-related. "
            "Log incident for quality review."
        ),
        'Medium': (
            "Assign to support agent within 24 hours. "
            "Investigate product or service issue. "
            "Offer replacement, repair, or partial refund as appropriate. "
            "Follow up with customer after resolution."
        ),
        'Low': (
            "Add to support queue for standard response within 48 hours. "
            "Acknowledge complaint and provide relevant FAQ or documentation. "
            "Escalate if customer responds with further dissatisfaction."
        )
    }

    return summary, severity, resolution_map[severity], 'rule-based'