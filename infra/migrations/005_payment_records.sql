BEGIN;
CREATE TABLE IF NOT EXISTS studio_payment_records (
    id uuid PRIMARY KEY,
    owner_id uuid NOT NULL,
    provider text NOT NULL CHECK (length(provider) BETWEEN 1 AND 40),
    provider_reference text NOT NULL CHECK (length(provider_reference) BETWEEN 1 AND 200),
    amount_kobo bigint NOT NULL CHECK (amount_kobo > 0),
    currency text NOT NULL DEFAULT 'NGN' CHECK (currency = 'NGN'),
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','verified','failed','refunded')),
    created_at timestamptz NOT NULL DEFAULT now(),
    verified_at timestamptz,
    CHECK (status NOT IN ('verified','refunded') OR verified_at IS NOT NULL),
    UNIQUE (provider, provider_reference)
);
CREATE INDEX IF NOT EXISTS studio_payment_owner_idx ON studio_payment_records(owner_id, created_at DESC);
COMMIT;
