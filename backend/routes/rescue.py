
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request

from database.store import store
from models.donation import DonationStatus
from models.organisation import OrganisationRole
from models.rescue import (
    RescueDonationOverview,
    RescueOverviewResponse,
    RescuePlanResponse,
)
from services.rescue_optimizer import build_rescue_plan


router = APIRouter(prefix="/rescue", tags=["Rescue Command Centre"])

LIMIT = 100


def profile(request: Request):
    oid = getattr(request.state, "organisation_id", None)
    sub = getattr(request.state, "cognito_sub", None)

    if not oid or not sub:
        raise HTTPException(401, "Verified Cognito identity required")

    org = store.get_organisation(str(oid))

    if not org or org.user_id != sub:
        raise HTTPException(403, "Register your organisation first")

    if org.role != OrganisationRole.DONOR:
        raise HTTPException(403, "Rescue Centre is available to donors only")

    return org


def get_commitments(organisations):
    commitments = {}

    for ngo in organisations:
        ngo_id = str(ngo.organisation_id)
        commitments[ngo_id] = store.list_pickups(ngo_id)

    return commitments


@router.get("/overview", response_model=RescueOverviewResponse)
def overview(request: Request):
    org = profile(request)
    oid = str(org.organisation_id)
    now = datetime.now(timezone.utc)

    records = store.list_donations(
        donor_id=oid,
        status=DonationStatus.AVAILABLE,
        limit=LIMIT + 1,
        unexpired_only=True
    )

    records = [
        donation for donation in records
        if str(donation.donor_id) == oid
        and donation.status == DonationStatus.AVAILABLE
        and donation.pickup_deadline > now
    ]

    truncated = len(records) > LIMIT
    selected = records[:LIMIT]

    organisations = store.list_organisations(OrganisationRole.NGO)
    commitments = get_commitments(organisations)

    donations = []
    data_complete = True

    for donation in selected:
        plan = build_rescue_plan(
            donation=donation,
            organisations=organisations,
            commitments_by_ngo=commitments,
            now=now
        )

        donations.append(
            RescueDonationOverview(
                donation_id=str(donation.donation_id),
                food_name=donation.food_name,
                category=donation.food_type.value,
                servings=donation.servings,
                deadline=donation.pickup_deadline,
                whole_batch_eligible=plan.whole_batch_eligible,
                covered=plan.covered,
                unallocated=plan.unallocated,
                reason=(
                    "No feasible NGO allocation found"
                    if plan.covered == 0
                    else None
                )
            )
        )

        data_complete = data_complete and plan.data_complete

    assumptions = [
        "Recommendations are estimates based on current organisation and pickup records.",
        "Suggested allocations do not reserve NGO capacity.",
        "Actual collection must follow the existing donation claim process."
    ]

    return RescueOverviewResponse(
        donations=donations,
        generated_at=now,
        data_complete=data_complete,
        truncated=truncated,
        assumptions=assumptions
    )


@router.get("/{donation_id}/plan", response_model=RescuePlanResponse)
def plan(donation_id: str, request: Request):
    org = profile(request)
    oid = str(org.organisation_id)

    donation = store.get_donation(donation_id)

    if donation is None or str(donation.donor_id) != oid:
        raise HTTPException(404, "Donation not found")

    now = datetime.now(timezone.utc)

    if donation.status != DonationStatus.AVAILABLE:
        raise HTTPException(409, "Donation is no longer available")

    if donation.pickup_deadline <= now:
        raise HTTPException(409, "Donation pickup deadline has passed")

    organisations = store.list_organisations(OrganisationRole.NGO)
    commitments = get_commitments(organisations)

    return build_rescue_plan(
        donation=donation,
        organisations=organisations,
        commitments_by_ngo=commitments,
        now=now
    )
