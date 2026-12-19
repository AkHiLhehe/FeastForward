"""DynamoDB table/client initialisation."""
import os
import boto3


def get_tables():
    dynamodb = boto3.resource(
        "dynamodb",
        region_name=os.getenv("AWS_REGION", "ap-south-1")
    )

    organisations_table = dynamodb.Table(
        os.getenv(
            "ORGANISATIONS_TABLE",
            "FeastForward-Organisations"
        )
    )

    donations_table = dynamodb.Table(
        os.getenv(
            "DONATIONS_TABLE",
            "FeastForward-Donations"
        )
    )

    return organisations_table, donations_table