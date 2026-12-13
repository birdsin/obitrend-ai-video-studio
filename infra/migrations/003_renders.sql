BEGIN;
CREATE TABLE IF NOT EXISTS render_workers (
  id uuid PRIMARY KEY,
  model_id text NOT NULL,
  last_seen timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS render_jobs (
  id uuid PRIMARY KEY,
  project_id uuid NOT NULL,
  owner_id uuid NOT NULL,
  model_id text NOT NULL,
  prompt text NOT NULL CHECK (length(prompt) BETWEEN 1 AND 12000),
  image_asset_id uuid,
  aspect_ratio text NOT NULL CHECK (aspect_ratio IN ('16:9','9:16')),
  duration_seconds integer NOT NULL CHECK (duration_seconds = 5),
  request_id uuid NOT NULL,
  status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','completed','failed')),
  worker_id uuid,
  error text,
  created_at timestamptz NOT NULL DEFAULT now(),
  started_at timestamptz,
  finished_at timestamptz,
  UNIQUE (owner_id, request_id),
  FOREIGN KEY (project_id, owner_id) REFERENCES projects(id, owner_id) ON DELETE CASCADE,
  FOREIGN KEY (image_asset_id, project_id, owner_id) REFERENCES media_assets(id, project_id, owner_id)
);
CREATE INDEX IF NOT EXISTS render_jobs_queue_idx ON render_jobs(model_id, status, created_at, id);
CREATE INDEX IF NOT EXISTS render_jobs_owner_idx ON render_jobs(owner_id, status);
CREATE INDEX IF NOT EXISTS render_jobs_project_idx ON render_jobs(project_id, owner_id, created_at);
COMMIT;
