
import importlib
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

store_module = importlib.import_module("database.store")
service_module = importlib.import_module("services.donation_service")

from models.organisation import Organisation, OrganisationRole
from models.donation import Donation, DonationStatus, FoodType


# ---------------- TEST DATABASE ----------------

@pytest.fixture
def test_store(tmp_path, monkeypatch):
    test_db_path = tmp_path / "test_pickups.db"

    monkeypatch.setattr(
        store_module,
        "DB_PATH",
        test_db_path
    )

    isolated_store = store_module.LocalStore()

    # DonationService imports the shared store directly.
    # Replace that reference with our isolated test database.
    monkeypatch.setattr(
        service_module,
        "store",
        isolated_store
    )

    return isolated_store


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


def create_claimed_donation(test_store, ngo):
    donation = create_donation()

    test_store.save_donation(donation)

    claimed = test_store.claim_donation(
        donation_id=str(donation.donation_id),
        organisation_id=str(ngo.organisation_id)
    )

    assert claimed is not None

    return donation


def create_distributed_donation(test_store, ngo):
    donation = create_claimed_donation(test_store, ngo)

    test_store.update_donation_status(
        donation_id=str(donation.donation_id),
        organisation_id=str(ngo.organisation_id),
        new_status=DonationStatus.COLLECTED
    )

    test_store.update_donation_status(
        donation_id=str(donation.donation_id),
        organisation_id=str(ngo.organisation_id),
        new_status=DonationStatus.DISTRIBUTED,
        distributed_servings=95
    )

    return donation


# ---------------- PICKUP HISTORY TESTS ----------------

def test_ngo_can_retrieve_own_pickup_history(test_store):
    ngo = create_ngo()
    test_store.save_organisation(ngo)

    claimed_donation = create_claimed_donation(test_store, ngo)

    collected_donation = create_claimed_donation(test_store, ngo)

    test_store.update_donation_status(
        donation_id=str(collected_donation.donation_id),
        organisation_id=str(ngo.organisation_id),
        new_status=DonationStatus.COLLECTED
    )

    distributed_donation = create_distributed_donation(
        test_store,
        ngo
    )

    pickups = service_module.donation_service.list_ngo_pickups(
        str(ngo.organisation_id)
    )

    pickup_ids = {str(p.donation_id) for p in pickups}

    assert len(pickups) == 3

    assert pickup_ids == {
        str(claimed_donation.donation_id),
        str(collected_donation.donation_id),
        str(distributed_donation.donation_id)
    }


def test_pickup_history_includes_all_donation_statuses(test_store):
    ngo = create_ngo()
    test_store.save_organisation(ngo)

    create_claimed_donation(test_store, ngo)

    collected = create_claimed_donation(test_store, ngo)

    test_store.update_donation_status(
        donation_id=str(collected.donation_id),
        organisation_id=str(ngo.organisation_id),
        new_status=DonationStatus.COLLECTED
    )

    create_distributed_donation(test_store, ngo)

    pickups = service_module.donation_service.list_ngo_pickups(
        str(ngo.organisation_id)
    )

    statuses = {pickup.status for pickup in pickups}

    assert statuses == {
        DonationStatus.CLAIMED,
        DonationStatus.COLLECTED,
        DonationStatus.DISTRIBUTED
    }


def test_ngo_cannot_see_another_ngos_pickups(test_store):
    ngo_one = create_ngo("NGO One")
    ngo_two = create_ngo("NGO Two")

    test_store.save_organisation(ngo_one)
    test_store.save_organisation(ngo_two)

    donation_one = create_claimed_donation(test_store, ngo_one)
    donation_two = create_claimed_donation(test_store, ngo_two)

    pickups = service_module.donation_service.list_ngo_pickups(
        str(ngo_one.organisation_id)
    )

    pickup_ids = {str(p.donation_id) for p in pickups}

    assert len(pickups) == 1
    assert str(donation_one.donation_id) in pickup_ids
    assert str(donation_two.donation_id) not in pickup_ids


def test_donor_cannot_access_ngo_pickup_history(test_store):
    donor = create_donor()
    test_store.save_organisation(donor)

    with pytest.raises(PermissionError):
        service_module.donation_service.list_ngo_pickups(
            str(donor.organisation_id)
        )


def test_unknown_organisation_cannot_access_pickup_history(test_store):
    unknown_organisation_id = str(uuid4())

    with pytest.raises(LookupError):
        service_module.donation_service.list_ngo_pickups(
            unknown_organisation_id
        )


def test_ngo_with_no_pickups_receives_empty_list(test_store):
    ngo = create_ngo()
    test_store.save_organisation(ngo)

    pickups = service_module.donation_service.list_ngo_pickups(
        str(ngo.organisation_id)
    )

    assert pickups == []
