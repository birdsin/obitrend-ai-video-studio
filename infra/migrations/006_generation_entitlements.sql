BEGIN;
CREATE TABLE IF NOT EXISTS studio_generation_grants (
    payment_id uuid PRIMARY KEY REFERENCES studio_payment_records(id) ON DELETE RESTRICT,
    granted_seconds bigint NOT NULL CHECK (granted_seconds > 0),
    remaining_seconds bigint NOT NULL CHECK (remaining_seconds >= 0 AND remaining_seconds <= granted_seconds),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS studio_generation_debits (
    job_id uuid NOT NULL REFERENCES generation_jobs(id) ON DELETE RESTRICT,
    payment_id uuid NOT NULL REFERENCES studio_generation_grants(payment_id) ON DELETE RESTRICT,
    reserved_seconds bigint NOT NULL CHECK (reserved_seconds > 0),
    released_seconds bigint NOT NULL DEFAULT 0 CHECK (released_seconds >= 0 AND released_seconds <= reserved_seconds),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, payment_id)
);
COMMIT;
