import unittest
from datetime import date,datetime,timedelta,timezone
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from services.surplus_forecast import aggregate,make_forecast,demo_history,predict,IST
from routes import analytics
from models.organisation import OrganisationRole

TODAY=date(2026,12,19)
def row(ago,servings,oid="owner"):
    return SimpleNamespace(created_at=datetime.combine(TODAY-timedelta(days=ago),datetime.min.time(),IST)+timedelta(hours=12),servings=servings,donor_id=oid)

class ForecastTests(unittest.TestCase):
    def test_aggregate_IST_and_missing_days(self):
        rows,total=aggregate([row(3,10),row(3,20),row(1,15),row(0,90),row(-1,800),row(100,1000)],TODAY)
        self.assertEqual([r["servings"] for r in rows],[30,0,15]);self.assertEqual(total,90)
        # UTC 20:30 is the next day in India.
        midnight=SimpleNamespace(created_at=datetime(2026,12,18,20,30,tzinfo=timezone.utc),servings=5)
        self.assertEqual(aggregate([midnight],TODAY),([],5))
    def test_insufficient_and_truncation(self):
        self.assertEqual(make_forecast([],TODAY)["status"],"insufficient_data")
        self.assertEqual(make_forecast(demo_history(TODAY),TODAY,truncated=True)["forecast"],[])
        sparse=[{"date":(TODAY-timedelta(days=40-i)).isoformat(),"servings":int(i==0)*100,"listings":int(i==0)} for i in range(40)]
        self.assertEqual(make_forecast(sparse,TODAY)["status"],"insufficient_data")
    def test_demo_forecast_reproducible(self):
        result=make_forecast(demo_history(TODAY),TODAY,source="demo")
        self.assertEqual(result["status"],"forecast_ready");self.assertEqual(result["source"],"demo")
        self.assertEqual(len(result["forecast"]),7)
        expected_dates = [
            (TODAY + timedelta(days=i)).isoformat()
            for i in range(1, 8)
        ]
        self.assertEqual(
            [item["date"] for item in result["forecast"]],
            expected_dates
        )
        self.assertEqual(result["total_forecast"],sum(x["servings"] for x in result["forecast"]))
        for x in result["forecast"]:
            self.assertLessEqual(x["lower"],x["servings"]);self.assertGreaterEqual(x["upper"],x["servings"])
        self.assertEqual(result,make_forecast(demo_history(TODAY),TODAY,source="demo"))
    def test_holdout_excluded_from_model_selection(self):
        history=demo_history(TODAY)
        a=make_forecast(history,TODAY)
        for r in history[-7:]:r["servings"]=100000
        b=make_forecast(history,TODAY)
        self.assertEqual(a["model"],b["model"])
        self.assertEqual(a["evaluation"]["validation_mae"],b["evaluation"]["validation_mae"])
        self.assertNotEqual(a["evaluation"]["holdout_mae"],b["evaluation"]["holdout_mae"])
    def test_constant_week(self):
        rows=[{"date":(TODAY-timedelta(days=42-i)).isoformat(),"servings":25,"listings":1} for i in range(42)]
        result=make_forecast(rows,TODAY)
        self.assertEqual(result["model"]["id"],"rolling_mean");self.assertEqual(result["evaluation"]["holdout_mae"],0)
        self.assertEqual(result["total_forecast"],175)

class ApiTests(unittest.TestCase):
    def client(self,authenticated=True):
        app=FastAPI();app.include_router(analytics.router)
        @app.middleware("http")
        async def identity(req,call_next):
            if authenticated:
                req.state.organisation_id="owner";req.state.cognito_sub="verified"
            return await call_next(req)
        return TestClient(app)
    def test_auth_and_ngo_rejected(self):
        self.assertEqual(self.client(False).get("/analytics/forecast",headers={"X-Organisation-ID":"owner"}).status_code,401)
        with patch.object(analytics.store,"get_organisation",return_value=SimpleNamespace(role=OrganisationRole.NGO)):
            self.assertEqual(self.client().get("/analytics/forecast").status_code,403)
    def test_private_data_and_demo(self):
        with patch.object(analytics,"local_today",return_value=TODAY),patch.object(analytics.store,"get_organisation",return_value=SimpleNamespace(role=OrganisationRole.DONOR)),patch.object(analytics.store,"list_donations",return_value=[row(1,20),row(1,1000,"other")]) as read:
            client=self.client();r=client.get("/analytics/forecast",headers={"X-Organisation-ID":"other"})
            self.assertEqual(r.status_code,200);self.assertEqual(r.json()["listed_servings"],20)
            self.assertEqual(read.call_args.kwargs["donor_id"],"owner")
            read.reset_mock();d=client.get("/analytics/forecast?source=demo")
            self.assertEqual(d.json()["source"],"demo");read.assert_not_called()

if __name__=="__main__":unittest.main()
