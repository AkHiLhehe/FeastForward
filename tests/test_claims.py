
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

import importlib

store_module = importlib.import_module("database.store")

from models.organisation import Organisation, OrganisationRole
from models.donation import Donation, FoodType, DonationStatus


# ---------------- TEST DATABASE ----------------

@pytest.fixture
def test_store(tmp_path, monkeypatch):
    """
    Create an isolated SQLite database for each test.
    The actual FeastForward database remains untouched.
    """
    test_db_path = tmp_path / "test_feastforward.db"

    monkeypatch.setattr(
        store_module,
        "DB_PATH",
        test_db_path
    )

    return store_module.LocalStore()


# ---------------- TEST DATA HELPERS ----------------

def create_donation():
    now = datetime.now(timezone.utc)

    return Donation(
        donor_id=uuid4(),
        food_name="Vegetable Biryani",
        food_type=FoodType.VEGETARIAN,
        servings=50,
        city="Coimbatore",
        latitude=11.0168,
        longitude=76.9558,
        prepared_at=now - timedelta(hours=1),
        pickup_deadline=now + timedelta(hours=2),
        storage_details="Stored in covered food containers"
    )


def create_ngo(
    name="Test NGO",
    capacity=100,
    radius=10,
    accepted_types=None,
    latitude=11.0168,
    longitude=76.9558,
    available_until=None
):
    return Organisation(
        user_id=str(uuid4()),
        name=name,
        role=OrganisationRole.NGO,
        city="Coimbatore",
        latitude=latitude,
        longitude=longitude,
        capacity=capacity,
        collection_radius=radius,
        accepted_food_types=accepted_types or ["VEGETARIAN"],
        available_until=available_until
    )


# ---------------- CLAIM TESTS ----------------

def test_successful_claim_updates_donation(test_store):
    donation = create_donation()
    ngo = create_ngo()

    test_store.save_donation(donation)
    test_store.save_organisation(ngo)

    result = test_store.claim_donation(
        str(donation.donation_id),
        str(ngo.organisation_id)
    )

    assert result is not None
    assert result.status == DonationStatus.CLAIMED
    assert result.claimed_by == ngo.organisation_id

    saved_donation = test_store.get_donation(
        str(donation.donation_id)
    )

    assert saved_donation.status == DonationStatus.CLAIMED
    assert saved_donation.claimed_by == ngo.organisation_id


def test_second_ngo_cannot_claim_already_claimed_donation(test_store):
    donation = create_donation()

    ngo1 = create_ngo(name="NGO One")
    ngo2 = create_ngo(name="NGO Two")

    test_store.save_donation(donation)
    test_store.save_organisation(ngo1)
    test_store.save_organisation(ngo2)

    first_result = test_store.claim_donation(
        str(donation.donation_id),
        str(ngo1.organisation_id)
    )

    second_result = test_store.claim_donation(
        str(donation.donation_id),
        str(ngo2.organisation_id)
    )

    assert first_result is not None
    assert second_result is None

    saved_donation = test_store.get_donation(
        str(donation.donation_id)
    )

    assert saved_donation.claimed_by == ngo1.organisation_id


def test_ineligible_ngo_cannot_claim_donation(test_store):
    donation = create_donation()

    ngo = create_ngo(
        accepted_types=["NON_VEGETARIAN"]
    )

    test_store.save_donation(donation)
    test_store.save_organisation(ngo)

    result = test_store.claim_donation(
        str(donation.donation_id),
        str(ngo.organisation_id)
    )

    assert result is None

    saved_donation = test_store.get_donation(
        str(donation.donation_id)
    )

    assert saved_donation.status == DonationStatus.AVAILABLE
    assert saved_donation.claimed_by is None


def test_expired_donation_cannot_be_claimed(test_store):
    donation = create_donation()
    ngo = create_ngo()

    test_store.save_donation(donation)
    test_store.save_organisation(ngo)

    # Simulate a donation that expired after it was created.
    with test_store.get_connection() as conn:
        expired_deadline = (
            datetime.now(timezone.utc) - timedelta(minutes=10)
        ).isoformat()

        row = conn.execute(
            """
            SELECT document FROM donations
            WHERE donation_id = ?
            """,
            (str(donation.donation_id),)
        ).fetchone()

        document = json.loads(row["document"])
        document["pickup_deadline"] = expired_deadline

        conn.execute(
            """
            UPDATE donations
            SET document = ?
            WHERE donation_id = ?
            """,
            (
                json.dumps(document),
                str(donation.donation_id)
            )
        )

    result = test_store.claim_donation(
        str(donation.donation_id),
        str(ngo.organisation_id)
    )

    assert result is None


def test_donor_cannot_claim_donation(test_store):
    donation = create_donation()

    donor = Organisation(
        user_id=str(uuid4()),
        name="Test Donor",
        role=OrganisationRole.DONOR,
        city="Coimbatore",
        latitude=11.0168,
        longitude=76.9558
    )

    test_store.save_donation(donation)
    test_store.save_organisation(donor)

    with pytest.raises(PermissionError):
        test_store.claim_donation(
            str(donation.donation_id),
            str(donor.organisation_id)
        )


def test_simultaneous_claims_allow_only_one_winner(test_store):
    donation = create_donation()

    ngo1 = create_ngo(name="Concurrent NGO One")
    ngo2 = create_ngo(name="Concurrent NGO Two")

    test_store.save_donation(donation)
    test_store.save_organisation(ngo1)
    test_store.save_organisation(ngo2)

    def attempt_claim(ngo):
        return test_store.claim_donation(
            str(donation.donation_id),
            str(ngo.organisation_id)
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(attempt_claim, [ngo1, ngo2])
        )

    successful_claims = [
        result for result in results
        if result is not None
    ]

    rejected_claims = [
        result for result in results
        if result is None
    ]

    assert len(successful_claims) == 1
    assert len(rejected_claims) == 1

    saved_donation = test_store.get_donation(
        str(donation.donation_id)
    )

    assert saved_donation.status == DonationStatus.CLAIMED

    assert saved_donation.claimed_by in [
        ngo1.organisation_id,
        ngo2.organisation_id
    ]
