"""Populate a dedicated range for k6, leaving all existing records intact."""

import asyncio

from clients.postgres import database_pool

FIRST = 1_000_001
COUNT = 1000


async def seed(conn):
    async with conn.transaction():
        await conn.execute(
            """INSERT INTO users(id,first_name,last_name,is_verified)
            OVERRIDING SYSTEM VALUE VALUES ($1,'Demo','k6',false)
            ON CONFLICT (id) DO NOTHING""",
            FIRST,
        )
        seller = await conn.fetchval(
            """SELECT id FROM users
             WHERE id=$1 AND first_name='Demo' AND last_name='k6' AND NOT is_verified""",
            FIRST,
        )
        if seller is None:
            raise ValueError(
                "Seed user ID is already in use. Use an isolated database."
            )
        await conn.execute(
            """INSERT INTO advertisements(id,seller_id,name,description,category,images_qty)
            OVERRIDING SYSTEM VALUE
            SELECT n,$1,'Demo '||n,'Load test',1,n%3
            FROM generate_series($1::bigint,$2::bigint) n ON CONFLICT(id) DO NOTHING""",
            FIRST,
            FIRST + COUNT - 1,
        )
        rows = await conn.fetchval(
            """SELECT count(*) FROM advertisements
            WHERE id BETWEEN $1 AND $2 AND name='Demo '||id AND seller_id=$1 AND NOT is_closed""",
            FIRST,
            FIRST + COUNT - 1,
        )
        if rows != COUNT:
            raise ValueError(
                "Seed range conflicts with existing ads. Use an isolated database."
            )
    return rows


async def main():
    async with database_pool() as acquire, acquire() as conn:
        print("Ready for k6:", await seed(conn), "ads")


if __name__ == "__main__":
    asyncio.run(main())
