import unittest
from datetime import datetime, timedelta, timezone, date
from unittest.mock import patch
from uuid import uuid4
from fastapi import FastAPI
from fastapi.testclient import TestClient
from models.organisation import Organisation
from models.donation import Donation
from services.winter_relief import rank_winter, weather_for, impact, upcoming_events, _weather
from routes import winter

NOW = datetime(2026,12,19,7,tzinfo=timezone.utc)
def ngo(**kw):
    data=dict(name="Demo NGO",role="NGO",city="Chennai",latitude=13,longitude=80,
              capacity=100,collection_radius=10,accepted_food_types=["VEGETARIAN"],user_id="ngo")
    return Organisation(**(data|kw))
def donation(**kw):
    data=dict(food_name="Rice",food_type="VEGETARIAN",servings=100,city="Chennai",
              latitude=13,longitude=80,prepared_at=NOW-timedelta(hours=1),
              pickup_deadline=NOW+timedelta(hours=2),storage_details="Test only",
              donor_id=uuid4(),created_at=NOW)
    return Donation(**(data|kw))
class WinterTests(unittest.TestCase):
    def test_cold_ranking_and_filters(self):
        standard=ngo(name="Standard")
        relief=ngo(name="Relief",winter_relief=True)
        bad=[ngo(winter_relief=True,capacity=99),ngo(winter_relief=True,accepted_food_types=["VEGAN"]),
             ngo(winter_relief=True,latitude=14),ngo(winter_relief=True,available_until=NOW)]
        result=rank_winter(donation(),[standard,relief,*bad],weather_for(13,80,"demo"),NOW)
        self.assertEqual([x["organisation_name"] for x in result],["Relief","Standard"])
        self.assertTrue(result[0]["winter_priority_applied"])
        self.assertFalse(result[1]["winter_priority_applied"])
        self.assertLessEqual(result[0]["total_score"],1)
    def test_warm_and_unavailable_unchanged(self):
        for source in ["live","unavailable"]:
            results=rank_winter(donation(),[ngo(winter_relief=True)],{"cold":False,"source":source},NOW)
            self.assertEqual(results[0]["baseline_score"],results[0]["total_score"])
    def test_expired(self):
        self.assertEqual(rank_winter(donation(),[ngo(winter_relief=True)],weather_for(13,80,"demo"),NOW+timedelta(hours=3)),[])
    def test_weather_failure(self):
        _weather.cache_clear()
        with patch("services.winter_relief.urlopen",side_effect=TimeoutError):
            self.assertEqual(weather_for(13,80)["source"],"unavailable")
        _weather.cache_clear()
    def test_impact_is_outcome_of_season_listings(self):
        done=donation(status="DISTRIBUTED",claimed_by=uuid4(),distributed_servings=80)
        old=donation(status="DISTRIBUTED",created_at=NOW-timedelta(days=60),distributed_servings=90)
        result=impact([done,old,donation()],date(2026,12,19))
        self.assertEqual(result["distributed_servings"],80)
        self.assertEqual(result["listings"],2)
        self.assertEqual(result["receiving_organisations"],1)
        self.assertEqual(len(upcoming_events(date(2026,12,19))),3)
    def test_profile_default(self):
        self.assertFalse(ngo().winter_relief)
    def test_route_security(self):
        app=FastAPI(); app.include_router(winter.router)
        owner=Organisation(name="Donor",role="DONOR",city="Chennai",latitude=13,longitude=80,user_id="owner")
        async def identity(scope,receive,send):
            scope["state"]={"cognito_sub":"owner","organisation_id":str(owner.organisation_id)}
            await app(scope,receive,send)
        with patch.object(winter,"store") as store:
            store.get_organisation.return_value=owner
            store.get_donation.return_value=donation()
            url="/winter/matches/"+str(uuid4())+"?scenario=demo"
            self.assertEqual(TestClient(app).get(url).status_code,401)
            self.assertEqual(TestClient(identity).get(url).status_code,404)
            store.get_donation.return_value=donation(donor_id=owner.organisation_id,
                prepared_at=datetime.now(timezone.utc)-timedelta(hours=1),
                pickup_deadline=datetime.now(timezone.utc)+timedelta(hours=2))
            store.list_organisations.return_value=[ngo(winter_relief=True)]
            res=TestClient(identity).get(url)
            self.assertEqual(res.status_code,200,res.text)
            self.assertEqual(res.json()["weather"]["source"],"demo")
            self.assertEqual(len(res.json()["matches"]),1)
            store.save_donation.assert_not_called()
if __name__=="__main__":unittest.main()
