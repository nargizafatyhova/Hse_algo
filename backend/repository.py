from pydantic import BaseModel, ConfigDict, PositiveInt, NonNegativeInt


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


class PolicyRepository:
    def minimum_images(self, verified: bool) -> int:
        return 0 if verified else 1
