BEGIN;
CREATE TABLE IF NOT EXISTS video_exports (
 id uuid PRIMARY KEY,
 project_id uuid NOT NULL,
 owner_id uuid NOT NULL,
 clip_ids uuid[] NOT NULL CHECK (cardinality(clip_ids) BETWEEN 1 AND 24),
 aspect_ratio text NOT NULL CHECK (aspect_ratio IN ('16:9','9:16')),
 status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','completed','failed')),
 worker_id uuid,
 error text,
 created_at timestamptz NOT NULL DEFAULT now(),
 started_at timestamptz,
 finished_at timestamptz,
 FOREIGN KEY (project_id,owner_id) REFERENCES projects(id,owner_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS video_exports_queue_idx ON video_exports(status,created_at,id);
CREATE INDEX IF NOT EXISTS video_exports_owner_idx ON video_exports(owner_id,project_id,created_at);
COMMIT;
