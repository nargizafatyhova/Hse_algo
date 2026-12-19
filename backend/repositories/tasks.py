from uuid import uuid4

import settings
from models.ads import Event
from observability.tracing import request_id, trace_id


class MissingRecord(LookupError):
    pass


class Tasks:
    def __init__(self, conn):
        self.conn = conn

    async def enqueue(self, item_id: int) -> Event:
        async with self.conn.transaction():
            # Serialize submissions for the same ad, including the order of commits.
            if not await self.conn.fetchval(
                "SELECT id FROM advertisements WHERE id=$1 AND NOT is_closed FOR UPDATE",
                item_id,
            ):
                raise MissingRecord("Item not found")
            row = await self.conn.fetchrow(
                "INSERT INTO moderation_results(item_id) VALUES ($1) RETURNING id,created_at",
                item_id,
            )
            event = Event(
                event_id=uuid4(),
                task_id=row["id"],
                item_id=item_id,
                created_at=row["created_at"],
            )
            await self.conn.execute(
                "INSERT INTO outbox(event_id,topic,key,payload,trace_id) VALUES($1,$2,$3,$4::jsonb,$5)",
                event.event_id,
                settings.TOPIC,
                str(item_id),
                event.model_dump_json(),
                request_id(None if trace_id.get() == "-" else trace_id.get()),
            )
            return event

    async def get(self, task_id: int):
        row = await self.conn.fetchrow(
            """SELECT id AS task_id,status,is_violation,error_message
              FROM moderation_results WHERE id=$1""",
            task_id,
        )
        if not row:
            raise MissingRecord("Task not found")
        return dict(row)

    async def delete_for_item(self, item_id: int):
        rows = await self.conn.fetch(
            "DELETE FROM moderation_results WHERE item_id=$1 RETURNING id", item_id
        )
        return [row["id"] for row in rows]

    async def pending(self, event: Event):
        return await self.conn.fetchval(
            """SELECT EXISTS(SELECT FROM moderation_results
                WHERE id=$1 AND status='pending' AND (item_id=$2 OR item_id IS NULL))
               AND NOT EXISTS(SELECT FROM processed_events WHERE event_id=$3)""",
            event.task_id,
            event.item_id,
            event.event_id,
        )

    async def finish(self, event: Event, result=None, error=None):
        async with self.conn.transaction():
            inserted = await self.conn.fetchval(
                """INSERT INTO processed_events(event_id)
                VALUES($1) ON CONFLICT DO NOTHING RETURNING event_id""",
                event.event_id,
            )
            if not inserted:
                return False
            changed = await self.conn.fetchval(
                """UPDATE moderation_results
                SET status=$1,is_violation=$2,error_message=$3,processed_at=clock_timestamp()
                WHERE id=$4 AND status='pending' AND (item_id=$5 OR item_id IS NULL)
                RETURNING id""",
                "failed" if error is not None else "completed",
                result,
                error,
                event.task_id,
                event.item_id,
            )
            return changed is not None


class Outbox:
    def __init__(self, conn):
        self.conn = conn

    async def next_message(self):
        # SKIP LOCKED alone would let a second relay overtake an earlier event on the same key.
        return await self.conn.fetchrow("""SELECT event_id,topic,key,payload,trace_id FROM outbox o
            WHERE published_at IS NULL AND NOT EXISTS (
                SELECT FROM outbox prev WHERE prev.key=o.key AND prev.published_at IS NULL
                  AND prev.sequence_no < o.sequence_no)
            ORDER BY sequence_no LIMIT 1 FOR UPDATE SKIP LOCKED""")

    async def mark_published(self, event_id):
        await self.conn.execute(
            "UPDATE outbox SET published_at=now() WHERE event_id=$1", event_id
        )
