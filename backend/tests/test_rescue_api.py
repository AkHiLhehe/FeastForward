
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from database import store as store_module
from models.donation import Donation, DonationStatus, FoodType
from models.organisation import Organisation, OrganisationRole
from routes import rescue as rescue_routes


NOW = datetime.now(timezone.utc)


def make_org(role=OrganisationRole.DONOR, user_id="test-sub"):
    return Organisation(
        organisation_id=uuid4(),
        user_id=user_id,
        name="Test Organisation",
        role=role,
        city="Coimbatore",
        latitude=11.0168,
        longitude=76.9558,
        capacity=500,
        collection_radius=20,
        accepted_food_types=["VEGETARIAN"],
    )


def make_donation(donor_id, status=DonationStatus.AVAILABLE):
    return Donation(
        donor_id=donor_id,
        food_name="Prepared meals",
        food_type=FoodType.VEGETARIAN,
        servings=100,
        city="Coimbatore",
        latitude=11.0168,
        longitude=76.9558,
        prepared_at=NOW - timedelta(hours=1),
        pickup_deadline=NOW + timedelta(hours=2),
        storage_details="Stored safely",
        status=status,
    )


@pytest.fixture
def setup_api(monkeypatch):
    app = FastAPI()
    app.include_router(rescue_routes.router)

    donor = make_org()
    ngo = make_org(OrganisationRole.NGO, "ngo-sub")
    donation = make_donation(donor.organisation_id)

    monkeypatch.setattr(
        rescue_routes,
        "profile",
        lambda request: donor,
    )

    monkeypatch.setattr(
        store_module.store,
        "list_donations",
        lambda **kwargs: [donation],
    )

    monkeypatch.setattr(
        store_module.store,
        "list_organisations",
        lambda role: [ngo],
    )

    monkeypatch.setattr(
        store_module.store,
        "list_pickups",
        lambda ngo_id: [],
    )

    monkeypatch.setattr(
        store_module.store,
        "get_donation",
        lambda donation_id: donation
        if donation_id == str(donation.donation_id)
        else None,
    )

    return TestClient(app), donor, ngo, donation


def test_overview_returns_donor_donations(setup_api):
    client, donor, ngo, donation = setup_api

    response = client.get("/rescue/overview")

    assert response.status_code == 200

    data = response.json()
    assert len(data["donations"]) == 1
    assert data["donations"][0]["donation_id"] == str(donation.donation_id)
    assert data["donations"][0]["servings"] == 100
    assert data["mode"] == "recommendation_only"
def test_overview_limits_donations_and_reports_truncation(
    setup_api, monkeypatch
):
    client, donor, ngo, donation = setup_api

    donations = [
        make_donation(donor.organisation_id)
        for _ in range(101)
    ]

    monkeypatch.setattr(
        store_module.store,
        "list_donations",
        lambda **kwargs: donations,
    )

    response = client.get("/rescue/overview")

    assert response.status_code == 200

    data = response.json()
    assert len(data["donations"]) == 100
    assert data["truncated"] is True


def test_plan_returns_recommendation(setup_api):
    client, donor, ngo, donation = setup_api

    response = client.get(
        f"/rescue/{donation.donation_id}/plan"
    )

    assert response.status_code == 200

    data = response.json()
    assert data["donation_id"] == str(donation.donation_id)
    assert data["covered"] == 100
    assert data["unallocated"] == 0
    assert data["mode"] == "recommendation_only"


def test_plan_rejects_unknown_donation(setup_api):
    client, donor, ngo, donation = setup_api

    response = client.get(
        f"/rescue/{uuid4()}/plan"
    )

    assert response.status_code == 404


def test_plan_rejects_another_donors_donation(setup_api, monkeypatch):
    client, donor, ngo, donation = setup_api

    other_donation = make_donation(uuid4())

    monkeypatch.setattr(
        store_module.store,
        "get_donation",
        lambda donation_id: other_donation,
    )

    response = client.get(
        f"/rescue/{other_donation.donation_id}/plan"
    )

    assert response.status_code == 404


def test_plan_rejects_claimed_donation(setup_api, monkeypatch):
    client, donor, ngo, donation = setup_api

    claimed = make_donation(
        donor.organisation_id,
        DonationStatus.CLAIMED,
    )

    monkeypatch.setattr(
        store_module.store,
        "get_donation",
        lambda donation_id: claimed,
    )

    response = client.get(
        f"/rescue/{claimed.donation_id}/plan"
    )

    assert response.status_code == 409


def test_plan_rejects_expired_donation(setup_api, monkeypatch):
    client, donor, ngo, donation = setup_api

    expired = make_donation(donor.organisation_id)
    expired.pickup_deadline = NOW - timedelta(minutes=1)

    monkeypatch.setattr(
        store_module.store,
        "get_donation",
        lambda donation_id: expired,
    )

    response = client.get(
        f"/rescue/{expired.donation_id}/plan"
    )

    assert response.status_code == 409


def test_profile_rejects_missing_identity(monkeypatch):
    from starlette.requests import Request

    request = Request({"type": "http", "method": "GET", "path": "/"})

    with pytest.raises(rescue_routes.HTTPException) as error:
        rescue_routes.profile(request)

    assert error.value.status_code == 401


def test_profile_rejects_unregistered_organisation(monkeypatch):
    from starlette.requests import Request

    org_id = str(uuid4())

    request = Request({
        "type": "http",
        "method": "GET",
        "path": "/",
        "state": {
            "organisation_id": org_id,
            "cognito_sub": "test-sub",
        },
    })

    monkeypatch.setattr(
        store_module.store,
        "get_organisation",
        lambda oid: None,
    )

    with pytest.raises(rescue_routes.HTTPException) as error:
        rescue_routes.profile(request)

    assert error.value.status_code == 403


def test_profile_rejects_mismatched_identity(monkeypatch):
    from starlette.requests import Request

    org = make_org(user_id="different-sub")

    request = Request({
        "type": "http",
        "method": "GET",
        "path": "/",
        "state": {
            "organisation_id": str(org.organisation_id),
            "cognito_sub": "test-sub",
        },
    })

    monkeypatch.setattr(
        store_module.store,
        "get_organisation",
        lambda oid: org,
    )

    with pytest.raises(rescue_routes.HTTPException) as error:
        rescue_routes.profile(request)

    assert error.value.status_code == 403


def test_profile_rejects_ngo_access(monkeypatch):
    from starlette.requests import Request

    ngo = make_org(
        role=OrganisationRole.NGO,
        user_id="test-sub",
    )

    request = Request({
        "type": "http",
        "method": "GET",
        "path": "/",
        "state": {
            "organisation_id": str(ngo.organisation_id),
            "cognito_sub": "test-sub",
        },
    })

    monkeypatch.setattr(
        store_module.store,
        "get_organisation",
        lambda oid: ngo,
    )

    with pytest.raises(rescue_routes.HTTPException) as error:
        rescue_routes.profile(request)

    assert error.value.status_code == 403
