"""Local-development organisation and profile routes.

X-Organisation-ID identifies a demo account; it is NOT authentication.
Replace this with verified Cognito identity before public deployment.
"""
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException
from database.store import store
from models.organisation import Organisation, OrganisationCreate, OrganisationRole

router = APIRouter(prefix="/organisations", tags=["Organisations"])
profile_router = APIRouter(tags=["Profile"])


@router.post("", response_model=Organisation, status_code=201)
def create_organisation(data: OrganisationCreate):
    # Temporary local identity; Cognito subject replaces this in Phase 2/3.
    organisation = Organisation(
        **data.model_dump(),
        user_id=f"local-{uuid4()}",
    )
    return store.save_organisation(organisation)


@router.get("", response_model=list[Organisation])
def list_organisations(role: OrganisationRole | None = None):
    # Local demo account selector.
    if role is not None:
        return store.list_organisations(role)
    return (
        store.list_organisations(OrganisationRole.DONOR)
        + store.list_organisations(OrganisationRole.NGO)
    )


@router.get("/{organisation_id}", response_model=Organisation)
def get_organisation(organisation_id: UUID):
    organisation = store.get_organisation(str(organisation_id))
    if organisation is None:
        raise HTTPException(status_code=404, detail="Organisation not found")
    return organisation


@profile_router.get("/profile", response_model=Organisation)
def get_profile(
    organisation_id: UUID = Header(..., alias="X-Organisation-ID"),
):
    return get_organisation(organisation_id)
