import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from models.organisation import OrganisationRole
from models.donation import DonationStatus
from routes import contacts as route
from services.contact_store import MemoryContacts

class ContactTests(unittest.TestCase):
    def setUp(self):
        self.donor,self.ngo,self.outsider=uuid4(),uuid4(),uuid4()
        self.donation=uuid4()
        self.status=DonationStatus.CLAIMED
        self.claimed=self.ngo
        self.repo=MemoryContacts()
        self.orgs={str(self.donor): SimpleNamespace(role=OrganisationRole.DONOR,user_id="donor",name="Donor"),
                   str(self.ngo): SimpleNamespace(role=OrganisationRole.NGO,user_id="ngo",name="NGO"),
                   str(self.outsider):SimpleNamespace(role=OrganisationRole.NGO,user_id="other",name="Other")}
        app=FastAPI();app.include_router(route.router)
        @app.middleware("http")
        async def identity(req:Request,call_next):
            # Test fixture only: stands in for gateway-verified middleware.
            oid=req.headers.get("test-identity")
            if oid in self.orgs:
                req.state.organisation_id=oid
                req.state.cognito_sub=self.orgs[oid].user_id
            return await call_next(req)
        self.client=TestClient(app)
        self.url="/contacts/"+str(self.donation)
        self.patch_store=patch.object(route,"store");store=self.patch_store.start()
        self.addCleanup(self.patch_store.stop)
        store.get_organisation.side_effect=lambda oid:self.orgs.get(oid)
        store.get_donation.side_effect=lambda did: SimpleNamespace(donor_id=self.donor,claimed_by=self.claimed,status=self.status) if did==str(self.donation) else None
        p=patch.object(route,"contacts",self.repo);p.start();self.addCleanup(p.stop)
        self.verified=patch.object(route,"verified_email",side_effect=lambda req:req.state.cognito_sub+"@example.org")
        self.verified.start();self.addCleanup(self.verified.stop)
    def request(self,who,share=None,**kwargs):
        headers={"test-identity":str(who),"X-Organisation-ID":str(self.donor)}
        return self.client.get(self.url,headers=headers,**kwargs) if share is None else self.client.post(self.url,headers=headers,json={"share":share},**kwargs)
    def test_mutual_consent_and_revoke(self):
        r=self.request(self.donor,True);self.assertEqual(r.status_code,200,r.text)
        self.assertIsNone(r.json()["peer_email"])
        self.assertIsNone(self.request(self.ngo).json()["peer_email"])
        r=self.request(self.ngo,True)
        self.assertEqual(r.json()["peer_email"],"donor@example.org")
        r=self.request(self.donor)
        self.assertEqual(r.json()["peer_email"],"ngo@example.org")
        self.assertEqual(r.headers["cache-control"],"no-store")
        self.request(self.ngo,False)
        self.assertIsNone(self.request(self.donor).json()["peer_email"])
        self.assertIsNone(self.request(self.ngo).json()["peer_email"])
    def test_no_access_for_outsider_or_unauthenticated(self):
        self.request(self.donor,True);self.request(self.ngo,True)
        self.assertEqual(self.request(self.outsider).status_code,404)
        self.assertEqual(self.request(self.outsider,True).status_code,404)
        self.assertEqual(self.client.get(self.url,headers={"X-Organisation-ID":str(self.donor)}).status_code,401)
    def test_only_during_claim_or_collection(self):
        self.status=DonationStatus.AVAILABLE;self.claimed=None
        self.assertEqual(self.request(self.donor,True).status_code,404)
        self.claimed=self.ngo;self.status=DonationStatus.COLLECTED
        self.assertEqual(self.request(self.donor,True).status_code,200)
        self.status=DonationStatus.DISTRIBUTED
        self.assertEqual(self.request(self.donor).status_code,409)
    def test_cannot_supply_arbitrary_email(self):
        response=self.client.post(self.url,headers={"test-identity":str(self.donor)},json={"share":True,"email":"forged@example.org"})
        self.assertEqual(response.status_code,422)
        self.assertIsNone(self.repo.get(str(self.donation),str(self.donor)))
    def test_expired_consent_hidden(self):
        self.request(self.donor,True);self.request(self.ngo,True)
        with patch("services.contact_store.time.time",return_value=10**10):
            self.assertIsNone(self.request(self.donor).json()["peer_email"])
    def test_isolated_donations(self):
        self.repo.put(str(uuid4()),str(self.donor),"donor@example.org")
        self.assertFalse(self.request(self.donor).json()["sharing"])

class VerifiedEmailTests(unittest.TestCase):
    def test_cognito_email_requires_verified_and_matching_sub(self):
        req=SimpleNamespace(headers={"authorization":"Bearer token"},state=SimpleNamespace(cognito_sub="owner"))
        def attrs(sub,verified):
            return {"sub":sub,"email":"owner@example.org","email_verified":verified}
        with patch.object(route,"_cognito_attributes") as client:
            client.return_value=attrs("owner","true")
            self.assertEqual(route.verified_email(req),"owner@example.org")
            client.assert_called_once_with("token")
            for sub,verified,code in [("other","true",403),("owner","false",409)]:
                client.return_value=attrs(sub,verified)
                with self.assertRaises(Exception) as exc:route.verified_email(req)
                self.assertEqual(exc.exception.status_code,code)

if __name__=="__main__":unittest.main()
