BEGIN;
CREATE TABLE IF NOT EXISTS generation_jobs (
 id uuid PRIMARY KEY,
 project_id uuid NOT NULL,
 owner_id uuid NOT NULL,
 screenplay_revision integer NOT NULL CHECK (screenplay_revision > 0),
 snapshot jsonb NOT NULL,
 status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','succeeded','failed','cancelled')),
 total_shots integer NOT NULL CHECK (total_shots BETWEEN 1 AND 7200),
 completed_shots integer NOT NULL DEFAULT 0 CHECK (completed_shots >= 0 AND completed_shots <= total_shots),
 cancel_requested boolean NOT NULL DEFAULT false,
 attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
 lease_until timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (project_id, owner_id) REFERENCES projects(id, owner_id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS generation_one_active ON generation_jobs(project_id) WHERE status IN ('queued','running');
CREATE INDEX IF NOT EXISTS generation_queue_idx ON generation_jobs(created_at) WHERE status='queued';
COMMIT;
