BEGIN;
ALTER TABLE render_jobs DROP CONSTRAINT IF EXISTS render_jobs_duration_seconds_check;
ALTER TABLE render_jobs DROP CONSTRAINT IF EXISTS render_jobs_supported_duration;
ALTER TABLE render_jobs ADD CONSTRAINT render_jobs_supported_duration
  CHECK (duration_seconds = 5 OR (model_id = 'imported-mp4' AND duration_seconds = 10));

ALTER TABLE video_exports ADD COLUMN IF NOT EXISTS duration_seconds integer;
UPDATE video_exports SET duration_seconds = cardinality(clip_ids) * 5 WHERE duration_seconds IS NULL;
ALTER TABLE video_exports ALTER COLUMN duration_seconds SET NOT NULL;
ALTER TABLE video_exports DROP CONSTRAINT IF EXISTS video_exports_audio_start_ms_check;
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'video_exports_clip_count'
      AND conrelid = 'video_exports'::regclass
  ) THEN
    ALTER TABLE video_exports DROP CONSTRAINT IF EXISTS video_exports_runtime_check;
    ALTER TABLE video_exports ADD CONSTRAINT video_exports_runtime_check CHECK (
      duration_seconds BETWEEN cardinality(clip_ids) * 5 AND 120
      AND duration_seconds <= cardinality(clip_ids) * 10 AND duration_seconds % 5 = 0
      AND audio_start_ms >= 0 AND audio_start_ms < duration_seconds * 1000
    );
  END IF;
END $$;
COMMIT;
