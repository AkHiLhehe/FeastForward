
"""Donation lifecycle and persistence operations.

Implement DynamoDB access here. Claims must use a conditional update
so only one NGO can successfully claim a donation.
"""

from datetime import datetime, timezone

from models.organisation import OrganisationRole
from models.donation import (
    Donation,
    DonationCreate,
    DonationStatus
)
from database.store import store
from services.matching import matching_service


class DonationService:

    # ---------------- CREATE DONATION ----------------

    @staticmethod
    def create_donation(
        donor_id: str,
        donation_data: DonationCreate
    ) -> Donation:

        organisation = store.get_organisation(donor_id)

        if organisation is None:
            raise LookupError("Donor organisation not found")

        if organisation.role != OrganisationRole.DONOR:
            raise PermissionError(
                "Only registered donors can create donations"
            )

        donation = Donation(
            **donation_data.model_dump(),
            donor_id=organisation.organisation_id
        )

        return store.save_donation(donation)

    # ---------------- GET DONATION ----------------

    @staticmethod
    def get_donation(donation_id: str) -> Donation:

        donation = store.get_donation(donation_id)

        if donation is None:
            raise LookupError("Donation not found")

        return donation

    # ---------------- FIND MATCHING NGOS ----------------

    @staticmethod
    def find_matches(donation_id: str):

        # Retrieve the requested donation.
        donation = DonationService.get_donation(donation_id)

        # Retrieve registered NGOs from the database.
        ngos = store.list_organisations(
            role=OrganisationRole.NGO
        )

        # Filter and rank eligible NGOs.
        return matching_service.find_eligible_ngos(
            donation=donation,
            organisations=ngos,
            now=datetime.now(timezone.utc)
        )
    
    # ---------------- CLAIM DONATION ----------------

    @staticmethod
    def claim_donation(
        donation_id: str,
        organisation_id: str
    ) -> Donation | None:
        """
        Claim a donation on behalf of an NGO.

        Returns:
            Donation: Successfully claimed donation.
            None: Donation unavailable, expired, or NGO ineligible.

        Raises:
            LookupError: Donation or organisation not found.
            PermissionError: Claimant is not an NGO.
        """

        # Verify that the donation exists.
        DonationService.get_donation(donation_id)

        # Verify that the organisation exists.
        organisation = store.get_organisation(organisation_id)

        if organisation is None:
            raise LookupError("Organisation not found")

        # The store performs the eligibility checks and
        # atomic database update.
        return store.claim_donation(
            donation_id=donation_id,
            organisation_id=organisation_id
        )

    
    # ---------------- UPDATE DONATION STATUS ----------------

    @staticmethod
    def update_donation_status(
        donation_id: str,
        organisation_id: str,
        new_status: DonationStatus,
        distributed_servings: int | None = None
    ) -> Donation:
        """
        Update the collection or distribution status of a donation.

        Only the NGO assigned to the donation can perform these updates.
        The database layer validates the transition and performs
        the atomic update.
        """

        # 1. Verify that the donation exists.
        DonationService.get_donation(donation_id)

        # 2. Verify that the organisation exists.
        organisation = store.get_organisation(organisation_id)

        if organisation is None:
            raise LookupError("Organisation not found")

        # 3. Verify the organisation is an NGO.
        if organisation.role != OrganisationRole.NGO:
            raise PermissionError(
                "Only registered NGOs can update donation status"
            )

        # 4. Delegate transition validation and persistence
        # to the database layer.
        updated_donation = store.update_donation_status(
            donation_id=donation_id,
            organisation_id=organisation_id,
            new_status=new_status,
            distributed_servings=distributed_servings
        )

        return updated_donation
    # ---------------- NGO PICKUP HISTORY ----------------

    @staticmethod
    def list_ngo_pickups(
        organisation_id: str
    ) -> list[Donation]:

        organisation = store.get_organisation(organisation_id)

        if organisation is None:
            raise LookupError("Organisation not found")

        if organisation.role != OrganisationRole.NGO:
            raise PermissionError(
                "Only registered NGOs can access pickup history"
            )

        return store.list_pickups(
            organisation_id=str(organisation.organisation_id)
        )
    
    @staticmethod
    def get_impact_statistics() -> dict[str, int]:
        """Return platform-wide donation impact statistics."""
        return store.get_impact_statistics()

    # ---------------- LIST AVAILABLE DONATIONS ----------------

    @staticmethod
    def list_available_donations(
        city: str | None = None,
        limit: int = 50
    ) -> list[Donation]:

        if limit < 1 or limit > 100:
            raise ValueError("Limit must be between 1 and 100")

        donations = store.list_donations(
            city=city,
            status=DonationStatus.AVAILABLE,
            limit=100
        )

        now = datetime.now(timezone.utc)

        # Never expose expired donations as available.
        available = [
            donation
            for donation in donations
            if donation.pickup_deadline > now
        ]

        return available[:limit]

    # ---------------- DONOR HISTORY ----------------

    @staticmethod
    def list_donor_donations(
        donor_id: str
    ) -> list[Donation]:

        organisation = store.get_organisation(donor_id)

        if organisation is None:
            raise LookupError("Organisation not found")

        if organisation.role != OrganisationRole.DONOR:
            raise PermissionError(
                "Only donors can access donor history"
            )

        donations = store.list_donations(limit=100)

        return [
            donation
            for donation in donations
            if donation.donor_id == organisation.organisation_id
        ]


# Shared service instance
donation_service = DonationService()
