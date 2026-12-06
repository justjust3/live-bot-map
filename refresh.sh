#!/usr/bin/env bash
# One-shot: generate feed -> fail-closed gate -> publish. Safe to run from a routine every 30 min.
set -euo pipefail
cd "$(dirname "$0")"
ENV_FILE="${BOT_MAP_ENV_FILE:-/workspace/live-bot-map-secrets/.env}"
if [ -f "$ENV_FILE" ]; then set -a; . "$ENV_FILE"; set +a; fi
export BOT_MAP_TZ="${BOT_MAP_TZ:-Asia/Taipei}" BOT_MAP_TZ_ABBR="${BOT_MAP_TZ_ABBR:-台北時間}"

exec 9>/tmp/live-bot-map-refresh.lock
flock -n 9 || { echo "another refresh is running; skipping"; exit 0; }

OUT=feed-staging/status.json
rm -f "$OUT"
python3 scripts/generate.py --out "$OUT"          # gate runs inside; writes nothing on reject
python3 scripts/feed_schema.py "$OUT" >/dev/null   # gate again on the exact bytes to upload
bash scripts/publish_feed.sh "$OUT"
echo "refresh done $(date '+%F %T') 台北時間"
