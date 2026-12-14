#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
exec 9> .payment-reconcile.lock
flock -n 9 || exit 0
docker compose --env-file .env.production -f compose.production.yml exec -T api python -m app.reconcile_payments --limit 50
