-- One aggregate heartbeat; no email or provider identifiers.
CREATE TABLE poller_state (
    id smallint PRIMARY KEY CHECK (id = 1),
    last_success timestamptz NOT NULL
);
ALTER TABLE poller_state ENABLE ROW LEVEL SECURITY;
