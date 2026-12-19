"""Private notification persistence, with idempotent writes and 30-day retention."""
import os
from datetime import datetime, timedelta, timezone

def now_utc():
    return datetime.now(timezone.utc)

def table():
    import boto3
    return boto3.resource("dynamodb").Table(os.environ["NOTIFICATIONS_TABLE"])

def error_code(exc):
    return getattr(exc, "response", {}).get("Error", {}).get("Code")

def save_notice(t, organisation_id, donation_id, kind, title, message, occurred_at, action):
    stamp = occurred_at.astimezone(timezone.utc).isoformat(timespec="microseconds")
    key = f"{occurred_at.astimezone(timezone.utc):%Y%m%dT%H%M%S%fZ}-{kind}-{donation_id}"
    item = dict(organisation_id=str(organisation_id), notification_id=key,
                donation_id=str(donation_id), kind=kind, title=title, message=message,
                created_at=stamp, action=action, read=False,
                expires_at=int((occurred_at+timedelta(days=30)).timestamp()))
    try:
        t.put_item(Item=item, ConditionExpression="attribute_not_exists(notification_id)")
        return True
    except Exception as exc:
        if error_code(exc) == "ConditionalCheckFailedException":
            return False
        raise

def list_notices(t, oid, limit=50):
    response=t.query(KeyConditionExpression="organisation_id = :oid",
        ExpressionAttributeValues={":oid":str(oid)},ScanIndexForward=False,
        Limit=limit,ConsistentRead=True)
    now=int(now_utc().timestamp())
    items=[{k:v for k,v in row.items() if k not in ("organisation_id","expires_at")}
           for row in response.get("Items",[]) if int(row.get("expires_at",0))>now]
    return {"items":items,"unread":sum(not item["read"] for item in items),
            "has_more":bool(response.get("LastEvaluatedKey"))}

def mark_read(t, oid, notification_id):
    try:
        t.update_item(Key={"organisation_id":str(oid),"notification_id":notification_id},
            UpdateExpression="SET #read = :yes",
            ConditionExpression="attribute_exists(notification_id) AND expires_at > :now",
            ExpressionAttributeNames={"#read":"read"},
            ExpressionAttributeValues={":yes":True,":now":int(now_utc().timestamp())})
        return True
    except Exception as exc:
        if error_code(exc)=="ConditionalCheckFailedException":
            return False
        raise
