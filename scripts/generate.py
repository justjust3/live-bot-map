#!/usr/bin/env python3
"""Build the public bot-map feed from local bot folders.

Reads ONLY: profile.json "name", the store.db kv row "unreadState" (timestamps),
and file mtimes. Never reads descriptions, transcripts, metadata, attachments.
Output is passed through feed_schema.validate(); on any failure nothing is written.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import sqlite3
import sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import feed_schema  # noqa: E402

AGENTS_DIR = os.environ.get("BOT_MAP_AGENTS_DIR", "/home/box/agent-data/agents")
TZ = os.environ.get("BOT_MAP_TZ", "Asia/Taipei")
TZ_ABBR = os.environ.get("BOT_MAP_TZ_ABBR", "台北時間")
HOUR = 3600_000


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def bot_id(agent_uuid):
    return "b-" + hashlib.sha256(("bot-map:" + agent_uuid).encode()).hexdigest()[:10]


def last_active_ms(folder):
    ts = []
    for fn in ("store.db", "store.db-wal"):
        p = os.path.join(folder, fn)
        if os.path.exists(p):
            ts.append(int(os.path.getmtime(p) * 1000))
    db = os.path.join(folder, "store.db")
    if os.path.exists(db):
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=2)
            row = con.execute("SELECT value FROM kv WHERE key = 'unreadState'").fetchone()
            con.close()
            if row:
                st = json.loads(row[0])
                for k in ("lastActivityAt", "lastViewedAt"):
                    v = st.get(k)
                    if isinstance(v, (int, float)) and v > 0:
                        ts.append(int(v))
        except Exception:
            pass  # timestamps are best-effort; fall back to mtimes
    return max(ts) if ts else None


def state_for(ms, now_ms):
    if ms is None:
        return "dormant"
    age = now_ms - ms
    if age < HOUR:
        return "active"
    if age < 24 * HOUR:
        return "recent"
    if age < 7 * 24 * HOUR:
        return "idle"
    return "dormant"


def iso(ms, tz):
    return dt.datetime.fromtimestamp(ms / 1000, tz).isoformat(timespec="seconds")


def build(now_ms=None):
    tz = ZoneInfo(TZ)
    now_ms = now_ms or int(dt.datetime.now(tz).timestamp() * 1000)
    clusters_cfg = load_json(os.path.join(ROOT, "config", "clusters.json"))["clusters"]
    projects_cfg = load_json(os.path.join(ROOT, "config", "projects.json")).get("projects", [])
    published = set(load_json(os.path.join(ROOT, "config", "published_projects.json")))
    prefix_map = {}
    for c in clusters_cfg:
        for p in c["prefixes"]:
            prefix_map[p.lower()] = c["id"]
    fallback = "other"

    bots = []
    warnings = []
    for entry in sorted(os.listdir(AGENTS_DIR)):
        folder = os.path.join(AGENTS_DIR, entry)
        prof_path = os.path.join(folder, "profile.json")
        if not os.path.isdir(folder) or not os.path.exists(prof_path):
            continue
        try:
            name = str(load_json(prof_path).get("name") or "").strip()
        except Exception:
            name = ""
        bid = bot_id(entry)
        if not feed_schema.name_allowed(name):
            warnings.append(f"name for {bid} failed policy; using placeholder")
            name = "Bot " + bid[2:6]
        ms = last_active_ms(folder)
        bots.append({
            "id": bid,
            "name": name,
            "cluster": prefix_map.get(entry[:8].lower(), fallback),
            "lastActiveAt": iso(ms, tz) if ms else None,
            "state": state_for(ms, now_ms),
            "_ms": ms or 0,
        })

    counts_by_cluster = {}
    for b in bots:
        counts_by_cluster[b["cluster"]] = counts_by_cluster.get(b["cluster"], 0) + 1
    clusters = [{"id": c["id"], "label": c["label"], "color": c["color"],
                 "count": counts_by_cluster.get(c["id"], 0)} for c in clusters_cfg]

    recent = sorted((b for b in bots if b["_ms"] and now_ms - b["_ms"] < 7 * 24 * HOUR),
                    key=lambda b: -b["_ms"])[:30]
    events = [{"t": iso(b["_ms"], tz), "bot": b["id"], "kind": "active"} for b in recent]

    def n_within(h):
        return sum(1 for b in bots if b["_ms"] and now_ms - b["_ms"] < h * HOUR)

    projects = [p for p in projects_cfg if p.get("id") in published]
    projects = [{"id": p["id"], "name": p["name"], "cluster": p["cluster"]} for p in projects]

    counts = {"total": len(bots), "active1h": n_within(1),
              "active24h": n_within(24), "active7d": n_within(24 * 7)}
    for b in bots:
        del b["_ms"]
    bots.sort(key=lambda b: (b["cluster"], b["name"]))
    feed = {
        "schema": feed_schema.SCHEMA_VERSION,
        "generatedAt": iso(now_ms, tz),
        "generatedAtMs": now_ms,
        "tz": TZ,
        "tzAbbr": TZ_ABBR,
        "counts": counts,
        "clusters": clusters,
        "bots": bots,
        "events": events,
        "projects": projects,
    }
    return feed, warnings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "feed-staging", "status.json"))
    args = ap.parse_args()
    feed, warnings = build()
    for w in warnings:
        print("WARN:", w, file=sys.stderr)
    text = json.dumps(feed, ensure_ascii=False, separators=(",", ":"))
    try:
        feed_schema.validate(json.loads(text), text)
    except feed_schema.Reject as e:
        print(f"GATE REJECTED feed, nothing written: {e}", file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    tmp = args.out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, args.out)
    print(f"wrote {args.out}: {feed['counts']['total']} bots, "
          f"{feed['counts']['active24h']} active in 24h")
    return 0


if __name__ == "__main__":
    sys.exit(main())
