#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 validate_production.py .env.production
compose=(docker compose --env-file .env.production -f compose.production.yml)
"${compose[@]}" config --quiet
# Do not migrate while existing application processes are writing.
for service in api worker; do
  if [[ -n "$("${compose[@]}" --profile gpu ps --status running -q "$service")" ]]; then
    echo "Drain jobs, back up data and stop API and worker before startup/migration." >&2
    exit 1
  fi
done
"${compose[@]}" up -d --wait postgres
"${compose[@]}" build api web
"${compose[@]}" run --rm --no-deps -v "$PWD/migrate.py:/migration/migrate.py:ro" -v "$PWD/migrations:/migration/migrations:ro" api python /migration/migrate.py
"${compose[@]}" up -d api web gateway
if [[ "${1:-}" == "--gpu" ]]; then
  "${compose[@]}" --profile gpu build worker
  "${compose[@]}" --profile gpu run --rm --no-deps worker python3 worker/preflight.py
  "${compose[@]}" --profile gpu up -d worker
fi
"${compose[@]}" --profile gpu ps
echo "Startup commands completed. Verify HTTPS, authentication and rendering before launch."
