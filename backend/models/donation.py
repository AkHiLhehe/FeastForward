from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class FoodType(str, Enum):
    VEGETARIAN = "VEGETARIAN"
    NON_VEGETARIAN = "NON_VEGETARIAN"
    VEGAN = "VEGAN"
    OTHER = "OTHER"


class DonationStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    CLAIMED = "CLAIMED"
    COLLECTED = "COLLECTED"
    DISTRIBUTED = "DISTRIBUTED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class DonationBase(BaseModel):
    food_name: str = Field(..., min_length=2, max_length=100)
    food_type: FoodType
    servings: int = Field(..., gt=0)

    city: str = Field(..., min_length=2, max_length=100)
    address: str = Field(default="", max_length=300)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)

    prepared_at: datetime
    pickup_deadline: datetime
    storage_details: str = Field(..., min_length=3, max_length=500)

    @model_validator(mode="after")
    def validate_timestamps(self):
        prepared = self.prepared_at
        deadline = self.pickup_deadline
        if prepared.utcoffset() is None or deadline.utcoffset() is None:
            raise ValueError("Timestamps must include timezone information")
        if deadline <= prepared:
            raise ValueError("Pickup deadline must be after preparation time")
        return self


class DonationCreate(DonationBase):
    @model_validator(mode="after")
    def validate_creation_time(self):
        now = datetime.now(timezone.utc)
        if self.prepared_at > now:
            raise ValueError("Preparation time cannot be in the future")
        if self.pickup_deadline <= now:
            raise ValueError("Pickup deadline must be in the future")
        return self


class Donation(DonationBase):
    donation_id: UUID = Field(default_factory=uuid4)
    donor_id: UUID

    status: DonationStatus = DonationStatus.AVAILABLE
    claimed_by: Optional[UUID] = None

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    distributed_servings: int = Field(default=0, ge=0)
