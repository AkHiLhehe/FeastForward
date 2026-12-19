"""Mutual opt-in on a successfully claimed donation, using verified Cognito emails."""
import os
import re
from uuid import UUID
from fastapi import APIRouter, Request, Response, HTTPException
from pydantic import BaseModel, ConfigDict, StrictBool
from database.store import store
from models.donation import DonationStatus
from models.organisation import OrganisationRole
from services.contact_store import contacts

router = APIRouter(prefix="/contacts", tags=["Private pickup contacts"])
ACTIVE = {DonationStatus.CLAIMED, DonationStatus.COLLECTED}
EMAIL = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z]{2,63}$")

class Consent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    share: StrictBool

def participants(request: Request, donation_id: UUID):
    oid = getattr(request.state, "organisation_id", None)
    sub = getattr(request.state, "cognito_sub", None)
    if not oid or not sub:
        raise HTTPException(401, "A verified account is required")
    org = store.get_organisation(str(oid))
    if org is None or org.user_id != sub:
        raise HTTPException(403, "Registered organisation required")
    donation = store.get_donation(str(donation_id))
    if donation is None or not donation.claimed_by or str(oid) not in {str(donation.donor_id), str(donation.claimed_by)}:
        raise HTTPException(404, "Pickup contact not available")
    if donation.status not in ACTIVE:
        raise HTTPException(409, "Contact sharing is only open during a claimed or collected pickup")
    is_donor = str(donation.donor_id) == str(oid)
    if org.role != (OrganisationRole.DONOR if is_donor else OrganisationRole.NGO):
        raise HTTPException(403, "Pickup participant role mismatch")
    peer_id = str(donation.claimed_by if is_donor else donation.donor_id)
    peer = store.get_organisation(peer_id)
    if peer is None or peer.role != (OrganisationRole.NGO if is_donor else OrganisationRole.DONOR):
        raise HTTPException(404, "Pickup contact not available")
    return str(oid), peer_id, peer.name

def _cognito_attributes(token):
    import boto3
    from botocore.config import Config
    client = boto3.client("cognito-idp", region_name=os.getenv("AWS_REGION", "ap-south-1"),
                          config=Config(connect_timeout=3, read_timeout=5, retries={"total_max_attempts":1}))
    result = client.get_user(AccessToken=token)
    return {a["Name"]: a["Value"] for a in result["UserAttributes"]}

def verified_email(request: Request):
    # Do not accept a client-supplied email or ID token. GetUser is token-authorised.
    prefix, _, token = request.headers.get("authorization", "").partition(" ")
    if prefix.lower() != "bearer" or not token:
        raise HTTPException(401, "Sign in again before sharing your email")
    try:
        attrs = _cognito_attributes(token)
    except Exception:
        raise HTTPException(503, "Could not verify your account email. Try signing in again.") from None
    email = attrs.get("email", "")
    if attrs.get("sub") != request.state.cognito_sub:
        raise HTTPException(403, "Account identity mismatch")
    if attrs.get("email_verified", "").lower() != "true" or len(email)>254 or not EMAIL.fullmatch(email):
        raise HTTPException(409, "Verify your account email before sharing it")
    return email

def state(donation_id, oid, peer_id, peer_name):
    try:
        own = contacts.get(donation_id, oid)
        other = contacts.get(donation_id, peer_id)
    except Exception:
        raise HTTPException(503, "Contact sharing is temporarily unavailable") from None
    return {"sharing": bool(own), "peer_sharing": bool(other), "peer_name": peer_name,
            "peer_email": other["email"] if own and other else None,
            "expires_at": int(own["expires_at"]) if own else None}

@router.get("/{donation_id}")
def get_contact(donation_id: UUID, request: Request, response: Response):
    oid, peer_id, peer_name = participants(request, donation_id)
    response.headers["Cache-Control"] = "no-store"
    return state(str(donation_id), oid, peer_id, peer_name)

@router.post("/{donation_id}")
def set_contact(donation_id: UUID, data: Consent, request: Request, response: Response):
    oid, peer_id, peer_name = participants(request, donation_id)
    email = verified_email(request) if data.share else None
    # Recheck after the network call before writing/revealing details.
    oid, peer_id, peer_name = participants(request, donation_id)
    try:
        if email:
            contacts.put(str(donation_id), oid, email)
        else:
            contacts.delete(str(donation_id), oid)
    except Exception:
        raise HTTPException(503, "Contact sharing is temporarily unavailable") from None
    response.headers["Cache-Control"] = "no-store"
    return state(str(donation_id), oid, peer_id, peer_name)
