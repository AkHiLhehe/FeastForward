"""Add clearly labelled demo users, NGOs and donations to a dev database.

Keep demo data separate from real partner and donation records.
"""


from datetime import datetime, timedelta, timezone
from uuid import UUID

from models.organisation import Organisation, OrganisationRole
from database.store import store


def seed_organisations():

    now = datetime.now(timezone.utc)

    organisations = [

        # DONOR
        Organisation(
            organisation_id=UUID("11111111-1111-4111-8111-111111111111"),
            user_id="local-demo-donor-001",
            name="Winter Wedding Caterers",
            role=OrganisationRole.DONOR,
            city="Coimbatore",
            latitude=11.0168,
            longitude=76.9558
        ),

        # NGO 1
        Organisation(
            organisation_id=UUID("22222222-2222-4222-8222-222222222222"),
            user_id="local-demo-ngo-001",
            name="Community Food Foundation",
            role=OrganisationRole.NGO,
            city="Coimbatore",
            latitude=11.0250,
            longitude=76.9600,
            capacity=150,
            collection_radius=15,
            accepted_food_types=[
                "VEGETARIAN",
                "VEGAN"
            ],
            available_until=now + timedelta(hours=12)
        ),

        # NGO 2
        Organisation(
            organisation_id=UUID("33333333-3333-4333-8333-333333333333"),
            user_id="local-demo-ngo-002",
            name="Helping Hands Foundation",
            role=OrganisationRole.NGO,
            city="Coimbatore",
            latitude=11.0350,
            longitude=76.9700,
            capacity=100,
            collection_radius=10,
            accepted_food_types=[
                "VEGETARIAN",
                "NON_VEGETARIAN",
                "VEGAN"
            ],
            available_until=now + timedelta(hours=12)
        )
    ]

    for organisation in organisations:
        store.save_organisation(organisation)

        print(
            f"Seeded: {organisation.name} "
            f"({organisation.role.value})"
        )

    print("\nOrganisation seeding completed.")


if __name__ == "__main__":
    seed_organisations()

