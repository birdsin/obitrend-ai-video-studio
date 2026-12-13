BEGIN;
CREATE OR REPLACE FUNCTION studio_release_failed_generation() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE debit record;
BEGIN
    IF NEW.status IN ('failed','cancelled') AND OLD.status IS DISTINCT FROM NEW.status THEN
        FOR debit IN SELECT payment_id, reserved_seconds-released_seconds AS outstanding
            FROM studio_generation_debits WHERE job_id=NEW.id AND released_seconds<reserved_seconds
            ORDER BY payment_id FOR UPDATE
        LOOP
            UPDATE studio_generation_grants
                SET remaining_seconds=remaining_seconds+debit.outstanding
                WHERE payment_id=debit.payment_id;
            UPDATE studio_generation_debits SET released_seconds=reserved_seconds
                WHERE job_id=NEW.id AND payment_id=debit.payment_id;
        END LOOP;
    END IF;
    RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS studio_release_failed_generation_trigger ON generation_jobs;
CREATE TRIGGER studio_release_failed_generation_trigger
AFTER UPDATE OF status ON generation_jobs
FOR EACH ROW EXECUTE FUNCTION studio_release_failed_generation();
COMMIT;
