#!/usr/bin/env bash
# Upload a gated status.json to the feed branch of the public GitHub repo via the contents API.
# Auth: BOT_MAP_BLOB_TOKEN (fine-grained PAT, contents:write on this repo only) if set,
# otherwise the box's existing `gh` login. The token is passed via env, never printed.
set -euo pipefail
FILE="$1"
: "${BOT_MAP_FEED_REPO:?BOT_MAP_FEED_REPO not set}"
BRANCH="${BOT_MAP_FEED_BRANCH:-feed}"
PATH_IN_REPO="${BOT_MAP_FEED_PATH:-status.json}"
if [ -n "${BOT_MAP_BLOB_TOKEN:-}" ]; then export GH_TOKEN="$BOT_MAP_BLOB_TOKEN"; fi

sha=$(gh api "repos/$BOT_MAP_FEED_REPO/contents/$PATH_IN_REPO?ref=$BRANCH" --jq .sha 2>/dev/null || true)
body=$(mktemp); trap 'rm -f "$body"' EXIT
python3 - "$FILE" "$BRANCH" "$sha" > "$body" <<'PY'
import base64, json, sys
f, branch, sha = sys.argv[1:4]
d = {"message": "feed update", "branch": branch,
     "content": base64.b64encode(open(f, "rb").read()).decode()}
if sha: d["sha"] = sha
print(json.dumps(d))
PY
gh api -X PUT "repos/$BOT_MAP_FEED_REPO/contents/$PATH_IN_REPO" --input "$body" --jq .content.sha >/dev/null
# Read back through the API (not the CDN) and compare bytes.
gh api "repos/$BOT_MAP_FEED_REPO/contents/$PATH_IN_REPO?ref=$BRANCH" --jq .content \
  | python3 -c 'import base64,sys; a=base64.b64decode(sys.stdin.read()); b=open(sys.argv[1],"rb").read(); sys.exit(0 if a==b else 1)' "$FILE" \
  || { echo "publish verify FAILED" >&2; exit 1; }
echo "published $PATH_IN_REPO to $BOT_MAP_FEED_REPO@$BRANCH"
