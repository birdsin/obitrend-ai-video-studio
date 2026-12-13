BEGIN;
ALTER TABLE projects ADD COLUMN IF NOT EXISTS prompt text NOT NULL DEFAULT ''
  CHECK (length(prompt) <= 12000);
ALTER TABLE projects ADD COLUMN IF NOT EXISTS screenplay jsonb;
COMMIT;
