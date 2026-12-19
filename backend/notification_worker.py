"""DynamoDB Streams and EventBridge reminder worker. No public HTTP entry point."""
import os
import json
import logging
from datetime import datetime, timedelta, timezone
from models.donation import Donation, DonationStatus
from models.organisation import Organisation
from services.matching import matching_service
from services.notification_store import save_notice

log=logging.getLogger(__name__)
log.setLevel(logging.INFO)
MAX_SCAN_PAGES=20
MAX_MATCHES=20

def scan_documents(table, filter_expression, values):
    kwargs={"FilterExpression":filter_expression,"ExpressionAttributeValues":values,
            "ProjectionExpression":"#doc","ExpressionAttributeNames":{"#doc":"document"},"Limit":100}
    for _ in range(MAX_SCAN_PAGES):
        page=table.scan(**kwargs)
        for item in page.get("Items",[]):
            if "document" in item:
                yield item["document"]
        key=page.get("LastEvaluatedKey")
        if not key:return
        kwargs["ExclusiveStartKey"]=key
    log.warning("Demo scan limit reached; some items may be omitted")

def notice(t,d,recipient,kind,title,message,stamp,action):
    return save_notice(t, recipient, d.donation_id,kind,title,message,stamp,action)

def stream_record(record,notices,orgs,donations):
    event=record.get("eventName")
    if event not in ("INSERT","MODIFY"):return False
    stream=record.get("dynamodb",{})
    new=stream.get("NewImage",{}).get("document",{}).get("S")
    old=stream.get("OldImage",{}).get("document",{}).get("S")
    if not new:return False
    d=Donation.model_validate_json(new)
    if old and json.loads(old).get("status")==d.status.value:return False
    stamp=datetime.fromtimestamp(float(stream["ApproximateCreationDateTime"]),timezone.utc)
    label=f"{d.food_name} · {d.servings} servings"
    created=False
    if event=="INSERT" and d.status==DonationStatus.AVAILABLE:
        created=notice(notices,d,d.donor_id,"published","Donation published",label+" is listed.",stamp,"mine")
        # Do not advertise a listing that has already been claimed or expired.
        row=donations.get_item(Key={"donation_id":str(d.donation_id)},ConsistentRead=True).get("Item")
        if not row:return created
        current=Donation.model_validate_json(row["document"])
        if current.status!=DonationStatus.AVAILABLE:return created
        # Reuse the authoritative matching algorithm for eligible NGO recipients.
        ngos=[Organisation.model_validate_json(doc) for doc in scan_organisations(orgs)]
        matches=matching_service.find_eligible_ngos(current,ngos,datetime.now(timezone.utc))
        for m in matches[:MAX_MATCHES]:
            notice(notices,d,m.organisation_id,"match","Compatible donation available",label+" in "+d.city+". Open listings to check availability.",stamp,"available")
    elif d.status in (DonationStatus.CLAIMED,DonationStatus.COLLECTED,DonationStatus.DISTRIBUTED):
        kind=d.status.value.lower()
        title={"claimed":"Donation claimed","collected":"Donation collected","distributed":"Distribution recorded"}[kind]
        msg=label+(" · "+str(d.distributed_servings)+" servings reported distributed." if kind=="distributed" else ".")
        created=notice(notices,d,d.donor_id,kind,title,msg,stamp,"mine")
        if d.claimed_by:
            notice(notices,d,d.claimed_by,kind,title,msg,stamp,"pickups")
    return created

def scan_organisations(orgs):
    # Use an expression alias for the role field.
    kwargs={"FilterExpression":"#r = :ngo","ExpressionAttributeNames":{"#r":"role","#doc":"document"},
            "ExpressionAttributeValues":{":ngo":"NGO"},"ProjectionExpression":"#doc","Limit":100}
    for _ in range(MAX_SCAN_PAGES):
        page=orgs.scan(**kwargs)
        for item in page.get("Items",[]):
            if "document" in item:yield item["document"]
        if not page.get("LastEvaluatedKey"):return
        kwargs["ExclusiveStartKey"]=page["LastEvaluatedKey"]
    log.warning("Demo organisation scan limit reached")

def reminders(notices,donations,now):
    written=0
    for doc in scan_documents(donations,"attribute_exists(claimed_by) AND claimed_by <> :empty",{":empty":""}):
        d=Donation.model_validate_json(doc)
        if d.status!=DonationStatus.CLAIMED or not d.claimed_by:continue
        remaining=d.pickup_deadline-now
        if not timedelta(0)<remaining<=timedelta(minutes=30):continue
        # Fixed key timestamp ensures repeated scheduled checks cannot duplicate the reminder.
        stamp=d.pickup_deadline-timedelta(minutes=30)
        for recipient,action in [(d.donor_id,"mine"),(d.claimed_by,"pickups")]:
            written+=notice(notices,d,recipient,"deadline","Pickup deadline approaching",
                f"{d.food_name} has a pickup deadline within 30 minutes. Check current status before dispatch.",stamp,action)
    return written

def handler(event,context):
    import boto3
    db=boto3.resource("dynamodb")
    notices=db.Table(os.environ["NOTIFICATIONS_TABLE"])
    donations=db.Table(os.environ["DONATIONS_TABLE"])
    orgs=db.Table(os.environ["ORGANISATIONS_TABLE"])
    if event.get("source")=="aws.events" or event.get("task")=="reminders":
        return {"reminders_created":reminders(notices,donations,datetime.now(timezone.utc))}
    failures=[]
    for record in event.get("Records",[]):
        try:
            created=stream_record(record,notices,orgs,donations)
            if created and os.getenv("OPERATOR_EMAIL_ENABLED")=="true":
                try:
                    boto3.client("sns").publish(TopicArn=os.environ["OPERATOR_TOPIC"],
                        Subject="FeastForward activity",Message="A donation event was recorded. Sign in to FeastForward to view alerts for your own organisation.")
                except Exception:
                    log.warning("Optional operator email notification failed")
        except Exception as exc:
            # No donor details or document contents in logs.
            log.error("Notification processing failed: %s", type(exc).__name__)
            failures.append({"itemIdentifier":record["dynamodb"]["SequenceNumber"]})
    return {"batchItemFailures":failures}
