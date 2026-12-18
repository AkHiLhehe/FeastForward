"""Filter and rank eligible NGO matches for a food donation."""


def calculate_match_score(distance_score, urgency_score, need_score):
    """Return a weighted score from 0 to 100.

    Inputs should each be normalised to the range 0..1.
    Hard eligibility checks (capacity, food category, location and deadline)
    must happen before ranking.
    """
    return 100 * (
        0.40 * distance_score
        + 0.35 * urgency_score
        + 0.25 * need_score
    )

from dataclasses import dataclass
from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt
from uuid import UUID

from models.organisation import Organisation, OrganisationRole
from models.donation import Donation, DonationStatus


@dataclass
class MatchResult:
    organisation_id: UUID
    organisation_name: str
    city: str
    distance_km: float
    urgency_score: float
    proximity_score: float
    capacity_fit_score: float
    total_score: float


class MatchingService:
    # The urgency score reaches 1 when the deadline is now,
    # and reaches 0 when at least 24 hours remain.
    URGENCY_WINDOW_HOURS = 24

    @staticmethod
    def calculate_distance_km(
        latitude1: float,
        longitude1: float,
        latitude2: float,
        longitude2: float,
    ) -> float:
        """Calculate approximate straight-line distance using Haversine."""

        earth_radius_km = 6371.0

        lat1 = radians(latitude1)
        lat2 = radians(latitude2)
        lat_difference = radians(latitude2 - latitude1)
        lon_difference = radians(longitude2 - longitude1)

        a = (
            sin(lat_difference / 2) ** 2
            + cos(lat1)
            * cos(lat2)
            * sin(lon_difference / 2) ** 2
        )

        return earth_radius_km * 2 * asin(sqrt(a))

    @classmethod
    def calculate_urgency_score(
        cls,
        donation: Donation,
        now: datetime,
    ) -> float:
        remaining_seconds = (
            donation.pickup_deadline - now
        ).total_seconds()

        urgency_window_seconds = cls.URGENCY_WINDOW_HOURS * 3600

        score = 1 - (
            remaining_seconds / urgency_window_seconds
        )

        return round(max(0.0, min(1.0, score)), 4)

    @staticmethod
    def calculate_proximity_score(
        distance_km: float,
        collection_radius_km: float,
    ) -> float:
        if collection_radius_km <= 0:
            return 0.0

        score = 1 - (distance_km / collection_radius_km)

        return round(max(0.0, min(1.0, score)), 4)

    @staticmethod
    def calculate_capacity_fit_score(
        donation_servings: int,
        ngo_capacity: int,
    ) -> float:
        if ngo_capacity <= 0:
            return 0.0

        # A closer fit to the NGO's available capacity scores higher.
        return round(
            min(donation_servings / ngo_capacity, 1.0),
            4,
        )

    @classmethod
    def find_eligible_ngos(
        cls,
        donation: Donation,
        organisations: list[Organisation],
        now: datetime | None = None,
    ) -> list[MatchResult]:
        """Filter eligible NGOs and rank them for one donation."""

        current_time = now or datetime.now(timezone.utc)

        if current_time.tzinfo is None:
            raise ValueError("Current time must include timezone information")

        if donation.status != DonationStatus.AVAILABLE:
            return []

        if donation.pickup_deadline <= current_time:
            return []

        urgency_score = cls.calculate_urgency_score(
            donation,
            current_time,
        )

        results = []

        for ngo in organisations:
            # Only registered NGO organisations can receive matches.
            if ngo.role != OrganisationRole.NGO:
                continue

            # NGO availability: None means no scheduled cutoff.
            if (
                ngo.available_until is not None
                and ngo.available_until <= current_time
            ):
                continue

            if ngo.capacity is None or ngo.capacity < donation.servings:
                continue

            if ngo.collection_radius is None or ngo.collection_radius <= 0:
                continue

            accepted_types = {
                food_type.strip().upper()
                for food_type in ngo.accepted_food_types
            }

            if donation.food_type.value not in accepted_types:
                continue

            distance = cls.calculate_distance_km(
                donation.latitude,
                donation.longitude,
                ngo.latitude,
                ngo.longitude,
            )

            if distance > ngo.collection_radius:
                continue

            proximity_score = cls.calculate_proximity_score(
                distance,
                ngo.collection_radius,
            )

            capacity_fit_score = cls.calculate_capacity_fit_score(
                donation.servings,
                ngo.capacity,
            )

            total_score = (
                0.50 * urgency_score
                + 0.30 * proximity_score
                + 0.20 * capacity_fit_score
            )

            results.append(
                MatchResult(
                    organisation_id=ngo.organisation_id,
                    organisation_name=ngo.name,
                    city=ngo.city,
                    distance_km=round(distance, 2),
                    urgency_score=urgency_score,
                    proximity_score=proximity_score,
                    capacity_fit_score=capacity_fit_score,
                    total_score=round(total_score, 4),
                )
            )

        # Highest score first.
        return sorted(
            results,
            key=lambda result: result.total_score,
            reverse=True,
        )


matching_service = MatchingService()
