ALTER TABLE items RENAME TO advertisements;

CREATE TABLE moderation_results (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    item_id bigint REFERENCES advertisements(id) ON DELETE SET NULL,
    status text NOT NULL DEFAULT 'pending',
    is_violation boolean,
    error_message text,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    processed_at timestamptz,
    CHECK (
        (status = 'pending' AND is_violation IS NULL AND error_message IS NULL AND processed_at IS NULL)
        OR (status = 'completed' AND is_violation IS NOT NULL AND error_message IS NULL AND processed_at IS NOT NULL)
        OR (status = 'failed' AND is_violation IS NULL AND error_message IS NOT NULL AND processed_at IS NOT NULL)
    )
);
CREATE INDEX moderation_by_item ON moderation_results(item_id);
CREATE INDEX pending_tasks ON moderation_results(created_at) WHERE status='pending';
CREATE INDEX failed_tasks ON moderation_results(processed_at) WHERE status='failed';

CREATE TABLE outbox (
    sequence_no bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id uuid NOT NULL UNIQUE,
    topic text NOT NULL,
    key text NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    published_at timestamptz
);
CREATE INDEX outbox_unsent ON outbox(sequence_no) WHERE published_at IS NULL;
CREATE INDEX outbox_unsent_key ON outbox(key, sequence_no) WHERE published_at IS NULL;

CREATE TABLE processed_events (
    event_id uuid PRIMARY KEY,
    processed_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX processed_by_time ON processed_events(processed_at);
