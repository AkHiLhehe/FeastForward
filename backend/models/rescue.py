
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field


class RescueMode(str, Enum):
    RECOMMENDATION_ONLY = "recommendation_only"


class ExclusionReason(str, Enum):
    CATEGORY_NOT_ACCEPTED = "category_not_accepted"
    MISSING_LOCATION = "missing_location"
    INVALID_CAPACITY = "invalid_capacity"
    OUTSIDE_RADIUS = "outside_radius"
    INSUFFICIENT_TIME = "insufficient_time"
    NO_AVAILABILITY = "no_availability"


class RescueAllocation(BaseModel):
    ngo_id: str
    ngo_name: str
    servings: int = Field(ge=0)
    distance_km: float = Field(ge=0)
    eta_minutes: int = Field(ge=0)
    remaining_capacity: int = Field(ge=0)
    winter_relief: bool = False


class RescueExclusion(BaseModel):
    ngo_id: str
    ngo_name: str
    reason: ExclusionReason


class RescuePlanResponse(BaseModel):
    mode: RescueMode = RescueMode.RECOMMENDATION_ONLY
    donation_id: str
    servings: int = Field(ge=0)
    whole_batch_eligible: int = Field(ge=0)
    covered: int = Field(ge=0)
    unallocated: int = Field(ge=0)
    allocations: list[RescueAllocation]
    exclusions: list[RescueExclusion]
    generated_at: datetime
    data_complete: bool
    assumptions: list[str]


class RescueDonationOverview(BaseModel):
    donation_id: str
    food_name: str
    category: str
    servings: int = Field(ge=0)
    deadline: datetime
    whole_batch_eligible: int = Field(ge=0)
    covered: int = Field(ge=0)
    unallocated: int = Field(ge=0)
    reason: str | None = None


class RescueOverviewResponse(BaseModel):
    mode: RescueMode = RescueMode.RECOMMENDATION_ONLY
    donations: list[RescueDonationOverview]
    generated_at: datetime
    data_complete: bool
    truncated: bool = False
    assumptions: list[str]
