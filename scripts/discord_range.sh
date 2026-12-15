#!/usr/bin/env bash
# Print old=SHA and new=SHA, the commits post_discord.py must compare, or nothing if everything is already posted.
# Reads the last posted commit from .discord-posted. Used by .github/workflows/discord.yml.
set -euo pipefail
new=$(git log -1 --grep='^Daily update' --format=%H)
[ -n "$new" ] || exit 0
old=$(cat .discord-posted 2>/dev/null || true)
if [ "${GITHUB_EVENT_NAME:-}" = workflow_dispatch ]; then
  old="$new~1"  # the button repeats the latest update
elif ! git cat-file -e "$old^{commit}" 2>/dev/null; then
  # nothing remembered (first run, or the cache expired): only a daily update that was just pushed is surely new
  [[ "${HEAD_MESSAGE:-}" == "Daily update"* ]] || exit 0
  old="$new~1"
elif git merge-base --is-ancestor "$new" "$old"; then
  exit 0
fi
echo "old=$old"
echo "new=$new"
