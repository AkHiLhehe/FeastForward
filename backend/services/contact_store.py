"""Private, expiring contact consent. Never place emails in public organisation documents."""
import os
import time
from threading import Lock

CONSENT_TTL_SECONDS = 7 * 24 * 60 * 60

class MemoryContacts:
    """Local demo/test adapter; not used by Lambda."""
    def __init__(self):
        self._data = {}
        self._lock = Lock()
    def get(self, donation_id, organisation_id):
        with self._lock:
            row = self._data.get((donation_id, organisation_id))
            return row.copy() if row and row["expires_at"] > int(time.time()) else None
    def put(self, donation_id, organisation_id, email):
        with self._lock:
            self._data[(donation_id, organisation_id)] = {
                "email": email, "expires_at": int(time.time()) + CONSENT_TTL_SECONDS}
    def delete(self, donation_id, organisation_id):
        with self._lock:
            self._data.pop((donation_id, organisation_id), None)

class DynamoContacts:
    @staticmethod
    def _table():
        import boto3
        return boto3.resource("dynamodb").Table(os.environ["CONTACTS_TABLE"])
    @staticmethod
    def _key(donation_id, organisation_id):
        return {"donation_id": donation_id, "organisation_id": organisation_id}
    def get(self, donation_id, organisation_id):
        row = self._table().get_item(Key=self._key(donation_id, organisation_id), ConsistentRead=True).get("Item")
        return row if row and int(row["expires_at"]) > int(time.time()) else None
    def put(self, donation_id, organisation_id, email):
        self._table().put_item(Item={**self._key(donation_id, organisation_id),
            "email": email, "expires_at": int(time.time()) + CONSENT_TTL_SECONDS})
    def delete(self, donation_id, organisation_id):
        self._table().delete_item(Key=self._key(donation_id, organisation_id))

contacts = DynamoContacts() if os.getenv("STORAGE_BACKEND") == "dynamodb" or os.getenv("AWS_LAMBDA_FUNCTION_NAME") else MemoryContacts()
