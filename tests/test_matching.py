
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from models.organisation import Organisation, OrganisationRole
from models.donation import Donation, FoodType, DonationStatus
from services.matching import matching_service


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
    name,
    latitude,
    longitude,
    capacity=100,
    radius=10,
    accepted_types=None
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
        accepted_food_types=accepted_types or ["VEGETARIAN"]
    )


def test_distance_calculation():

    distance = matching_service.calculate_distance_km(
        11.0168, 76.9558,
        11.0168, 76.9558
    )

    assert distance == 0


def test_incompatible_ngo_is_excluded():

    donation = create_donation()

    ngo = create_ngo(
        "Non Vegetarian NGO",
        11.0168,
        76.9558,
        accepted_types=["NON_VEGETARIAN"]
    )

    results = matching_service.find_eligible_ngos(
        donation,
        [ngo]
    )

    assert len(results) == 0


def test_insufficient_capacity_ngo_is_excluded():

    donation = create_donation()

    ngo = create_ngo(
        "Small NGO",
        11.0168,
        76.9558,
        capacity=20
    )

    results = matching_service.find_eligible_ngos(
        donation,
        [ngo]
    )

    assert len(results) == 0


def test_out_of_range_ngo_is_excluded():

    donation = create_donation()

    ngo = create_ngo(
        "Far NGO",
        11.1000,
        76.9558,
        radius=2
    )

    results = matching_service.find_eligible_ngos(
        donation,
        [ngo]
    )

    assert len(results) == 0


def test_eligible_ngo_is_returned():

    donation = create_donation()

    ngo = create_ngo(
        "Nearby NGO",
        11.0168,
        76.9558,
        capacity=100
    )

    results = matching_service.find_eligible_ngos(
        donation,
        [ngo]
    )

    assert len(results) == 1
    assert results[0].organisation_name == "Nearby NGO"


def test_best_ngo_is_ranked_first():

    donation = create_donation()

    ngo1 = create_ngo(
        "NGO A",
        11.0168,
        76.9558,
        capacity=60
    )

    ngo2 = create_ngo(
        "NGO B",
        11.0168,
        76.9558,
        capacity=100
    )

    results = matching_service.find_eligible_ngos(
        donation,
        [ngo1, ngo2]
    )

    assert len(results) == 2
    assert results[0].organisation_name == "NGO A"

    assert results[0].total_score >= results[1].total_score
