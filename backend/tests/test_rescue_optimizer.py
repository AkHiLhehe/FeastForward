
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from models.donation import Donation, DonationStatus, FoodType
from models.organisation import Organisation, OrganisationRole
from models.rescue import ExclusionReason
from services.rescue_optimizer import build_rescue_plan


NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)


def make_donation(
    servings=500,
    status=DonationStatus.AVAILABLE,
    deadline_minutes=120,
):
    return Donation(
        donor_id=uuid4(),
        food_name="Prepared meals",
        food_type=FoodType.VEGETARIAN,
        servings=servings,
        city="Coimbatore",
        address="Test address",
        latitude=11.0168,
        longitude=76.9558,
        prepared_at=NOW - timedelta(hours=1),
        pickup_deadline=NOW + timedelta(minutes=deadline_minutes),
        storage_details="Stored safely",
        status=status,
    )


def make_ngo(
    name="Test NGO",
    capacity=500,
    latitude=11.0168,
    longitude=76.9558,
    radius=20,
    accepted_types=None,
    available_until=None,
    role=OrganisationRole.NGO,
):
    return Organisation(
        organisation_id=uuid4(),
        user_id="test-user",
        name=name,
        role=role,
        city="Coimbatore",
        address="NGO address",
        latitude=latitude,
        longitude=longitude,
        capacity=capacity,
        collection_radius=radius,
        accepted_food_types=accepted_types or ["VEGETARIAN"],
        available_until=available_until,
    )


def make_commitment(servings, status=DonationStatus.CLAIMED):
    return Donation(
        donor_id=uuid4(),
        food_name="Existing commitment",
        food_type=FoodType.VEGETARIAN,
        servings=servings,
        city="Coimbatore",
        latitude=11.0168,
        longitude=76.9558,
        prepared_at=NOW - timedelta(hours=1),
        pickup_deadline=NOW + timedelta(hours=2),
        storage_details="Stored safely",
        status=status,
    )


def commitments_for(*ngos):
    return {str(ngo.organisation_id): [] for ngo in ngos}


def test_allocates_batch_across_multiple_ngos():
    donation = make_donation(servings=500)

    ngos = [
        make_ngo("NGO A", capacity=200),
        make_ngo("NGO B", capacity=180),
        make_ngo("NGO C", capacity=120),
    ]

    result = build_rescue_plan(
        donation,
        ngos,
        commitments_for(*ngos),
        NOW,
    )

    assert result.covered == 500
    assert result.unallocated == 0
    assert sum(item.servings for item in result.allocations) == 500
    assert len(result.allocations) == 3
    assert result.whole_batch_eligible == 0


def test_does_not_allocate_more_than_remaining_capacity():
    donation = make_donation(servings=120)
    ngo = make_ngo(capacity=150)

    commitments = {
        str(ngo.organisation_id): [
            make_commitment(50, DonationStatus.CLAIMED)
        ]
    }

    result = build_rescue_plan(donation, [ngo], commitments, NOW)

    assert result.allocations[0].remaining_capacity == 100
    assert result.allocations[0].servings == 100
    assert result.covered == 100
    assert result.unallocated == 20


def test_collected_commitments_reduce_remaining_capacity():
    donation = make_donation(servings=100)
    ngo = make_ngo(capacity=150)

    commitments = {
        str(ngo.organisation_id): [
            make_commitment(50, DonationStatus.COLLECTED)
        ]
    }

    result = build_rescue_plan(donation, [ngo], commitments, NOW)

    assert result.allocations[0].remaining_capacity == 100
    assert result.covered == 100


def test_available_commitments_do_not_reduce_capacity():
    donation = make_donation(servings=100)
    ngo = make_ngo(capacity=150)

    commitments = {
        str(ngo.organisation_id): [
            make_commitment(50, DonationStatus.AVAILABLE)
        ]
    }

    result = build_rescue_plan(donation, [ngo], commitments, NOW)

    assert result.allocations[0].remaining_capacity == 150
    assert result.covered == 100


def test_excludes_ngo_that_does_not_accept_food_category():
    donation = make_donation()
    ngo = make_ngo(accepted_types=["VEGAN"])

    result = build_rescue_plan(
        donation, [ngo], commitments_for(ngo), NOW
    )

    assert result.allocations == []
    assert result.exclusions[0].reason == ExclusionReason.CATEGORY_NOT_ACCEPTED


def test_excludes_ngo_outside_collection_radius():
    donation = make_donation()
    ngo = make_ngo(
        latitude=11.1,
        longitude=76.9558,
        radius=2,
    )

    result = build_rescue_plan(
        donation, [ngo], commitments_for(ngo), NOW
    )

    assert result.allocations == []
    assert result.exclusions[0].reason == ExclusionReason.OUTSIDE_RADIUS


def test_excludes_ngo_when_insufficient_time_remains():
    donation = make_donation(deadline_minutes=29)
    ngo = make_ngo()

    result = build_rescue_plan(
        donation, [ngo], commitments_for(ngo), NOW
    )

    assert result.allocations == []
    assert result.exclusions[0].reason == ExclusionReason.INSUFFICIENT_TIME


def test_exactly_thirty_minutes_is_sufficient_at_zero_distance():
    donation = make_donation(deadline_minutes=30)
    ngo = make_ngo()

    result = build_rescue_plan(
        donation, [ngo], commitments_for(ngo), NOW
    )

    assert result.covered == donation.servings
    assert result.exclusions == []


def test_excludes_ngo_that_is_no_longer_available():
    donation = make_donation()
    ngo = make_ngo(
        available_until=NOW - timedelta(minutes=1)
    )

    result = build_rescue_plan(
        donation, [ngo], commitments_for(ngo), NOW
    )

    assert result.allocations == []
    assert result.exclusions[0].reason == ExclusionReason.NO_AVAILABILITY


def test_missing_commitment_data_marks_result_incomplete():
    donation = make_donation()
    ngo = make_ngo()

    result = build_rescue_plan(donation, [ngo], {}, NOW)

    assert result.data_complete is False
    assert result.allocations == []


def test_donor_organisation_is_not_considered_for_allocation():
    donation = make_donation()
    donor = make_ngo(role=OrganisationRole.DONOR)

    result = build_rescue_plan(
        donation, [donor], commitments_for(donor), NOW
    )

    assert result.allocations == []
    assert result.exclusions == []


def test_rejects_donation_that_is_not_available():
    donation = make_donation(status=DonationStatus.CLAIMED)

    with pytest.raises(ValueError, match="Donation is not available"):
        build_rescue_plan(donation, [], {}, NOW)


def test_rejects_expired_donation():
    donation = make_donation(deadline_minutes=-1)

    with pytest.raises(ValueError, match="Donation pickup deadline has passed"):
        build_rescue_plan(donation, [], {}, NOW)


def test_rejects_timezone_naive_current_time():
    donation = make_donation()
    naive_now = datetime(2026, 12, 19, 12, 0)

    with pytest.raises(ValueError, match="timezone information"):
        build_rescue_plan(donation, [], {}, naive_now)
