BEGIN;
CREATE TABLE IF NOT EXISTS screenplays (
 project_id uuid PRIMARY KEY,
 owner_id uuid NOT NULL,
 document jsonb NOT NULL,
 revision integer NOT NULL DEFAULT 1 CHECK (revision > 0),
 updated_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (project_id, owner_id) REFERENCES projects(id, owner_id) ON DELETE CASCADE
);
COMMIT;
