BEGIN;
CREATE TABLE IF NOT EXISTS render_usage (
    job_id uuid NOT NULL REFERENCES generation_jobs(id) ON DELETE CASCADE,
    job_attempt integer NOT NULL CHECK (job_attempt > 0),
    shot_number integer NOT NULL CHECK (shot_number > 0),
    render_attempt integer NOT NULL CHECK (render_attempt BETWEEN 1 AND 3),
    elapsed_ms bigint NOT NULL CHECK (elapsed_ms >= 0),
    succeeded boolean NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, job_attempt, shot_number, render_attempt)
);
COMMIT;
