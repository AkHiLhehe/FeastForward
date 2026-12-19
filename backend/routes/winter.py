"""Cognito-scoped, read-only Winter Relief workspace."""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, HTTPException, Request
from database.store import store
from models.donation import DonationStatus
from models.organisation import OrganisationRole
from services.winter_relief import IST, COLD_THRESHOLD_C, impact, rank_winter, weather_for, upcoming_events

router = APIRouter(prefix="/winter", tags=["Winter relief"])
LIMIT = 100

def profile(request):
    oid = getattr(request.state, "organisation_id", None)
    sub = getattr(request.state, "cognito_sub", None)
    if not oid or not sub:
        raise HTTPException(401, "Verified Cognito identity required")
    org = store.get_organisation(str(oid))
    if not org or org.user_id != sub:
        raise HTTPException(403, "Register your organisation first")
    return org

@router.get("/overview")
def overview(request: Request, scenario: Literal["live", "demo"]="live"):
    org = profile(request)
    oid = str(org.organisation_id)
    now = datetime.now(timezone.utc)
    today = now.astimezone(IST).date()
    donor = org.role == OrganisationRole.DONOR
    records = (store.list_donations(donor_id=oid, limit=LIMIT+1) if donor
               else store.list_pickups(oid))
    records = [d for d in records if str(d.donor_id if donor else d.claimed_by)==oid]
    selected = records[:LIMIT]
    result = {"weather": weather_for(org.latitude, org.longitude, scenario),
              "threshold_c": COLD_THRESHOLD_C, "impact": impact(selected, today),
              "truncated": len(records)>LIMIT, "events": upcoming_events(today),
              "winter_relief": org.winter_relief,
              "open_donations": [{"donation_id": str(d.donation_id), "food_name": d.food_name,
                                  "servings": d.servings, "pickup_deadline": d.pickup_deadline}
                                 for d in selected if donor and d.status==DonationStatus.AVAILABLE
                                 and d.pickup_deadline>now]}
    return result

@router.get("/matches/{donation_id}")
def matches(donation_id: UUID, request: Request, scenario: Literal["live", "demo"]="live"):
    org = profile(request)
    if org.role != OrganisationRole.DONOR:
        raise HTTPException(403, "Only the donor can view ranked matches")
    donation = store.get_donation(str(donation_id))
    if not donation or donation.donor_id != org.organisation_id:
        raise HTTPException(404, "Donation not found")
    now = datetime.now(timezone.utc)
    if donation.status != DonationStatus.AVAILABLE or donation.pickup_deadline <= now:
        raise HTTPException(409, "Donation is unavailable or expired")
    weather = weather_for(donation.latitude, donation.longitude, scenario)
    rows = rank_winter(donation, store.list_organisations(OrganisationRole.NGO), weather, now)
    return {"weather": weather, "threshold_c": COLD_THRESHOLD_C, "matches": rows,
            "mode": "recommendation_only"}
