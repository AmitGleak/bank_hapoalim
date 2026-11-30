-- Deposit operations schema. Runs once on first Postgres container start.

CREATE TABLE users (
    id         SERIAL PRIMARY KEY,
    username   TEXT NOT NULL UNIQUE,
    role       TEXT NOT NULL CHECK (role IN ('ops', 'banker', 'manager')),
    branch_id  TEXT NULL CHECK (branch_id IN ('NORTH', 'SOUTH')),
    -- bankers and managers act within one branch; ops is branch-less
    CHECK ((role = 'ops' AND branch_id IS NULL) OR (role <> 'ops' AND branch_id IS NOT NULL))
);

CREATE TABLE import_batches (
    id           UUID PRIMARY KEY,
    uploaded_by  INT NOT NULL REFERENCES users(id),
    filename     TEXT NOT NULL,
    total_rows   INT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE deposits (
    deposit_id      TEXT PRIMARY KEY CHECK (deposit_id <> ''),
    customer_id     TEXT NOT NULL CHECK (customer_id <> ''),
    branch_id       TEXT NOT NULL CHECK (branch_id IN ('NORTH', 'SOUTH')),
    currency        TEXT NOT NULL CHECK (currency IN ('ILS', 'USD')),
    amount          NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    received_date   DATE NOT NULL,
    status          TEXT NOT NULL DEFAULT 'PENDING'
                    CHECK (status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'REVIEW_REQUIRED', 'FAILED')),
    decision_reason TEXT NULL,
    policy_ref      TEXT NULL,
    batch_id        UUID NOT NULL REFERENCES import_batches(id),
    source_row      INT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_deposits_branch_status ON deposits (branch_id, status);
CREATE INDEX ix_deposits_batch ON deposits (batch_id);

CREATE TABLE import_row_results (
    batch_id    UUID NOT NULL REFERENCES import_batches(id),
    row_number  INT NOT NULL,
    deposit_id  TEXT NULL,
    outcome     TEXT NOT NULL CHECK (outcome IN ('ACCEPTED', 'DUPLICATE', 'CONFLICT', 'INVALID')),
    reason      TEXT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (batch_id, row_number)
);

CREATE TABLE processing_attempts (
    attempt_id    UUID PRIMARY KEY,
    deposit_id    TEXT NOT NULL REFERENCES deposits(deposit_id),
    batch_id      UUID NOT NULL REFERENCES import_batches(id),
    requested_by  INT NOT NULL REFERENCES users(id),
    kind          TEXT NOT NULL CHECK (kind IN ('PROCESS', 'RETRY')),
    status        TEXT NOT NULL DEFAULT 'QUEUED' CHECK (status IN ('QUEUED', 'RUNNING', 'DONE')),
    result        TEXT NULL,
    requested_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at   TIMESTAMPTZ NULL
);
-- At most one in-flight attempt per deposit: a double click cannot queue a second one.
CREATE UNIQUE INDEX ux_attempts_one_inflight
    ON processing_attempts (deposit_id) WHERE status IN ('QUEUED', 'RUNNING');

CREATE TABLE deposit_status_history (
    id           BIGSERIAL PRIMARY KEY,
    deposit_id   TEXT NOT NULL REFERENCES deposits(deposit_id),
    batch_id     UUID NOT NULL REFERENCES import_batches(id),
    attempt_id   UUID NULL REFERENCES processing_attempts(attempt_id),
    from_status  TEXT NULL,
    to_status    TEXT NOT NULL,
    reason       TEXT NULL,
    actor        TEXT NOT NULL,
    at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_history_deposit ON deposit_status_history (deposit_id, at);

-- Demo identities
INSERT INTO users (username, role, branch_id) VALUES
    ('ops',     'ops',     NULL),
    ('banker',  'banker',  'NORTH'),
    ('manager', 'manager', 'SOUTH');
