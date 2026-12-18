
import importlib
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

store_module = importlib.import_module("database.store")

from models.organisation import Organisation, OrganisationRole
from models.donation import Donation, FoodType, DonationStatus


# ---------------- TEST DATABASE ----------------

@pytest.fixture
def test_store(tmp_path, monkeypatch):
    test_db_path = tmp_path / "test_status.db"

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
        servings=100,
        city="Coimbatore",
        latitude=11.0168,
        longitude=76.9558,
        prepared_at=now - timedelta(hours=1),
        pickup_deadline=now + timedelta(hours=3),
        storage_details="Stored in covered food containers"
    )


def create_ngo(name="Test NGO"):
    return Organisation(
        user_id=str(uuid4()),
        name=name,
        role=OrganisationRole.NGO,
        city="Coimbatore",
        latitude=11.0168,
        longitude=76.9558,
        capacity=150,
        collection_radius=15,
        accepted_food_types=["VEGETARIAN"]
    )


def create_donor():
    return Organisation(
        user_id=str(uuid4()),
        name="Test Donor",
        role=OrganisationRole.DONOR,
        city="Coimbatore",
        latitude=11.0168,
        longitude=76.9558
    )


def create_claimed_donation(test_store):
    donation = create_donation()
    ngo = create_ngo()

    test_store.save_donation(donation)
    test_store.save_organisation(ngo)

    claimed = test_store.claim_donation(
        str(donation.donation_id),
        str(ngo.organisation_id)
    )

    assert claimed is not None

    return donation, ngo


# ---------------- COLLECTION TESTS ----------------

def test_assigned_ngo_can_mark_donation_collected(test_store):
    donation, ngo = create_claimed_donation(test_store)

    result = test_store.update_donation_status(
        donation_id=str(donation.donation_id),
        organisation_id=str(ngo.organisation_id),
        new_status=DonationStatus.COLLECTED
    )

    assert result.status == DonationStatus.COLLECTED

    saved = test_store.get_donation(str(donation.donation_id))

    assert saved.status == DonationStatus.COLLECTED


# ---------------- DISTRIBUTION TESTS ----------------

def test_assigned_ngo_can_mark_donation_distributed(test_store):
    donation, ngo = create_claimed_donation(test_store)

    test_store.update_donation_status(
        donation_id=str(donation.donation_id),
        organisation_id=str(ngo.organisation_id),
        new_status=DonationStatus.COLLECTED
    )

    result = test_store.update_donation_status(
        donation_id=str(donation.donation_id),
        organisation_id=str(ngo.organisation_id),
        new_status=DonationStatus.DISTRIBUTED,
        distributed_servings=95
    )

    assert result.status == DonationStatus.DISTRIBUTED
    assert result.distributed_servings == 95

    saved = test_store.get_donation(str(donation.donation_id))

    assert saved.status == DonationStatus.DISTRIBUTED
    assert saved.distributed_servings == 95


# ---------------- OWNERSHIP TESTS ----------------

def test_different_ngo_cannot_update_donation(test_store):
    donation, assigned_ngo = create_claimed_donation(test_store)

    another_ngo = create_ngo("Another NGO")
    test_store.save_organisation(another_ngo)

    with pytest.raises(PermissionError):
        test_store.update_donation_status(
            donation_id=str(donation.donation_id),
            organisation_id=str(another_ngo.organisation_id),
            new_status=DonationStatus.COLLECTED
        )

    saved = test_store.get_donation(str(donation.donation_id))

    assert saved.status == DonationStatus.CLAIMED


def test_donor_cannot_update_donation_status(test_store):
    donation, ngo = create_claimed_donation(test_store)

    donor = create_donor()
    test_store.save_organisation(donor)

    with pytest.raises(PermissionError):
        test_store.update_donation_status(
            donation_id=str(donation.donation_id),
            organisation_id=str(donor.organisation_id),
            new_status=DonationStatus.COLLECTED
        )


# ---------------- INVALID TRANSITION TESTS ----------------

def test_distribution_before_collection_is_rejected(test_store):
    donation, ngo = create_claimed_donation(test_store)

    with pytest.raises(ValueError):
        test_store.update_donation_status(
            donation_id=str(donation.donation_id),
            organisation_id=str(ngo.organisation_id),
            new_status=DonationStatus.DISTRIBUTED,
            distributed_servings=50
        )

    saved = test_store.get_donation(str(donation.donation_id))

    assert saved.status == DonationStatus.CLAIMED


def test_distributed_servings_cannot_exceed_donation(test_store):
    donation, ngo = create_claimed_donation(test_store)

    test_store.update_donation_status(
        donation_id=str(donation.donation_id),
        organisation_id=str(ngo.organisation_id),
        new_status=DonationStatus.COLLECTED
    )

    with pytest.raises(ValueError):
        test_store.update_donation_status(
            donation_id=str(donation.donation_id),
            organisation_id=str(ngo.organisation_id),
            new_status=DonationStatus.DISTRIBUTED,
            distributed_servings=150
        )

    saved = test_store.get_donation(str(donation.donation_id))

    assert saved.status == DonationStatus.COLLECTED
    assert saved.distributed_servings == 0


def test_donation_cannot_be_distributed_twice(test_store):
    donation, ngo = create_claimed_donation(test_store)

    test_store.update_donation_status(
        donation_id=str(donation.donation_id),
        organisation_id=str(ngo.organisation_id),
        new_status=DonationStatus.COLLECTED
    )

    test_store.update_donation_status(
        donation_id=str(donation.donation_id),
        organisation_id=str(ngo.organisation_id),
        new_status=DonationStatus.DISTRIBUTED,
        distributed_servings=90
    )

    with pytest.raises(ValueError):
        test_store.update_donation_status(
            donation_id=str(donation.donation_id),
            organisation_id=str(ngo.organisation_id),
            new_status=DonationStatus.DISTRIBUTED,
            distributed_servings=95
        )

    saved = test_store.get_donation(str(donation.donation_id))

    assert saved.status == DonationStatus.DISTRIBUTED
    assert saved.distributed_servings == 90
