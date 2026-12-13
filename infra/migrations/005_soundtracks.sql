BEGIN;
CREATE TABLE IF NOT EXISTS soundtracks (
 id uuid PRIMARY KEY,
 project_id uuid NOT NULL,
 owner_id uuid NOT NULL,
 name text NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
 duration_ms integer NOT NULL CHECK (duration_ms BETWEEN 1 AND 60000),
 size_bytes integer NOT NULL CHECK (size_bytes BETWEEN 45 AND 8388608),
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (project_id,owner_id) REFERENCES projects(id,owner_id) ON DELETE CASCADE,
 UNIQUE (id,project_id,owner_id)
);
CREATE INDEX IF NOT EXISTS soundtracks_project_idx ON soundtracks(project_id,owner_id,created_at);
ALTER TABLE video_exports ADD COLUMN IF NOT EXISTS soundtrack_id uuid;
ALTER TABLE video_exports ADD COLUMN IF NOT EXISTS audio_start_ms integer NOT NULL DEFAULT 0
  CHECK (audio_start_ms >= 0 AND audio_start_ms < cardinality(clip_ids) * 5000);
ALTER TABLE video_exports ADD COLUMN IF NOT EXISTS audio_volume_percent integer NOT NULL DEFAULT 100
  CHECK (audio_volume_percent BETWEEN 0 AND 100);
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint
                 WHERE conname = 'video_exports_soundtrack_owner' AND conrelid = 'video_exports'::regclass) THEN
    ALTER TABLE video_exports ADD CONSTRAINT video_exports_soundtrack_owner
      FOREIGN KEY (soundtrack_id,project_id,owner_id) REFERENCES soundtracks(id,project_id,owner_id);
  END IF;
END $$;
COMMIT;
