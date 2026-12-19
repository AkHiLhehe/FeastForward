from db import get_tables
from uuid import uuid4

organisations, donations = get_tables()

test_id = str(uuid4())

try:
    organisations.put_item(
        Item={
            "organisation_id": test_id,
            "name": "Test Organisation",
            "role": "DONOR",
            "city": "Coimbatore"
        }
    )

    print("Write successful")

    response = organisations.get_item(
        Key={"organisation_id": test_id},
        ConsistentRead=True
    )

    assert response["Item"]["name"] == "Test Organisation"

    print("Read successful")
    print(response["Item"])

finally:
    organisations.delete_item(
        Key={"organisation_id": test_id}
    )

print("Test record deleted")