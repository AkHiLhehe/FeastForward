"""Donation route handlers: create, list, detail, matches and status."""

from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel, Field

from models.donation import Donation, DonationCreate, DonationStatus
from services.donation_service import donation_service

pickups_router = APIRouter(
    prefix="/pickups",
    tags=["Pickups"]
)

stats_router = APIRouter(
    prefix="/stats",
    tags=["Statistics"]
)

router = APIRouter(
    prefix="/donations",
    tags=["Donations"]
)


# ---------------- REQUEST MODELS ----------------

class DonationStatusUpdate(BaseModel):
    new_status: DonationStatus
    distributed_servings: int | None = Field(default=None, gt=0)


# ---------------- CREATE DONATION ----------------

@router.post("/", response_model=Donation, status_code=201)
def create_donation(
    donation_data: DonationCreate,
    organisation_id: str = Header(
        ...,
        alias="X-Organisation-ID"
    )
):
    try:
        return donation_service.create_donation(
            donor_id=organisation_id,
            donation_data=donation_data
        )

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))

    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error))


# ---------------- LIST DONATIONS ----------------

@router.get("/", response_model=list[Donation])
def list_donations(
    city: str | None = Query(default=None),
    mine: bool = Query(default=False),
    organisation_id: str | None = Header(
        default=None,
        alias="X-Organisation-ID"
    ),
    limit: int = Query(default=50, ge=1, le=100)
):
    try:
        if mine:
            if not organisation_id:
                raise HTTPException(
                    status_code=401,
                    detail="Organisation ID is required"
                )

            return donation_service.list_donor_donations(
                donor_id=organisation_id,
                limit=limit
            )

        return donation_service.list_available_donations(
            city=city,
            limit=limit
        )

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))

    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error))

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


# ---------------- FIND MATCHING NGOS ----------------

@router.get("/{donation_id}/matches")
def find_donation_matches(donation_id: str):
    try:
        return donation_service.find_matches(donation_id)

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


# ---------------- GET SINGLE DONATION ----------------

@router.get("/{donation_id}", response_model=Donation)
def get_donation(donation_id: str):
    try:
        return donation_service.get_donation(donation_id)

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


# ---------------- CLAIM DONATION ----------------

@router.post("/{donation_id}/claim", response_model=Donation)
def claim_donation(
    donation_id: str,
    organisation_id: str = Header(..., alias="X-Organisation-ID")
):
    try:
        claimed_donation = donation_service.claim_donation(
            donation_id=donation_id,
            organisation_id=organisation_id
        )

        if claimed_donation is None:
            raise HTTPException(
                status_code=409,
                detail="Donation is unavailable, expired, or NGO is not eligible"
            )

        return claimed_donation

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))

    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error))


# ---------------- UPDATE DONATION STATUS ----------------

@router.post("/{donation_id}/status", response_model=Donation)
def update_donation_status(
    donation_id: str,
    status_data: DonationStatusUpdate,
    organisation_id: str = Header(
        ...,
        alias="X-Organisation-ID"
    )
):
    try:
        return donation_service.update_donation_status(
            donation_id=donation_id,
            organisation_id=organisation_id,
            new_status=status_data.new_status,
            distributed_servings=status_data.distributed_servings
        )

    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))

    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error))

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
# ---------------- NGO PICKUP HISTORY ----------------

@pickups_router.get("/", response_model=list[Donation])
def list_ngo_pickups(
    organisation_id: str = Header(
        ...,
        alias="X-Organisation-ID"
    )
):
    try:
        return donation_service.list_ngo_pickups(
            organisation_id=organisation_id
        )

    except LookupError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=403,
            detail=str(error)
        )
# ---------------- DASHBOARD STATISTICS ----------------

@stats_router.get("/")
def get_impact_statistics():
    return donation_service.get_impact_statistics()