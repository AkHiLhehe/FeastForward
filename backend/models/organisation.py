from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, model_validator


class OrganisationRole(str, Enum):
    DONOR = "DONOR"
    NGO = "NGO"


class OrganisationCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    role: OrganisationRole
    city: str = Field(..., min_length=2, max_length=100)
    address: str = Field(default="", max_length=300)

    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)

    # NGO-specific fields
    capacity: Optional[int] = Field(default=None, ge=1)
    collection_radius: Optional[float] = Field(default=None, gt=0)
    accepted_food_types: list[str] = Field(default_factory=list)
    available_until: Optional[datetime] = None
    winter_relief: bool = False

    @model_validator(mode="after")
    def validate_ngo_details(self):
        if self.available_until is not None and self.available_until.utcoffset() is None:
            raise ValueError("Availability must include timezone information")

        if self.role != OrganisationRole.NGO and self.winter_relief:
            raise ValueError("Winter relief participation is for NGOs only")

        if self.role == OrganisationRole.NGO:
            if self.capacity is None:
                raise ValueError("NGO capacity is required")

            if self.collection_radius is None:
                raise ValueError("NGO collection radius is required")

            if not self.accepted_food_types:
                raise ValueError("NGO must specify accepted food types")

        return self


class Organisation(OrganisationCreate):
    organisation_id: UUID = Field(default_factory=uuid4)
    user_id: str
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
