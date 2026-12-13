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
    return errors

if __name__ == "__main__":
    try:
        errors = validate(Path(sys.argv[1]))
    except (OSError, ValueError, IndexError):
        sys.exit("Cannot read valid production environment file")
    if errors:
        sys.exit("\n".join(errors))
    print("Production configuration preflight passed; runtime tests still required.")
