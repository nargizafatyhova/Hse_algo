from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveInt,
)


class Ad(BaseModel):
    model_config = ConfigDict(
        strict=True, extra="forbid", str_strip_whitespace=True, str_min_length=1
    )
    seller_id: PositiveInt
    is_verified_seller: bool
    item_id: PositiveInt
    name: str
    description: str
    category: NonNegativeInt
    images_qty: NonNegativeInt


class Lookup(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    item_id: int = Field(gt=0, lt=2**63)


class Event(Lookup):
    event_id: UUID
    task_id: int = Field(gt=0, lt=2**63)
    created_at: AwareDatetime
