#!/usr/bin/env bash
set -euo pipefail
cd "${1:?Provide backup directory}"
for file in database.dump media.tar render.tar SHA256SUMS; do
  [[ -f "$file" && ! -L "$file" ]]
done
[[ $(wc -l < SHA256SUMS) -eq 3 ]]
for file in database.dump media.tar render.tar; do
  grep -Eq "^[a-f0-9]{64}  ${file//./\\.}$" SHA256SUMS
done
sha256sum --strict -c SHA256SUMS
tar -tf media.tar >/dev/null
tar -tf render.tar >/dev/null
echo "Integrity verified. Restore into an isolated environment before production recovery."
