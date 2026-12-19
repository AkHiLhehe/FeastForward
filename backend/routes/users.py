"""Organisation registration and profile routes for demo and Cognito modes."""
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, Request
from database.store import store
from models.organisation import Organisation, OrganisationCreate, OrganisationRole

router = APIRouter(prefix="/organisations", tags=["Organisations"])
profile_router = APIRouter(tags=["Profile"])


@router.post("", response_model=Organisation, status_code=201)
def create_organisation(data: OrganisationCreate, request: Request):
    # Local demo mode remains available for the existing SQLite tests.
    sub = getattr(request.state, "cognito_sub", None)
    if sub is None:
        organisation = Organisation(
            **data.model_dump(),
            user_id=f"local-{uuid4()}",
        )
        return store.save_organisation(organisation)

    # Both fields come from verified JWT claims, never from request JSON.
    organisation = Organisation(
        **data.model_dump(),
        organisation_id=UUID(request.state.organisation_id),
        user_id=sub,
    )

    # Create once per identity. Concurrent registration cannot switch roles.
    from botocore.exceptions import ClientError
    try:
        store.organisations.put_item(
            Item={
                "organisation_id": str(organisation.organisation_id),
                "user_id": sub,
                "role": organisation.role.value,
                "city": organisation.city,
                "document": organisation.model_dump_json(),
            },
            ConditionExpression="attribute_not_exists(organisation_id)",
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise HTTPException(
                status_code=409,
                detail="An organisation is already registered; use /profile",
            ) from exc
        raise
    return organisation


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

@profile_router.post("/profile", response_model=Organisation)
def update_profile(data: OrganisationCreate, request: Request,
                   organisation_id: UUID = Header(..., alias="X-Organisation-ID")):
    """Update preferences for the authenticated identity only; preserve role and IDs."""
    existing = get_organisation(organisation_id)
    sub = getattr(request.state, "cognito_sub", None)
    if sub is not None and (
        existing.user_id != sub
        or str(existing.organisation_id) != getattr(request.state, "organisation_id", None)
    ):
        raise HTTPException(status_code=403, detail="You cannot edit another organisation")
    if existing.role != data.role:
        raise HTTPException(status_code=422, detail="Organisation role cannot be changed")
    if data.role == OrganisationRole.NGO:
        valid = {"VEGETARIAN", "NON_VEGETARIAN", "VEGAN", "OTHER"}
        if any(food not in valid for food in data.accepted_food_types):
            raise HTTPException(status_code=422, detail="Unknown accepted food category")
    updated = Organisation(
        **data.model_dump(),
        organisation_id=existing.organisation_id,
        user_id=existing.user_id,
        created_at=existing.created_at,
    )
    return store.save_organisation(updated)

