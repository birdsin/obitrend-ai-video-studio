BEGIN;
ALTER TABLE video_exports DROP CONSTRAINT IF EXISTS video_exports_clip_ids_check;
ALTER TABLE video_exports DROP CONSTRAINT IF EXISTS video_exports_clip_count;
ALTER TABLE video_exports ADD CONSTRAINT video_exports_clip_count CHECK (
  cardinality(clip_ids) BETWEEN 1 AND 60 AND array_position(clip_ids, NULL) IS NULL
);
ALTER TABLE video_exports DROP CONSTRAINT IF EXISTS video_exports_runtime_check;
ALTER TABLE video_exports ADD CONSTRAINT video_exports_runtime_check CHECK (
  duration_seconds BETWEEN cardinality(clip_ids) * 5 AND 300
  AND duration_seconds <= cardinality(clip_ids) * 10 AND duration_seconds % 5 = 0
  AND audio_start_ms >= 0 AND audio_start_ms < duration_seconds * 1000
);
ALTER TABLE cut_drafts DROP CONSTRAINT IF EXISTS cut_drafts_clip_ids_check;
ALTER TABLE cut_drafts DROP CONSTRAINT IF EXISTS cut_drafts_clip_count;
ALTER TABLE cut_drafts ADD CONSTRAINT cut_drafts_clip_count CHECK (
  cardinality(clip_ids) <= 60 AND array_position(clip_ids, NULL) IS NULL
);
COMMIT;
