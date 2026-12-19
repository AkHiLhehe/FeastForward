"""Run explicitly against your deployed FeastForward tables; cleans up its own records."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from database.dynamodb_store import DynamoDBStore
from models.donation import Donation, DonationStatus
from models.organisation import Organisation, OrganisationRole


def main():
    store = DynamoDBStore()
    now = datetime.now(timezone.utc)
    city = f"Test-{uuid4().hex[:12]}"
    shared = dict(city=city, latitude=11.0168, longitude=76.9558)
    donor = Organisation(
        name="Test donor", user_id=f"test-{uuid4()}",
        role=OrganisationRole.DONOR, **shared
    )
    ngos = [
        Organisation(
            name=f"Test NGO {i}", user_id=f"test-{uuid4()}",
            role=OrganisationRole.NGO, capacity=100, collection_radius=10,
            accepted_food_types=["VEGETARIAN"], **shared
        )
        for i in (1, 2)
    ]
    donation = Donation(
        food_name="Test food", food_type="VEGETARIAN", servings=50,
        donor_id=donor.organisation_id,
        prepared_at=now-timedelta(minutes=5),
        pickup_deadline=now+timedelta(hours=1),
        storage_details="Synthetic test listing", **shared
    )
    organisations_saved = []
    donation_saved = False
    try:
        for org in [donor, *ngos]:
            store.save_organisation(org)
            organisations_saved.append(str(org.organisation_id))
        store.save_donation(donation)
        donation_saved = True
        did = str(donation.donation_id)
        assert store.get_donation(did) == donation
        assert len(store.list_donations(city=city, unexpired_only=True)) == 1
        assert store.list_donations(donor_id=str(donor.organisation_id))[0] == donation
        print("PASS: persistent donation and filtered listing")

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(
                lambda org: store.claim_donation(did, str(org.organisation_id)),
                ngos,
            ))
        winners = [item for item in results if item is not None]
        assert len(winners) == 1, results
        winner = str(winners[0].claimed_by)
        loser = next(str(org.organisation_id) for org in ngos
                     if str(org.organisation_id) != winner)
        print("PASS: exactly one of two claims succeeded")

        try:
            store.update_donation_status(did, loser, DonationStatus.COLLECTED)
        except PermissionError:
            print("PASS: competing NGO cannot collect")
        else:
            raise AssertionError("Unauthorised pickup allowed")

        store.update_donation_status(did, winner, DonationStatus.COLLECTED)
        store.update_donation_status(did, winner, DonationStatus.DISTRIBUTED, 45)
        stored = store.get_donation(did)
        assert stored.status == DonationStatus.DISTRIBUTED
        assert stored.distributed_servings == 45
        assert any(str(item.donation_id) == did for item in store.list_pickups(winner))
        try:
            store.update_donation_status(did, winner, DonationStatus.DISTRIBUTED, 45)
        except ValueError:
            print("PASS: duplicate distribution blocked")
        else:
            raise AssertionError("Duplicate distribution allowed")
        print("PASS: collection and distribution persisted")
    finally:
        if donation_saved:
            store.donations.delete_item(Key={"donation_id": str(donation.donation_id)})
        for oid in organisations_saved:
            store.organisations.delete_item(Key={"organisation_id": oid})
        print("Synthetic test records deleted")


if __name__ == "__main__":
    main()
