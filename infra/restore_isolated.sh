#!/usr/bin/env bash
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
backup=$(realpath "${1:?Backup directory required}")
dest="${2:?New absolute recovery directory required}"
[[ "$dest" = /* && ! -e "$dest" ]]
bash "$here/verify_backup.sh" "$backup"
mkdir -m 700 "$dest"
mkdir -m 700 "$dest/media" "$dest/render"
# Only restore trusted backups created by the studio operator.
tar --no-same-owner --no-same-permissions -xf "$backup/media.tar" -C "$dest/media"
tar --no-same-owner --no-same-permissions -xf "$backup/render.tar" -C "$dest/render"
name="studio-recovery-$(date +%s)-$$"
password=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
docker run -d --name "$name" --network none -e POSTGRES_PASSWORD="$password" -e POSTGRES_DB=studio -e POSTGRES_USER=studio postgres:16 >/dev/null
trap 'docker rm -fv "$name" >/dev/null 2>&1 || true' EXIT
for i in $(seq 1 60); do
  if docker exec "$name" pg_isready -U studio -d studio >/dev/null 2>&1; then break; fi
  sleep 2
done
docker exec -i "$name" pg_restore --exit-on-error --no-owner --no-privileges -U studio -d studio < "$backup/database.dump"
for table in projects media_assets project_references screenplays generation_jobs; do
  docker exec "$name" psql -v ON_ERROR_STOP=1 -U studio -d studio -c "SELECT count(*) FROM public.$table;"
done
docker exec "$name" pg_dump -U studio -d studio -Fc > "$dest/verified-database.dump"
echo "Isolated recovery rehearsal completed. Production was not modified."
