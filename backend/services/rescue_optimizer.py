
from datetime import datetime, timezone
from math import ceil, isfinite
from models.donation import Donation, DonationStatus
from models.organisation import Organisation, OrganisationRole
from models.rescue import (
    ExclusionReason,
    RescueAllocation,
    RescueExclusion,
    RescuePlanResponse,
)
from services.matching import MatchingService


AVERAGE_SPEED_KMH = 30
HANDOFF_BUFFER_MINUTES = 30


def build_rescue_plan(
    donation: Donation,
    organisations: list[Organisation],
    commitments_by_ngo: dict,
    now: datetime,
) -> RescuePlanResponse:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Current time must include timezone information")

    if donation.status != DonationStatus.AVAILABLE:
        raise ValueError("Donation is not available")

    if donation.pickup_deadline <= now:
        raise ValueError("Donation pickup deadline has passed")

    allocations = []
    exclusions = []
    eligible = []
    data_complete = True
    assumptions = [
        "Distance is estimated using straight-line Haversine distance.",
        "Travel time assumes an average speed of 30 km/h.",
        "A 30-minute handoff buffer is included in deadline checks.",
        "NGO capacity is reduced by CLAIMED and COLLECTED commitments.",
        "Recommendations do not reserve capacity or confirm collection."
    ]

    for ngo in organisations:
        if ngo.role != OrganisationRole.NGO:
            continue

        ngo_id = str(ngo.organisation_id)

        if ngo.latitude is None or ngo.longitude is None:
            exclusions.append(RescueExclusion(
                ngo_id=ngo_id,
                ngo_name=ngo.name,
                reason=ExclusionReason.MISSING_LOCATION
            ))
            continue

        coordinates = (
            donation.latitude,
            donation.longitude,
            ngo.latitude,
            ngo.longitude
        )

        if not all(isfinite(float(value)) for value in coordinates):
            exclusions.append(RescueExclusion(
                ngo_id=ngo_id,
                ngo_name=ngo.name,
                reason=ExclusionReason.MISSING_LOCATION
            ))
            continue

        if not (
            -90 <= ngo.latitude <= 90
            and -180 <= ngo.longitude <= 180
            and -90 <= donation.latitude <= 90
            and -180 <= donation.longitude <= 180
        ):
            exclusions.append(RescueExclusion(
                ngo_id=ngo_id,
                ngo_name=ngo.name,
                reason=ExclusionReason.MISSING_LOCATION
            ))
            continue

        if (
            ngo.capacity is None
            or ngo.capacity <= 0
            or ngo.collection_radius is None
            or ngo.collection_radius <= 0
        ):
            exclusions.append(RescueExclusion(
                ngo_id=ngo_id,
                ngo_name=ngo.name,
                reason=ExclusionReason.INVALID_CAPACITY
            ))
            continue

        accepted_types = {
            item.strip().upper()
            for item in ngo.accepted_food_types
        }

        if donation.food_type.value.upper() not in accepted_types:
            exclusions.append(RescueExclusion(
                ngo_id=ngo_id,
                ngo_name=ngo.name,
                reason=ExclusionReason.CATEGORY_NOT_ACCEPTED
            ))
            continue

        distance = MatchingService.calculate_distance_km(
            donation.latitude,
            donation.longitude,
            ngo.latitude,
            ngo.longitude
        )

        if distance > ngo.collection_radius:
            exclusions.append(RescueExclusion(
                ngo_id=ngo_id,
                ngo_name=ngo.name,
                reason=ExclusionReason.OUTSIDE_RADIUS
            ))
            continue

        if ngo.available_until is not None:
            if (
                ngo.available_until.tzinfo is None
                or ngo.available_until.utcoffset() is None
            ):
                data_complete = False
                exclusions.append(RescueExclusion(
                    ngo_id=ngo_id,
                    ngo_name=ngo.name,
                    reason=ExclusionReason.NO_AVAILABILITY
                ))
                continue

        if ngo.available_until is not None and ngo.available_until <= now:
            exclusions.append(RescueExclusion(
                ngo_id=ngo_id,
                ngo_name=ngo.name,
                reason=ExclusionReason.NO_AVAILABILITY
            ))
            continue

        if ngo_id not in commitments_by_ngo:
            data_complete = False
            continue

        commitments = commitments_by_ngo[ngo_id]
        committed_servings = 0

        for commitment in commitments:
            if commitment.status in (
                DonationStatus.CLAIMED,
                DonationStatus.COLLECTED
            ):
                committed_servings += commitment.servings

        remaining_capacity = max(
            0,
            ngo.capacity - committed_servings
        )

        if remaining_capacity <= 0:
            exclusions.append(RescueExclusion(
                ngo_id=ngo_id,
                ngo_name=ngo.name,
                reason=ExclusionReason.INVALID_CAPACITY
            ))
            continue

        eta_minutes = ceil(distance / AVERAGE_SPEED_KMH * 60)
        required_minutes = eta_minutes + HANDOFF_BUFFER_MINUTES

        cutoff = donation.pickup_deadline

        if ngo.available_until is not None:
            cutoff = min(cutoff, ngo.available_until)

        if (cutoff - now).total_seconds() < required_minutes * 60:
            exclusions.append(RescueExclusion(
                ngo_id=ngo_id,
                ngo_name=ngo.name,
                reason=ExclusionReason.INSUFFICIENT_TIME
            ))
            continue

        eligible.append({
            "ngo_id": ngo_id,
            "ngo_name": ngo.name,
            "distance": distance,
            "eta": eta_minutes,
            "capacity": remaining_capacity,
            "winter_relief": ngo.winter_relief

        })

    eligible.sort(
        key=lambda item: (item["distance"], item["ngo_id"])
    )

    whole_batch_eligible = sum(
        1 for item in eligible
        if item["capacity"] >= donation.servings
    )

    remaining_servings = donation.servings

    for item in eligible:
        if remaining_servings <= 0:
            break

        allocated = min(
            remaining_servings,
            item["capacity"]
        )

        allocations.append(RescueAllocation(
            ngo_id=item["ngo_id"],
            ngo_name=item["ngo_name"],
            servings=allocated,
            distance_km=round(item["distance"], 2),
            eta_minutes=item["eta"],
            remaining_capacity=item["capacity"],
            winter_relief=item["winter_relief"]
        ))

        remaining_servings -= allocated

    covered = donation.servings - remaining_servings

    return RescuePlanResponse(
        donation_id=str(donation.donation_id),
        servings=donation.servings,
        whole_batch_eligible=whole_batch_eligible,
        covered=covered,
        unallocated=remaining_servings,
        allocations=allocations,
        exclusions=exclusions,
        generated_at=now,
        data_complete=data_complete,
        assumptions=assumptions
    )
