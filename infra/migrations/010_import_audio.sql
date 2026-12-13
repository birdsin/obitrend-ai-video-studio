BEGIN;
ALTER TABLE render_jobs ADD COLUMN IF NOT EXISTS has_source_audio boolean NOT NULL DEFAULT false
  CHECK (NOT has_source_audio OR (model_id = 'imported-mp4' AND status = 'completed'));
ALTER TABLE video_exports ADD COLUMN IF NOT EXISTS source_audio_segments jsonb NOT NULL DEFAULT '[]'::jsonb
  CHECK (jsonb_typeof(source_audio_segments) = 'array' AND jsonb_array_length(source_audio_segments) <= 60);
COMMIT;
