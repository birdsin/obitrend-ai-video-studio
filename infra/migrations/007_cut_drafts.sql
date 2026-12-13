BEGIN;
CREATE TABLE IF NOT EXISTS cut_drafts (
  project_id uuid NOT NULL,
  owner_id uuid NOT NULL,
  revision integer NOT NULL DEFAULT 1 CHECK (revision > 0),
  clip_ids uuid[] NOT NULL CHECK (cardinality(clip_ids) <= 24 AND array_position(clip_ids, NULL) IS NULL),
  audio_layers jsonb NOT NULL CHECK (
    jsonb_typeof(audio_layers) = 'array' AND jsonb_array_length(audio_layers) <= 4
    AND (cardinality(clip_ids) > 0 OR jsonb_array_length(audio_layers) = 0)
  ),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (project_id, owner_id),
  FOREIGN KEY (project_id, owner_id) REFERENCES projects(id, owner_id) ON DELETE CASCADE
);
COMMIT;
