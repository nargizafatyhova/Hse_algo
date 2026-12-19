from pydantic import BaseModel, ConfigDict, NonNegativeInt, PositiveInt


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


class Users:
    def __init__(self, conn):
        self.conn = conn

    async def create(
        self,
        first_name: str,
        last_name: str,
        is_verified: bool,
        violations_qty: int = 0,
    ) -> int:
        return await self.conn.fetchval(
            """INSERT INTO users(first_name,last_name,is_verified,violations_qty)
        VALUES ($1,$2,$3,$4) RETURNING id""",
            first_name,
            last_name,
            is_verified,
            violations_qty,
        )


class Items:
    def __init__(self, conn):
        self.conn = conn

    async def create(
        self,
        seller_id: int,
        name: str,
        description: str,
        category: int,
        images_qty: int,
    ) -> int:
        return await self.conn.fetchval(
            """INSERT INTO items(seller_id,name,description,category,images_qty)
        VALUES ($1,$2,$3,$4,$5) RETURNING id""",
            seller_id,
            name,
            description,
            category,
            images_qty,
        )

    async def get(self, item_id: int) -> Ad | None:
        row = await self.conn.fetchrow(
            """SELECT i.id AS item_id,i.seller_id,u.is_verified AS is_verified_seller,
        i.name,i.description,i.category,i.images_qty FROM items i JOIN users u ON u.id=i.seller_id
        WHERE i.id=$1""",
            item_id,
        )
        return Ad(**row) if row else None
