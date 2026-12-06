#!/usr/bin/env bash
# Run before every deploy. Any failure -> exit 1 -> do not deploy.
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
ok(){ echo "  ok   $*"; }
bad(){ echo "  FAIL $*"; fail=1; }

echo "[1] schema gate vs fixtures"
python3 scripts/feed_schema.py tests/fixtures/good_feed.json >/dev/null 2>&1 && ok "good_feed accepted" || bad "good_feed rejected"
for f in tests/fixtures/bad_*.json; do
  if python3 scripts/feed_schema.py "$f" >/dev/null 2>&1; then bad "$(basename "$f") was ACCEPTED"; else ok "$(basename "$f") rejected"; fi
done

echo "[2] real feed generates and passes gate"
tmp=$(mktemp -d)
if python3 scripts/generate.py --out "$tmp/status.json" >/dev/null 2>&1 && python3 scripts/feed_schema.py "$tmp/status.json" >/dev/null 2>&1; then
  ok "generated feed passes ($(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["counts"]["total"])' "$tmp/status.json") bots)"
else bad "generated feed failed gate"; fi
rm -rf "$tmp"

echo "[3] public/ contents"
for f in index.html list.html constellation.html config.js robots.txt; do [ -f "public/$f" ] && ok "public/$f exists" || bad "public/$f missing"; done
for f in public/*.html; do
  grep -q 'name="robots" content="noindex' "$f" && ok "$(basename "$f") noindex" || bad "$(basename "$f") missing noindex"
  grep -q 'Content-Security-Policy' "$f" && ok "$(basename "$f") CSP" || bad "$(basename "$f") missing CSP"
  grep -q '<script>' "$f" && bad "$(basename "$f") has inline script" || true
done
grep -qx 'Disallow: /' public/robots.txt && ok "robots.txt disallows all" || bad "robots.txt not Disallow: /"
[ -z "$(find public -name '*.json' -o -name '.env*')" ] && ok "no json/env baked into public/" || bad "json or env file inside public/"
grep -rnE 'innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(' public/assets >/dev/null && bad "unsafe DOM sink in public/assets" || ok "no unsafe DOM sinks"
grep -q '^  FEED_URL: "https://' public/config.js && ok "config.js feed URL is https" || bad "config.js FEED_URL not https"

echo "[4] secret scan (repo files)"
if git ls-files >/dev/null 2>&1; then files=$(git ls-files -co --exclude-standard); else files=$(find . -type f -not -path './feed-staging/*' -not -path './.git/*'); fi
pat='(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|rnd_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|xox[abpr]-[A-Za-z0-9-]{10,}|BEGIN [A-Z ]*PRIVATE KEY|blobEncryptionKey|BOT_MAP_BLOB_TOKEN=[^ $"]+)'
hits=$(echo "$files" | xargs -r grep -nIE "$pat" -- 2>/dev/null | grep -v 'scripts/predeploy_check.sh' || true)
[ -z "$hits" ] && ok "no secrets in tracked files" || { bad "possible secret:"; echo "$hits" | cut -c1-80; }
grep -qx '.env' .gitignore && ok ".env ignored" || bad ".env not in .gitignore"
ENV_FILE="${BOT_MAP_ENV_FILE:-/workspace/live-bot-map-secrets/.env}"
if [ -f "$ENV_FILE" ]; then
  [ "$(stat -c %a "$ENV_FILE")" = "600" ] && ok "env file is 600" || bad "env file perms $(stat -c %a "$ENV_FILE")"
  case "$(realpath "$ENV_FILE")" in "$(realpath .)"/*) bad "env file is inside the repo";; *) ok "env file outside repo";; esac
fi

echo
[ $fail = 0 ] && { echo "PREDEPLOY CHECK PASSED"; exit 0; } || { echo "PREDEPLOY CHECK FAILED"; exit 1; }
