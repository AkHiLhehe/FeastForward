"""Authenticated donor-only draft endpoint, with no storage writes."""
import os
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from database.store import store
from models.organisation import OrganisationRole
from services.ai_draft import Draft, DraftUnavailable, make_draft

router = APIRouter(prefix="/ai", tags=["AI draft"])

class DraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    description: str = Field(min_length=3, max_length=1500)

class DraftResponse(BaseModel):
    source: str = "bedrock"
    draft: Draft

@router.post("/draft", response_model=DraftResponse)
def create_draft(data: DraftRequest, request: Request):
    # Require middleware-provided Cognito identity even in local demo mode.
    oid = getattr(request.state, "organisation_id", None)
    if not oid or not getattr(request.state, "cognito_sub", None):
        raise HTTPException(401, "A verified Cognito donor account is required")
    organisation = store.get_organisation(str(oid))
    if organisation is None or organisation.role != OrganisationRole.DONOR:
        raise HTTPException(403, "Register a donor organisation to use AI drafting")
    if os.getenv("BEDROCK_ENABLED", "false").lower() != "true":
        raise HTTPException(503, "AI drafting is not enabled; local extraction remains available")
    try:
        return DraftResponse(draft=make_draft(data.description))
    except DraftUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
