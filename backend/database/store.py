import json
import sqlite3
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from models.organisation import Organisation, OrganisationRole
from models.donation import Donation, DonationStatus
from services.matching import matching_service


# Local database location
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "feastforward.db"


class LocalStore:

    def __init__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.initialize_database()

    def get_connection(self):
        connection = sqlite3.connect(DB_PATH, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize_database(self):
        with self.get_connection() as conn:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS organisations (
                    organisation_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    city TEXT NOT NULL,
                    document TEXT NOT NULL
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS donations (
                    donation_id TEXT PRIMARY KEY,
                    donor_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    city TEXT NOT NULL,
                    pickup_deadline TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    document TEXT NOT NULL
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_organisations_role
                ON organisations(role)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_donations_city_status
                ON donations(city, status)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_donations_donor
                ON donations(donor_id, created_at)
            """)

    # ---------------- ORGANISATIONS ----------------

    def save_organisation(self, organisation: Organisation):
        data = organisation.model_dump(mode="json")

        with self.get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO organisations
                (organisation_id, user_id, role, city, document)
                VALUES (?, ?, ?, ?, ?)
            """, (
                str(organisation.organisation_id),
                organisation.user_id,
                organisation.role.value,
                organisation.city,
                json.dumps(data)
            ))

        return organisation

    def get_organisation(
        self, organisation_id: str
    ) -> Optional[Organisation]:

        with self.get_connection() as conn:
            row = conn.execute("""
                SELECT document FROM organisations
                WHERE organisation_id = ?
            """, (organisation_id,)).fetchone()

        if row is None:
            return None

        return Organisation.model_validate(
            json.loads(row["document"])
        )

    def list_organisations(
        self,
        role: OrganisationRole
    ) -> list[Organisation]:

        with self.get_connection() as conn:
            rows = conn.execute("""
                SELECT document FROM organisations
                WHERE role = ?
                ORDER BY city, organisation_id
            """, (role.value,)).fetchall()

        return [
            Organisation.model_validate(json.loads(row["document"]))
            for row in rows
        ]

    # ---------------- DONATIONS ----------------

    def save_donation(self, donation: Donation):
        data = donation.model_dump(mode="json")

        with self.get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO donations
                (donation_id, donor_id, status, city,
                 pickup_deadline, created_at, document)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                str(donation.donation_id),
                str(donation.donor_id),
                donation.status.value,
                donation.city,
                donation.pickup_deadline.isoformat(),
                donation.created_at.isoformat(),
                json.dumps(data)
            ))

        return donation

    def get_donation(
        self, donation_id: str
    ) -> Optional[Donation]:

        with self.get_connection() as conn:
            row = conn.execute("""
                SELECT document FROM donations
                WHERE donation_id = ?
            """, (donation_id,)).fetchone()

        if row is None:
            return None

        return Donation.model_validate(
            json.loads(row["document"])
        )

    # ---------------- ATOMIC DONATION CLAIM ----------------

    def claim_donation(
        self,
        donation_id: str,
        organisation_id: str
    ) -> Optional[Donation]:
        """
        Atomically claim an available donation.

        Returns:
            Donation: If the claim succeeds.
            None: If the donation is unavailable, expired,
                  or the NGO is ineligible.

        Raises:
            LookupError: If the donation or organisation does not exist.
            PermissionError: If the claimant is not an NGO.
        """

        with self.get_connection() as conn:

            # Lock the database for this write transaction.
            # Competing claim requests must wait.
            conn.execute("BEGIN IMMEDIATE")

            # 1. Retrieve and validate the claimant.
            organisation_row = conn.execute("""
                SELECT document FROM organisations
                WHERE organisation_id = ?
            """, (organisation_id,)).fetchone()

            if organisation_row is None:
                raise LookupError("Organisation not found")

            organisation = Organisation.model_validate(
                json.loads(organisation_row["document"])
            )

            if organisation.role != OrganisationRole.NGO:
                raise PermissionError(
                    "Only registered NGOs can claim donations"
                )

            # 2. Read the latest donation state inside the transaction.
            donation_row = conn.execute("""
                SELECT document FROM donations
                WHERE donation_id = ?
            """, (donation_id,)).fetchone()

            if donation_row is None:
                raise LookupError("Donation not found")

            # 2. Read the raw donation record.
            donation_data = json.loads(donation_row["document"])

            now = datetime.now(timezone.utc)

            # Check expiry BEFORE Pydantic validation.
            # Expired records cannot be claimed.
            pickup_deadline = datetime.fromisoformat(
                donation_data["pickup_deadline"]
            )

            if pickup_deadline <= now:
                return None

            # Now validate the donation object.
            donation = Donation.model_validate(donation_data)

            # Check whether another NGO has already claimed it.
            if donation.status != DonationStatus.AVAILABLE:
                return None

            now = datetime.now(timezone.utc)

            if donation.pickup_deadline <= now:
                return None

            # 4. Revalidate NGO eligibility at claim time.
            # Reuse the same rules as the matching endpoint.
            eligible_ngos = matching_service.find_eligible_ngos(
                donation=donation,
                organisations=[organisation],
                now=now
            )

            if not eligible_ngos:
                return None

            # 5. Prepare the claimed donation.
            claimed_donation = donation.model_copy(
                update={
                    "status": DonationStatus.CLAIMED,
                    "claimed_by": organisation.organisation_id
                }
            )

            updated_document = json.dumps(
                claimed_donation.model_dump(mode="json")
            )

            # 6. Update only if the donation is still unclaimed.
            cursor = conn.execute("""
                UPDATE donations
                SET status = ?, document = ?
                WHERE donation_id = ?
                AND status = ?
                AND (document IS NOT NULL)
            """, (
                DonationStatus.CLAIMED.value,
                updated_document,
                donation_id,
                DonationStatus.AVAILABLE.value
            ))

            if cursor.rowcount != 1:
                return None

            return claimed_donation
    
    # ---------------- DONATION STATUS TRANSITIONS ----------------

    def update_donation_status(
        self,
        donation_id: str,
        organisation_id: str,
        new_status: DonationStatus,
        distributed_servings: Optional[int] = None
    ) -> Optional[Donation]:
        """
        Update a claimed donation's status.

        Supports:
            CLAIMED -> COLLECTED
            COLLECTED -> DISTRIBUTED

        Returns:
            Updated Donation if successful.

        Raises:
            LookupError: Donation or organisation does not exist.
            PermissionError: Organisation is not an NGO or
                             is not the assigned NGO.
            ValueError: Requested transition or serving count is invalid.
        """

        with self.get_connection() as conn:

            # Serialise competing status updates.
            conn.execute("BEGIN IMMEDIATE")

            # 1. Verify the organisation.
            organisation_row = conn.execute("""
                SELECT document FROM organisations
                WHERE organisation_id = ?
            """, (organisation_id,)).fetchone()

            if organisation_row is None:
                raise LookupError("Organisation not found")

            organisation = Organisation.model_validate(
                json.loads(organisation_row["document"])
            )

            if organisation.role != OrganisationRole.NGO:
                raise PermissionError(
                    "Only NGOs can update collection and distribution status"
                )

            # 2. Retrieve the latest donation.
            donation_row = conn.execute("""
                SELECT document FROM donations
                WHERE donation_id = ?
            """, (donation_id,)).fetchone()

            if donation_row is None:
                raise LookupError("Donation not found")

            donation_data = json.loads(donation_row["document"])
            donation = Donation.model_validate(donation_data)

            # 3. Verify that this NGO claimed the donation.
            if str(donation.claimed_by) != str(organisation.organisation_id):
                raise PermissionError(
                    "Only the NGO assigned to this donation can update it"
                )

            # 4. Validate the requested state transition.
            if new_status == DonationStatus.COLLECTED:

                if donation.pickup_deadline <= datetime.now(timezone.utc):
                    raise ValueError("Pickup deadline has passed")

                if donation.status != DonationStatus.CLAIMED:
                    raise ValueError(
                        "Only CLAIMED donations can be marked COLLECTED"
                    )

                if distributed_servings is not None:
                    raise ValueError(
                        "Distributed servings should only be supplied "
                        "when marking a donation DISTRIBUTED"
                    )

            elif new_status == DonationStatus.DISTRIBUTED:

                if donation.status != DonationStatus.COLLECTED:
                    raise ValueError(
                        "Only COLLECTED donations can be marked DISTRIBUTED"
                    )

                if distributed_servings is None:
                    raise ValueError(
                        "Distributed servings must be provided"
                    )

                if distributed_servings <= 0:
                    raise ValueError(
                        "Distributed servings must be greater than zero"
                    )

                if distributed_servings > donation.servings:
                    raise ValueError(
                        "Distributed servings cannot exceed donated servings"
                    )

            else:
                raise ValueError(
                    "Unsupported donation status transition"
                )

            # 5. Prepare the updated donation.
            updates = {"status": new_status}

            if new_status == DonationStatus.DISTRIBUTED:
                updates["distributed_servings"] = distributed_servings

            updated_donation = donation.model_copy(update=updates)

            updated_document = json.dumps(
                updated_donation.model_dump(mode="json")
            )

            # 6. Update only if the previous status is still unchanged.
            cursor = conn.execute("""
                UPDATE donations
                SET status = ?, document = ?
                WHERE donation_id = ?
                AND status = ?
            """, (
                new_status.value,
                updated_document,
                donation_id,
                donation.status.value
            ))

            if cursor.rowcount != 1:
                raise ValueError(
                    "Donation status changed before the update completed"
                )

            return updated_donation

    # ---------------- NGO PICKUP HISTORY ----------------

    def list_pickups(
        self,
        organisation_id: str
    ) -> list[Donation]:

        with self.get_connection() as conn:
            rows = conn.execute("""
                SELECT document
                FROM donations
                WHERE json_extract(document, '$.claimed_by') = ?
                ORDER BY created_at DESC
            """, (str(organisation_id),)).fetchall()

        return [
            Donation.model_validate(json.loads(row["document"]))
            for row in rows
        ]
    
    # ---------------- DASHBOARD STATISTICS ----------------

    def get_impact_statistics(self) -> dict[str, int]:
        """
        Calculate platform-wide impact statistics.

        Only DISTRIBUTED donations count as completed.
        Distributed servings represent the actual servings
        reported by NGOs, not the original donated quantity.
        """

        with self.get_connection() as conn:
            row = conn.execute("""
                SELECT
                    COUNT(*) AS completed_donations,
                    COALESCE(
                        SUM(
                            json_extract(
                                document,
                                '$.distributed_servings'
                            )
                        ),
                        0
                    ) AS distributed_servings
                FROM donations
                WHERE status = ?
            """, (DonationStatus.DISTRIBUTED.value,)).fetchone()

        return {
            "completed_donations": int(row["completed_donations"]),
            "distributed_servings": int(row["distributed_servings"])
        }

    # ---------------- LIST DONATIONS ----------------

    def list_donations(
        self,
        city: Optional[str] = None,
        status: Optional[DonationStatus] = None,
        limit: int = 50,
        donor_id: Optional[str] = None,
        unexpired_only: bool = False
    ) -> list[Donation]:

        query = "SELECT document FROM donations WHERE 1=1"
        params = []

        if city:
            query += " AND city = ?"
            params.append(city)

        if status:
            query += " AND status = ?"
            params.append(status.value)

        if donor_id is not None:
            query += " AND donor_id = ?"
            params.append(donor_id)

        if unexpired_only:
            # julianday supports old records with different UTC offsets.
            query += " AND julianday(pickup_deadline) > julianday(?)"
            params.append(datetime.now(timezone.utc).isoformat())

        query += " ORDER BY julianday(created_at) DESC LIMIT ?"
        params.append(limit)

        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()

        return [
            Donation.model_validate(json.loads(row["document"]))
            for row in rows
        ]


# Shared local database instance
if os.getenv("STORAGE_BACKEND", "sqlite") == "dynamodb":
    from database.dynamodb_store import DynamoDBStore

    store = DynamoDBStore()
else:
    store = LocalStore()