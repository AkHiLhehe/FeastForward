from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

import database.store as storage
from main import app
from models.donation import Donation, DonationStatus


def create_org(c, role="DONOR", **overrides):
    payload = {
        "name": "Demo " + role,
        "role": role,
        "city": "Coimbatore",
        "latitude": 11.0168,
        "longitude": 76.9558,
    }
    if role == "NGO":
        payload.update(capacity=100, collection_radius=10,
                       accepted_food_types=["VEGETARIAN"])
    payload.update(overrides)
    r = c.post("/organisations", json=payload)
    assert r.status_code == 201, r.text
    return r.json()["organisation_id"]


def identity(org_id):
    return {"X-Organisation-ID": org_id}


def food_data(**overrides):
    now = datetime.now(timezone.utc)
    data = {
        "food_name": "Vegetable Biryani",
        "food_type": "VEGETARIAN",
        "servings": 50,
        "city": "Coimbatore",
        "latitude": 11.0168,
        "longitude": 76.9558,
        "prepared_at": (now - timedelta(minutes=10)).isoformat(),
        "pickup_deadline": (now + timedelta(hours=2)).isoformat(),
        "storage_details": "Simulated demo listing",
    }
    data.update(overrides)
    return data


def create_donation(c, donor_id, **overrides):
    r = c.post("/donations/", json=food_data(**overrides),
               headers=identity(donor_id))
    assert r.status_code == 201, r.text
    return r.json()["donation_id"]


class PhaseOneTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        replacement = patch.object(storage, "DB_PATH", Path(temp.name) / "test.db")
        replacement.start()
        self.addCleanup(replacement.stop)
        storage.store.initialize_database()
        self.client = TestClient(app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def test_organisation_profile_and_list(self):
        client = self.client
        donor = create_org(client)
        ngo = create_org(client, "NGO")
        assert client.get("/profile", headers=identity(donor)).json()["role"] == "DONOR"
        assert client.get(f"/organisations/{ngo}").json()["role"] == "NGO"
        assert len(client.get("/organisations").json()) == 2
        assert len(client.get("/organisations?role=NGO").json()) == 1
        assert client.get("/profile").status_code == 422


    def test_ngo_availability_requires_timezone(self):
        client = self.client
        r = client.post("/organisations", json={
            "name":"Demo NGO", "role":"NGO", "city":"Coimbatore",
            "latitude":11, "longitude":77, "capacity":100,
            "collection_radius":10, "accepted_food_types":["VEGETARIAN"],
            "available_until":"2027-01-01T12:00:00",
        })
        assert r.status_code == 422


    def test_expired_history_and_available_listing(self):
        client = self.client
        donor = create_org(client)
        now = datetime.now(timezone.utc)
        expired = Donation(
            **food_data(prepared_at=(now-timedelta(hours=4)).isoformat(),
                        pickup_deadline=(now-timedelta(hours=1)).isoformat()),
            donor_id=donor,
        )
        storage.store.save_donation(expired)
        assert client.get(f"/donations/{expired.donation_id}").status_code == 200
        assert client.get("/donations/", params={"mine":"true"},
                          headers=identity(donor)).json()[0]["donation_id"] == str(expired.donation_id)
        assert client.get("/donations/").json() == []
        ngo = create_org(client, "NGO")
        assert client.post(f"/donations/{expired.donation_id}/claim",
                           headers=identity(ngo)).status_code == 409
        assert client.post("/donations/", json=food_data(
            prepared_at=(now-timedelta(hours=4)).isoformat(),
            pickup_deadline=(now-timedelta(hours=1)).isoformat()),
            headers=identity(donor)).status_code == 422


    def test_donor_history_filters_before_limit(self):
        client = self.client
        donor = create_org(client)
        other = create_org(client)
        mine = create_donation(client, donor)
        create_donation(client, other)
        r = client.get("/donations/", params={"mine":"true","limit":1},
                       headers=identity(donor))
        assert [x["donation_id"] for x in r.json()] == [mine]


    def test_matching_claim_race_and_distribution(self):
        client = self.client
        donor = create_org(client)
        ngo_a = create_org(client, "NGO")
        ngo_b = create_org(client, "NGO")
        create_org(client, "NGO", capacity=5)
        donation_id = create_donation(client, donor)
        matches = client.get(f"/donations/{donation_id}/matches").json()
        assert {m["organisation_id"] for m in matches} == {ngo_a, ngo_b}
        with ThreadPoolExecutor(max_workers=2) as pool:
            ids = [ngo_a, ngo_b]
            results = list(pool.map(lambda id_: client.post(
                f"/donations/{donation_id}/claim", headers=identity(id_)), ids))
        assert sorted(r.status_code for r in results) == [200, 409]
        winner = ids[next(i for i,r in enumerate(results) if r.status_code == 200)]
        loser = ngo_b if winner == ngo_a else ngo_a
        endpoint = f"/donations/{donation_id}/status"
        assert client.post(endpoint, json={"new_status":"COLLECTED"},
                           headers=identity(loser)).status_code == 403
        assert client.post(endpoint, json={"new_status":"COLLECTED"},
                           headers=identity(winner)).status_code == 200
        assert client.post(endpoint, json={"new_status":"DISTRIBUTED","distributed_servings":51},
                           headers=identity(winner)).status_code == 400
        body = {"new_status":"DISTRIBUTED","distributed_servings":45}
        assert client.post(endpoint, json=body, headers=identity(winner)).status_code == 200
        assert client.post(endpoint, json=body, headers=identity(winner)).status_code == 400
        assert client.get("/stats/").json() == {
            "completed_donations":1,"distributed_servings":45}


    def test_expired_claimed_pickup_rejected(self):
        client = self.client
        donor = create_org(client)
        ngo = create_org(client, "NGO")
        now = datetime.now(timezone.utc)
        expired = Donation(
            **food_data(prepared_at=(now-timedelta(hours=4)).isoformat(),
                        pickup_deadline=(now-timedelta(hours=1)).isoformat()),
            donor_id=donor, claimed_by=ngo, status=DonationStatus.CLAIMED,
        )
        storage.store.save_donation(expired)
        assert client.post(f"/donations/{expired.donation_id}/status",
                           json={"new_status":"COLLECTED"}, headers=identity(ngo)).status_code == 400


    def test_cors_preflight(self):
        client = self.client
        r = client.options("/donations/", headers={
            "Origin":"http://localhost:5173",
            "Access-Control-Request-Method":"POST",
            "Access-Control-Request-Headers":"X-Organisation-ID,Content-Type",
        })
        assert r.status_code == 200
        assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
        rejected = client.options("/donations/", headers={
            "Origin":"https://untrusted.example",
            "Access-Control-Request-Method":"POST",
        })
        assert rejected.status_code == 400
