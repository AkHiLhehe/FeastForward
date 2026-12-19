"""FeastForward DynamoDB implementation of the existing LocalStore interface."""

from datetime import datetime, timezone
from threading import local
from typing import Optional

from botocore.exceptions import ClientError

from database.db import get_tables
from models.donation import Donation, DonationStatus
from models.organisation import Organisation, OrganisationRole
from services.matching import matching_service


def _now():
    return datetime.now(timezone.utc)


def _epoch_us(value):
    return int(value.timestamp() * 1_000_000)


class DynamoDBStore:
    def __init__(self, tables_factory=get_tables):
        self._tables_factory = tables_factory
        self._thread = local()

    def _tables(self):
        # Boto3 resource instances should not be shared between threads.
        if not hasattr(self._thread, "tables"):
            self._thread.tables = self._tables_factory()
        return self._thread.tables

    @property
    def organisations(self):
        return self._tables()[0]

    @property
    def donations(self):
        return self._tables()[1]

    @staticmethod
    def _get(table, key):
        return table.get_item(Key=key, ConsistentRead=True).get("Item")

    @staticmethod
    def _scan(table):
        # Small hackathon datasets only. Do not mistake Scan for indexed queries.
        kwargs = {"ConsistentRead": True}
        while True:
            page = table.scan(**kwargs)
            yield from page.get("Items", [])
            last_key = page.get("LastEvaluatedKey")
            if not last_key:
                break
            kwargs["ExclusiveStartKey"] = last_key

    def save_organisation(self, organisation: Organisation):
        self.organisations.put_item(Item={
            "organisation_id": str(organisation.organisation_id),
            "user_id": organisation.user_id,
            "role": organisation.role.value,
            "city": organisation.city,
            "document": organisation.model_dump_json(),
        })
        return organisation

    def get_organisation(self, organisation_id: str) -> Optional[Organisation]:
        row = self._get(self.organisations, {"organisation_id": str(organisation_id)})
        return Organisation.model_validate_json(row["document"]) if row else None

    def list_organisations(self, role: OrganisationRole) -> list[Organisation]:
        result = [
            Organisation.model_validate_json(row["document"])
            for row in self._scan(self.organisations)
            if row.get("role") == role.value
        ]
        return sorted(result, key=lambda org: (org.city, str(org.organisation_id)))

    @staticmethod
    def _donation_item(donation, revision=0):
        item = {
            "donation_id": str(donation.donation_id),
            "donor_id": str(donation.donor_id),
            "status": donation.status.value,
            "city": donation.city,
            "created_at": donation.created_at.isoformat(),
            "pickup_deadline": donation.pickup_deadline.isoformat(),
            "deadline_us": _epoch_us(donation.pickup_deadline),
            "distributed_servings": donation.distributed_servings,
            "revision": revision,
            "document": donation.model_dump_json(),
        }
        if donation.claimed_by is not None:
            item["claimed_by"] = str(donation.claimed_by)
        return item

    def save_donation(self, donation: Donation):
        # Creation only: prevent overwriting a successfully claimed listing.
        self.donations.put_item(
            Item=self._donation_item(donation),
            ConditionExpression="attribute_not_exists(donation_id)",
        )
        return donation

    def _get_donation_row(self, donation_id):
        return self._get(self.donations, {"donation_id": str(donation_id)})

    def get_donation(self, donation_id: str) -> Optional[Donation]:
        row = self._get_donation_row(donation_id)
        return Donation.model_validate_json(row["document"]) if row else None

    def _require_ngo(self, organisation_id):
        organisation = self.get_organisation(organisation_id)
        if organisation is None:
            raise LookupError("Organisation not found")
        if organisation.role != OrganisationRole.NGO:
            raise PermissionError("Only registered NGOs can perform this action")
        return organisation

    def _require_donation(self, donation_id):
        row = self._get_donation_row(donation_id)
        if row is None:
            raise LookupError("Donation not found")
        return row, Donation.model_validate_json(row["document"])

    def _transition(self, row, old, updated, enforce_deadline=False):
        # The status, assignee, and revision form a compare-and-swap guard.
        # The document and projected attributes change in one atomic write.
        names = {"#s": "status", "#r": "revision", "#doc": "document"}
        values = {
            ":old": old.status.value,
            ":old_r": row["revision"],
            ":new": updated.status.value,
            ":new_r": int(row["revision"]) + 1,
            ":doc": updated.model_dump_json(),
            ":ngo": str(updated.claimed_by),
            ":servings": updated.distributed_servings,
        }
        condition = "#s = :old AND #r = :old_r"
        if old.claimed_by is None:
            condition += " AND attribute_not_exists(claimed_by)"
        else:
            values[":old_ngo"] = str(old.claimed_by)
            condition += " AND claimed_by = :old_ngo"
        if enforce_deadline:
            condition += " AND deadline_us > :now"
            values[":now"] = _epoch_us(_now())
        try:
            self.donations.update_item(
                Key={"donation_id": str(old.donation_id)},
                UpdateExpression=(
                    "SET #s = :new, #r = :new_r, #doc = :doc, "
                    "claimed_by = :ngo, distributed_servings = :servings"
                ),
                ConditionExpression=condition,
                ExpressionAttributeNames=names,
                ExpressionAttributeValues=values,
            )
        except ClientError as error:
            if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return False
            raise
        return True

    def claim_donation(self, donation_id: str, organisation_id: str):
        organisation = self._require_ngo(organisation_id)
        row, donation = self._require_donation(donation_id)
        now = _now()
        if not matching_service.find_eligible_ngos(
            donation=donation, organisations=[organisation], now=now
        ):
            return None

        updated = donation.model_copy(update={
            "status": DonationStatus.CLAIMED,
            "claimed_by": organisation.organisation_id,
        })
        if not self._transition(row, donation, updated, enforce_deadline=True):
            return None
        return updated

    def update_donation_status(
        self, donation_id: str, organisation_id: str,
        new_status: DonationStatus, distributed_servings: Optional[int] = None
    ):
        organisation = self._require_ngo(organisation_id)
        row, donation = self._require_donation(donation_id)
        if donation.claimed_by != organisation.organisation_id:
            raise PermissionError("Only the assigned NGO can update this donation")

        updates = {"status": new_status}
        if new_status == DonationStatus.COLLECTED:
            if donation.status != DonationStatus.CLAIMED:
                raise ValueError("Only CLAIMED donations can be marked COLLECTED")
            if donation.pickup_deadline <= _now():
                raise ValueError("Pickup deadline has passed")
            if distributed_servings is not None:
                raise ValueError("Specify distributed servings only for DISTRIBUTED")
        elif new_status == DonationStatus.DISTRIBUTED:
            if donation.status != DonationStatus.COLLECTED:
                raise ValueError("Only COLLECTED donations can be marked DISTRIBUTED")
            if (distributed_servings is None or distributed_servings <= 0
                    or distributed_servings > donation.servings):
                raise ValueError("Distributed servings must be between 1 and donated servings")
            updates["distributed_servings"] = distributed_servings
        else:
            raise ValueError("Unsupported donation status transition")

        updated = donation.model_copy(update=updates)
        if not self._transition(
            row, donation, updated, enforce_deadline=new_status == DonationStatus.COLLECTED
        ):
            raise ValueError("Donation status changed or pickup deadline passed")
        return updated

    def list_donations(
        self, city: Optional[str] = None,
        status: Optional[DonationStatus] = None, limit: int = 50,
        donor_id: Optional[str] = None, unexpired_only: bool = False
    ) -> list[Donation]:
        now = _epoch_us(_now())
        result = []
        for row in self._scan(self.donations):
            if city and row.get("city") != city:
                continue
            if status and row.get("status") != status.value:
                continue
            if donor_id is not None and row.get("donor_id") != str(donor_id):
                continue
            if unexpired_only and row["deadline_us"] <= now:
                continue
            result.append(Donation.model_validate_json(row["document"]))
        return sorted(result, key=lambda d: d.created_at, reverse=True)[:limit]

    def list_pickups(self, organisation_id: str) -> list[Donation]:
        result = [
            Donation.model_validate_json(row["document"])
            for row in self._scan(self.donations)
            if row.get("claimed_by") == str(organisation_id)
        ]
        return sorted(result, key=lambda d: d.created_at, reverse=True)

    def get_impact_statistics(self) -> dict[str, int]:
        completed = servings = 0
        for row in self._scan(self.donations):
            if row.get("status") == DonationStatus.DISTRIBUTED.value:
                completed += 1
                servings += int(row.get("distributed_servings", 0))
        return {"completed_donations": completed, "distributed_servings": servings}
