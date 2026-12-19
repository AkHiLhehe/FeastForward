import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from services.ai_draft import DraftUnavailable, make_draft, parse_draft
from routes import ai_draft
from models.organisation import OrganisationRole

class ModelTests(unittest.TestCase):
    def test_valid_and_missing(self):
        self.assertEqual(parse_draft('{"food_name":"Biryani","servings":150}').servings, 150)
        self.assertIsNone(parse_draft('{}').food_type)
    def test_invalid_rejected(self):
        for s in ['{"servings":"150"}', '{"servings":0}', '{"food_type":"SAFE"}', '{"pickup_deadline":"now"}', 'not json']:
            with self.subTest(s=s), self.assertRaises(DraftUnavailable):
                parse_draft(s)
    def test_model_mock(self):
        client=Mock()
        client.converse.return_value={"stopReason":"end_turn","output":{"message":{"content":[{"text":'{"food_name":"இட்லி","servings":50}'}]}}}
        self.assertEqual(make_draft("50 இட்லி", client).servings,50)
        self.assertIn("system",client.converse.call_args.kwargs)
    def test_provider_unavailable(self):
        client=Mock()
        client.converse.side_effect=RuntimeError("secret provider data")
        with self.assertRaises(DraftUnavailable) as e:
            make_draft("50 meals",client)
        self.assertNotIn("secret",str(e.exception))

class RouteTests(unittest.TestCase):
    def client(self, authenticated=True):
        app=FastAPI()
        app.include_router(ai_draft.router)
        @app.middleware("http")
        async def identity(req, call_next):
            if authenticated:
                req.state.organisation_id="test-org"
                req.state.cognito_sub="verified-sub"
            return await call_next(req)
        return TestClient(app)

    def test_auth_and_role(self):
        self.assertEqual(self.client(False).post('/ai/draft',json={"description":"50 meals"},headers={"X-Organisation-ID":"forged"}).status_code,401)
        with patch.object(ai_draft.store,"get_organisation",return_value=SimpleNamespace(role=OrganisationRole.NGO)):
            self.assertEqual(self.client().post('/ai/draft',json={"description":"50 meals"}).status_code,403)

    def test_enabled_draft_and_error(self):
        with patch.object(ai_draft.store,"get_organisation",return_value=SimpleNamespace(role=OrganisationRole.DONOR)), patch.dict("os.environ",{"BEDROCK_ENABLED":"true"}), patch.object(ai_draft,"make_draft",return_value=parse_draft('{"servings":50}')) as make:
            r=self.client().post('/ai/draft',json={"description":"50 meals"})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["source"],"bedrock")
            self.assertEqual(r.json()["draft"]["servings"],50)
            self.assertEqual(self.client().post('/ai/draft',json={"description":"x"*1501}).status_code,422)
            make.side_effect=DraftUnavailable("Unavailable")
            self.assertEqual(self.client().post('/ai/draft',json={"description":"50 meals"}).status_code,503)

if __name__ == "__main__":
    unittest.main()
