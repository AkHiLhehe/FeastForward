"""Unit tests for the trusted-claims middleware. No real token or AWS call."""
import os
import unittest
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from auth import CognitoIdentityMiddleware

ISSUER = "https://example.invalid/test-pool"
CLIENT = "test-client"
SUB = "test-subject"


class IdentityTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {
            "AUTH_MODE": "cognito",
            "COGNITO_ISSUER": ISSUER,
            "COGNITO_CLIENT_ID": CLIENT,
        })
        env.start()
        self.addCleanup(env.stop)

    def client(self, claims=None):
        app = FastAPI()
        app.add_middleware(CognitoIdentityMiddleware)

        @app.get("/profile")
        def profile(request: Request):
            return {"id": request.headers.get("x-organisation-id"),
                    "sub": request.state.cognito_sub}

        @app.get("/health")
        def health():
            return {"status": "healthy"}

        async def gateway(scope, receive, send):
            if scope["type"] == "http" and claims is not None:
                scope["aws.event"] = {"requestContext": {
                    "authorizer": {"jwt": {"claims": claims}}
                }}
            await app(scope, receive, send)

        return TestClient(gateway)

    def test_missing_claims_fail(self):
        self.assertEqual(self.client().get("/profile").status_code, 401)

    def test_public_health(self):
        self.assertEqual(self.client().get("/health").status_code, 200)

    def test_forged_header_overwritten(self):
        claims = {"iss": ISSUER, "client_id": CLIENT, "sub": SUB,
                  "token_use": "access"}
        r = self.client(claims).get("/profile", headers={"X-Organisation-ID": "forged"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["id"], str(uuid5(NAMESPACE_URL, f"{ISSUER}#{SUB}")))
        self.assertEqual(r.json()["sub"], SUB)

    def test_id_token_and_wrong_client_rejected(self):
        base = {"iss": ISSUER, "client_id": CLIENT, "sub": SUB,
                "token_use": "access"}
        for changes in [{"token_use": "id"}, {"client_id": "other"}, {"iss": "other"}]:
            self.assertEqual(self.client(base | changes).get("/profile").status_code, 401)


if __name__ == "__main__":
    unittest.main()
