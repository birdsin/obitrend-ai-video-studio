"""Run from infra: python3 validate_production.py .env.production."""
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

def validate(path):
    values = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            key, sep, value = line.partition("=")
            if not sep or key in values:
                raise ValueError("Malformed or duplicate environment entry")
            values[key] = value.strip().strip('"').strip("'")
    errors = []
    required = ("STUDIO_DOMAIN", "POSTGRES_PASSWORD", "DATABASE_URL",
                "AUTH_ISSUER", "AUTH_AUDIENCE", "AUTH_JWKS_URL",
                "AUTH_CLIENT_ID", "PLAYBACK_SIGNING_SECRET",
                "PRIVATE_MEDIA_HOST", "PRIVATE_RENDER_HOST", "MODEL_HOST")
    for key in required:
        if not values.get(key):
            errors.append(key + ": missing")
    for key in ("AUTH_ISSUER", "AUTH_JWKS_URL"):
        url = urlsplit(values.get(key, ""))
        if url.scheme != "https" or not url.hostname:
            errors.append(key + ": HTTPS URL required")
    for key, minimum in (("POSTGRES_PASSWORD", 24), ("PLAYBACK_SIGNING_SECRET", 32)):
        if len(values.get(key, "")) < minimum:
            errors.append(key + ": insufficient length")
    db = urlsplit(values.get("DATABASE_URL", ""))
    if db.scheme not in ("postgresql", "postgres") or db.hostname != "postgres" or db.username != "studio" or db.path != "/studio":
        errors.append("DATABASE_URL: expected internal studio database")
    domain = values.get("STUDIO_DOMAIN", "")
    if "." not in domain or any(c in domain for c in "/: @"):
        errors.append("STUDIO_DOMAIN: expected public hostname")
    for key in ("PRIVATE_MEDIA_HOST", "PRIVATE_RENDER_HOST", "MODEL_HOST"):
        p = Path(values.get(key, ""))
        if not p.is_absolute() or not p.is_dir():
            errors.append(key + ": existing absolute directory required")
        elif key != "MODEL_HOST":
            st = p.stat()
            if st.st_uid != 10001 or st.st_mode & 0o700 != 0o700:
                errors.append(key + ": directory must be accessible to container UID 10001")
    if values.get("GENERATION_QUEUE_ENABLED") == "true":
        model = values.get("WAN_T2V_MODEL", "")
        if not model.startswith("/models/") or not (Path(values.get("MODEL_HOST", "")) / model.removeprefix("/models/") / "model_index.json").is_file():
            errors.append("WAN_T2V_MODEL: local model missing")
    flags = ("GENERATION_QUEUE_ENABLED", "STUDIO_PAYMENT_INITIALIZATION_ENABLED",
             "STUDIO_PAYMENT_VERIFICATION_ENABLED", "STUDIO_ENFORCE_GENERATION_CREDITS")
    for key in flags:
        if values.get(key, "false") not in ("true", "false"):
            errors.append(key + ": expected true or false")
    checkout = values.get(flags[1]) == "true"
    verification = values.get(flags[2]) == "true"
    enforcement = values.get(flags[3]) == "true"
    if checkout and not (verification and enforcement and values.get(flags[0]) == "true"):
        errors.append("Checkout requires verification, credit enforcement and generation queue")
    if checkout or verification:
        secret = values.get("STUDIO_PAYSTACK_SECRET_KEY", "")
        if not secret.startswith(("sk_test_", "sk_live_")) or len(secret) < 24:
            errors.append("STUDIO_PAYSTACK_SECRET_KEY: valid secret required")
    if checkout:
        for key, low, high in (("STUDIO_CHECKOUT_AMOUNT_KOBO",100,100000000),
                               ("STUDIO_CHECKOUT_GENERATION_SECONDS",1,10000000)):
            try:
                if not low <= int(values.get(key,"")) <= high:
                    raise ValueError()
            except ValueError:
                errors.append(key + ": invalid server-approved value")
    return errors

if __name__ == "__main__":
    try:
        errors = validate(Path(sys.argv[1]))
    except (OSError, ValueError, IndexError):
        sys.exit("Cannot read valid production environment file")
    if errors:
        sys.exit("\n".join(errors))
    print("Production configuration preflight passed; runtime tests still required.")
