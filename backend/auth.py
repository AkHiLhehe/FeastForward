"""Translate API Gateway-verified Cognito claims into server-owned identity."""
import os
from uuid import NAMESPACE_URL, uuid5

from fastapi.responses import JSONResponse


class CognitoIdentityMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or (
            os.getenv("AUTH_MODE", "demo") == "demo"
            and not os.getenv("AWS_LAMBDA_FUNCTION_NAME")
        ):
            await self.app(scope, receive, send)
            return

        if scope["method"] == "GET" and scope["path"] == "/health":
            await self.app(scope, receive, send)
            return

        # An unauthenticated browser preflight is not a business API operation.
        if scope["method"] == "OPTIONS":
            await self.app(scope, receive, send)
            return

        event = scope.get("aws.event") or {}
        claims = (event.get("requestContext", {})
                  .get("authorizer", {}).get("jwt", {}).get("claims", {}))
        issuer = os.getenv("COGNITO_ISSUER")
        client_id = os.getenv("COGNITO_CLIENT_ID")
        sub = claims.get("sub")

        if (
            os.getenv("AUTH_MODE") != "cognito"
            or not issuer or not client_id
            or not isinstance(sub, str) or not sub
            or claims.get("iss") != issuer
            or claims.get("client_id") != client_id
            or claims.get("token_use") != "access"
        ):
            await JSONResponse(
                {"detail": "A verified Cognito access token is required"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )(scope, receive, send)
            return

        # Never trust a client-provided organisation ID or identity claim.
        organisation_id = str(uuid5(NAMESPACE_URL, f"{issuer}#{sub}"))
        scope = dict(scope)
        state = dict(scope.get("state", {}))
        state["cognito_sub"] = sub
        state["organisation_id"] = organisation_id
        scope["state"] = state
        scope["headers"] = [
            (key, value) for key, value in scope.get("headers", [])
            if key.lower() != b"x-organisation-id"
        ] + [(b"x-organisation-id", organisation_id.encode("ascii"))]
        await self.app(scope, receive, send)
