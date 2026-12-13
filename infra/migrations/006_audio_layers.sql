BEGIN;
ALTER TABLE video_exports ADD COLUMN IF NOT EXISTS audio_layers jsonb NOT NULL DEFAULT '[]'::jsonb
  CHECK (jsonb_typeof(audio_layers) = 'array' AND jsonb_array_length(audio_layers) <= 4);
COMMIT;
