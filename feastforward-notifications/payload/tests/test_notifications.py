import os
import unittest
from datetime import datetime,timedelta,timezone
from unittest.mock import Mock,patch
from uuid import uuid4
from fastapi import FastAPI
from fastapi.testclient import TestClient
from models.donation import Donation,DonationStatus
from models.organisation import Organisation,OrganisationRole
from services.notification_store import save_notice,mark_read,list_notices
from notification_worker import stream_record,reminders
from routes import notifications

class Conditional(Exception):
    response={"Error":{"Code":"ConditionalCheckFailedException"}}
class Memory:
    def __init__(self):self.rows={}
    def put_item(self,Item,**kw):
        key=(Item["organisation_id"],Item["notification_id"])
        if key in self.rows:raise Conditional()
        self.rows[key]=dict(Item)
    def update_item(self,Key,**kw):
        k=(Key["organisation_id"],Key["notification_id"])
        if k not in self.rows:raise Conditional()
        self.rows[k]["read"]=True
    def query(self,ExpressionAttributeValues,Limit,**kw):
        return {"Items":[row for (oid,_),row in self.rows.items() if oid==ExpressionAttributeValues[":oid"]][:Limit]}

class Tests(unittest.TestCase):
    def setUp(self):
        self.now=datetime.now(timezone.utc)
        self.donor=uuid4();self.ngo=Organisation(name="NGO One",role=OrganisationRole.NGO,city="Coimbatore",latitude=11,longitude=77,capacity=100,collection_radius=10,accepted_food_types=["VEGETARIAN"],user_id="test")
        self.d=Donation(donor_id=self.donor,food_name="Idli",food_type="VEGETARIAN",servings=50,city="Coimbatore",latitude=11,longitude=77,prepared_at=self.now-timedelta(minutes=20),pickup_deadline=self.now+timedelta(minutes=15),storage_details="Demo only")
        self.t=Memory()
    def rec(self,d,old=None):
        r={"eventName":"MODIFY" if old else "INSERT","dynamodb":{"ApproximateCreationDateTime":self.now.timestamp(),"NewImage":{"document":{"S":d.model_dump_json()}}}}
        if old:r["dynamodb"]["OldImage"]={"document":{"S":old.model_dump_json()}}
        return r
    def test_matching_and_dedup(self):
        other=self.ngo.model_copy(update={"organisation_id":uuid4(),"capacity":1})
        orgs=Mock();orgs.scan.return_value={"Items":[{"document":x.model_dump_json()} for x in [self.ngo,other]]}
        donations=Mock();donations.get_item.return_value={"Item":{"document":self.d.model_dump_json()}}
        r=self.rec(self.d)
        self.assertTrue(stream_record(r,self.t,orgs,donations))
        self.assertFalse(stream_record(r,self.t,orgs,donations))
        self.assertEqual(len(self.t.rows),2)
        self.assertEqual(list_notices(self.t,self.ngo.organisation_id)["items"][0]["kind"],"match")
        self.assertEqual(list_notices(self.t,other.organisation_id)["unread"],0)
    def test_claim_and_private_read(self):
        claimed=self.d.model_copy(update={"status":DonationStatus.CLAIMED,"claimed_by":self.ngo.organisation_id})
        stream_record(self.rec(claimed,self.d),self.t,Mock(),Mock())
        self.assertEqual(len(self.t.rows),2)
        item=list_notices(self.t,self.donor)["items"][0]
        self.assertFalse(mark_read(self.t,self.ngo.organisation_id,"other-id"))
        self.assertTrue(mark_read(self.t,self.donor,item["notification_id"]))
        self.assertEqual(list_notices(self.t,self.donor)["unread"],0)
        self.assertEqual(list_notices(self.t,self.ngo.organisation_id)["unread"],1)
    def test_reminder_once(self):
        claimed=self.d.model_copy(update={"status":DonationStatus.CLAIMED,"claimed_by":self.ngo.organisation_id})
        donations=Mock();donations.scan.return_value={"Items":[{"document":claimed.model_dump_json()}]}
        self.assertEqual(reminders(self.t,donations,self.now),2)
        self.assertEqual(reminders(self.t,donations,self.now+timedelta(minutes=5)),0)
        self.assertEqual(reminders(self.t,donations,self.now+timedelta(minutes=16)),0)
    def test_no_stale_match(self):
        donations=Mock();donations.get_item.return_value={"Item":{"document":self.d.model_copy(update={"status":DonationStatus.CLAIMED}).model_dump_json()}}
        stream_record(self.rec(self.d),self.t,Mock(),donations)
        self.assertEqual(len(self.t.rows),1)
    def test_api_ignores_forged_header(self):
        app=FastAPI();app.include_router(notifications.router)
        unauth=TestClient(app)
        self.assertEqual(unauth.get("/notifications",headers={"X-Organisation-ID":str(self.donor)}).status_code,401)
        app=FastAPI();app.include_router(notifications.router)
        @app.middleware("http")
        async def identity(req,call_next):
            req.state.organisation_id=str(self.ngo.organisation_id);req.state.cognito_sub="verified"
            return await call_next(req)
        save_notice(self.t,self.donor,self.d.donation_id,"published","private","private",self.now,"mine")
        with patch.dict(os.environ,{"NOTIFICATIONS_TABLE":"test"}),patch.object(notifications,"table",return_value=self.t):
            client=TestClient(app)
            r=client.get("/notifications",headers={"X-Organisation-ID":str(self.donor)})
            self.assertEqual(r.json()["items"],[])
            id_=next(iter(self.t.rows))[1]
            from urllib.parse import quote
            self.assertEqual(client.post("/notifications/"+quote(id_,safe="")+"/read").status_code,404)
if __name__=="__main__":unittest.main()
