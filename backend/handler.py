"""AWS Lambda entry point for FeastForward API routes."""


def lambda_handler(event, context):
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": '{"message": "FeastForward API is running"}',
    }
