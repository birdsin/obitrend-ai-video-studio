#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
: "${BACKUP_ROOT:?Set absolute backup destination outside media and render storage}"
[[ "$BACKUP_ROOT" = /* ]]
compose=(docker compose --env-file .env.production -f compose.production.yml --profile gpu)
# Require an operator-controlled maintenance window; never silently stop live jobs.
for service in api worker; do
  if [[ -n "$("${compose[@]}" ps --status running -q "$service")" ]]; then
    echo "Stop API and worker after draining jobs before backup." >&2
    exit 1
  fi
done
mkdir -p "$BACKUP_ROOT"
stage=$(mktemp -d "$BACKUP_ROOT/.partial.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
"${compose[@]}" exec -T postgres pg_dump -U studio -d studio -Fc > "$stage/database.dump"
# Explicit host paths avoid executing the environment file as shell code.
: "${PRIVATE_MEDIA_HOST:?required}" "${PRIVATE_RENDER_HOST:?required}"
for root in "$PRIVATE_MEDIA_HOST" "$PRIVATE_RENDER_HOST"; do
  [[ "$root" = /* && -d "$root" ]]
  case "$(realpath "$BACKUP_ROOT")/" in "$(realpath "$root")/"*) echo "Backup destination overlaps source" >&2; exit 1;; esac
done
tar -C "$PRIVATE_MEDIA_HOST" -cf "$stage/media.tar" .
tar -C "$PRIVATE_RENDER_HOST" -cf "$stage/render.tar" .
(cd "$stage"; sha256sum database.dump media.tar render.tar > SHA256SUMS)
dest="$BACKUP_ROOT/$(date -u +%Y%m%dT%H%M%SZ)-${stage##*.}"
mv -T "$stage" "$dest"
echo "Backup created: $dest"
