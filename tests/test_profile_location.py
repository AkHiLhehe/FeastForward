"""No AWS requests: exercise the actual route behind trusted Cognito claims."""
import os
import unittest
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5, uuid4
from datetime import datetime, timezone, timedelta

from fastapi import FastAPI
from fastapi.testclient import TestClient
from auth import CognitoIdentityMiddleware
from routes import users
from models.organisation import Organisation
from models.donation import DonationCreate
from services.matching import matching_service

ISSUER="https://example.invalid/pool"
SUB="test-owner"
OWNER=uuid5(NAMESPACE_URL,f"{ISSUER}#{SUB}")
BASIC=dict(name="Demo NGO",role="NGO",city="Coimbatore",latitude=11.0168,longitude=76.9558,capacity=100,collection_radius=10,accepted_food_types=["VEGETARIAN"])
CLAIMS=dict(iss=ISSUER,client_id="client",sub=SUB,token_use="access")


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.existing=Organisation(**BASIC,organisation_id=OWNER,user_id=SUB)
        env=patch.dict(os.environ,{"AUTH_MODE":"cognito","COGNITO_ISSUER":ISSUER,"COGNITO_CLIENT_ID":"client"})
        env.start();self.addCleanup(env.stop)
        self.store=patch.object(users,"store").start()
        self.addCleanup(patch.stopall)
        self.store.get_organisation.side_effect=lambda oid:self.existing if oid==str(OWNER) else None
        self.store.save_organisation.side_effect=lambda org:org

    def client(self,claims=CLAIMS):
        app=FastAPI();app.include_router(users.profile_router);app.add_middleware(CognitoIdentityMiddleware)
        async def gw(scope,receive,send):
            if claims:
                scope["aws.event"]={"requestContext":{"authorizer":{"jwt":{"claims":claims}}}}
            await app(scope,receive,send)
        return TestClient(gw)

    def test_update_identity_and_address(self):
        body=BASIC|dict(capacity=200,address="Public test collection centre",organisation_id=str(uuid4()),user_id="forged")
        r=self.client().post("/profile",json=body,headers={"X-Organisation-ID":str(uuid4())})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["organisation_id"],str(OWNER))
        self.assertEqual(r.json()["user_id"],SUB)
        self.assertEqual(r.json()["capacity"],200)
        self.assertEqual(r.json()["address"],"Public test collection centre")
        saved=self.store.save_organisation.call_args.args[0]
        self.assertEqual(saved.created_at,self.existing.created_at)

    def test_role_cannot_change(self):
        r=self.client().post("/profile",json=BASIC|{"role":"DONOR"})
        self.assertEqual(r.status_code,422)
        self.store.save_organisation.assert_not_called()

    def test_no_verified_identity_denied(self):
        r=self.client(None).post("/profile",json=BASIC)
        self.assertEqual(r.status_code,401)
        self.store.save_organisation.assert_not_called()

    def test_bad_data_rejected(self):
        for invalid in [{"capacity":0},{"latitude":91},{"accepted_food_types":["UNKNOWN"]},{"address":"x"*301}]:
            self.assertEqual(self.client().post("/profile",json=BASIC|invalid).status_code,422)
        self.store.save_organisation.assert_not_called()

    def test_old_document_valid(self):
        self.assertEqual(self.existing.address,"")
        now=datetime.now(timezone.utc)
        d=DonationCreate(food_name="Test food",food_type="VEGETARIAN",servings=150,city="Coimbatore",latitude=11.0168,longitude=76.9558,prepared_at=now-timedelta(minutes=10),pickup_deadline=now+timedelta(hours=1),storage_details="Demo only")
        self.assertEqual(d.address,"")
        self.assertEqual(DonationCreate(**(d.model_dump()|{"address":"Public demo location"})).address,"Public demo location")

if __name__=="__main__":unittest.main()
