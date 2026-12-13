BEGIN;
ALTER TABLE studio_payment_records ADD COLUMN IF NOT EXISTS approved_seconds bigint CHECK (approved_seconds BETWEEN 1 AND 10000000);
COMMIT;
