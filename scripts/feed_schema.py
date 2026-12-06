#!/usr/bin/env python3
"""Fail-closed gate for the public bot-map feed (status.json).

Every field is allowlisted. Anything unexpected -> reject -> nothing is published.
Usage: feed_schema.py FILE   (exit 0 = publishable, 1 = rejected)
"""
import json
import re
import sys

SCHEMA_VERSION = 1
MAX_BYTES = 200_000
MAX_BOTS = 500
MAX_EVENTS = 60

TOP_KEYS = {"schema", "generatedAt", "generatedAtMs", "tz", "tzAbbr",
            "counts", "clusters", "bots", "events", "projects"}
COUNT_KEYS = {"total", "active1h", "active24h", "active7d"}
CLUSTER_KEYS = {"id", "label", "color", "count"}
BOT_KEYS = {"id", "name", "cluster", "lastActiveAt", "state"}
EVENT_KEYS = {"t", "bot", "kind"}
PROJECT_KEYS = {"id", "name", "cluster"}
STATES = {"active", "recent", "idle", "dormant"}
EVENT_KINDS = {"active"}

ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?[+-]\d{2}:\d{2}$")
ID_RE = re.compile(r"^b-[0-9a-f]{10}$")
CLUSTER_ID_RE = re.compile(r"^[a-z][a-z0-9-]{0,23}$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
TZ_RE = re.compile(r"^[A-Za-z_]+(/[A-Za-z_+-]+){0,2}$")
# Names: letters/digits in any script (CJK ok), spaces and a small punctuation set.
NAME_RE = re.compile(r"^[\w \-·・.()（）&'+!?,:/|]{1,60}$")
# Things that must never appear anywhere in the published feed.
FORBIDDEN = [
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),                      # email
    re.compile(r"https?://|www\.", re.I),                            # url
    re.compile(r"(\+?\d[\d\s().-]{7,}\d)"),                          # phone-ish
    re.compile(r"[A-Za-z0-9_\-]{28,}"),                              # token-ish blob
    re.compile(r"\b(sk|pk|rk)-[A-Za-z0-9]{8,}"),                     # api keys
    re.compile(r"\b(ghp|gho|ghs|ghu|github_pat|xox[abpr]|rnd)_", re.I),
    re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I),  # agent uuids
    re.compile(r"/home/|agent-data|/workspace/|store\.db", re.I),   # local paths
    re.compile(r"encryption|password|secret|token", re.I),
]


class Reject(Exception):
    pass


def _req(cond, msg):
    if not cond:
        raise Reject(msg)


def _keys(obj, allowed, where):
    _req(isinstance(obj, dict), f"{where}: not an object")
    extra = set(obj) - allowed
    missing = allowed - set(obj)
    _req(not extra, f"{where}: unexpected keys {sorted(extra)}")
    _req(not missing, f"{where}: missing keys {sorted(missing)}")


def _int(v, where, lo=0, hi=10**13):
    _req(isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi, f"{where}: bad int")


def _iso(v, where, nullable=False):
    if nullable and v is None:
        return
    _req(isinstance(v, str) and ISO_RE.match(v), f"{where}: bad timestamp")


def _name(v, where):
    _req(isinstance(v, str) and NAME_RE.match(v) and v.strip() == v, f"{where}: name not allowed")


def validate(feed, raw_text=None):
    _keys(feed, TOP_KEYS, "feed")
    _req(feed["schema"] == SCHEMA_VERSION, "feed: wrong schema version")
    _iso(feed["generatedAt"], "generatedAt")
    _int(feed["generatedAtMs"], "generatedAtMs", 1_600_000_000_000)
    _req(isinstance(feed["tz"], str) and TZ_RE.match(feed["tz"]), "tz: bad")
    _name(feed["tzAbbr"], "tzAbbr")

    _keys(feed["counts"], COUNT_KEYS, "counts")
    for k in COUNT_KEYS:
        _int(feed["counts"][k], f"counts.{k}", 0, MAX_BOTS)

    clusters = feed["clusters"]
    _req(isinstance(clusters, list) and 1 <= len(clusters) <= 30, "clusters: bad list")
    cids = set()
    for i, c in enumerate(clusters):
        _keys(c, CLUSTER_KEYS, f"clusters[{i}]")
        _req(isinstance(c["id"], str) and CLUSTER_ID_RE.match(c["id"]), f"clusters[{i}].id bad")
        _req(c["id"] not in cids, f"clusters[{i}].id duplicate")
        cids.add(c["id"])
        _name(c["label"], f"clusters[{i}].label")
        _req(isinstance(c["color"], str) and COLOR_RE.match(c["color"]), f"clusters[{i}].color bad")
        _int(c["count"], f"clusters[{i}].count", 0, MAX_BOTS)

    bots = feed["bots"]
    _req(isinstance(bots, list) and 1 <= len(bots) <= MAX_BOTS, "bots: bad list")
    bids = set()
    per_cluster = {}
    for i, b in enumerate(bots):
        _keys(b, BOT_KEYS, f"bots[{i}]")
        _req(isinstance(b["id"], str) and ID_RE.match(b["id"]), f"bots[{i}].id bad")
        _req(b["id"] not in bids, f"bots[{i}].id duplicate")
        bids.add(b["id"])
        _name(b["name"], f"bots[{i}].name")
        _req(b["cluster"] in cids, f"bots[{i}].cluster unknown")
        per_cluster[b["cluster"]] = per_cluster.get(b["cluster"], 0) + 1
        _iso(b["lastActiveAt"], f"bots[{i}].lastActiveAt", nullable=True)
        _req(b["state"] in STATES, f"bots[{i}].state bad")
    for c in clusters:
        _req(per_cluster.get(c["id"], 0) == c["count"], f"cluster {c['id']}: count mismatch")
    _req(feed["counts"]["total"] == len(bots), "counts.total mismatch")

    events = feed["events"]
    _req(isinstance(events, list) and len(events) <= MAX_EVENTS, "events: bad list")
    for i, e in enumerate(events):
        _keys(e, EVENT_KEYS, f"events[{i}]")
        _iso(e["t"], f"events[{i}].t")
        _req(e["bot"] in bids, f"events[{i}].bot unknown")
        _req(e["kind"] in EVENT_KINDS, f"events[{i}].kind bad")

    projects = feed["projects"]
    _req(isinstance(projects, list) and len(projects) <= 50, "projects: bad list")
    for i, p in enumerate(projects):
        _keys(p, PROJECT_KEYS, f"projects[{i}]")
        _name(p["name"], f"projects[{i}].name")
        _req(p["cluster"] in cids, f"projects[{i}].cluster unknown")

    text = raw_text if raw_text is not None else json.dumps(feed, ensure_ascii=False)
    _req(len(text.encode("utf-8")) <= MAX_BYTES, "feed too large")
    # Scan every string value (not keys/structure) for forbidden content.
    for s in _strings(feed):
        if ISO_RE.match(s) or ID_RE.match(s):  # strictly validated above
            continue
        for pat in FORBIDDEN:
            _req(not pat.search(s), f"forbidden content pattern {pat.pattern!r}")
    return True


def _strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from _strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from _strings(v)


def name_allowed(name):
    if not isinstance(name, str) or not NAME_RE.match(name) or name.strip() != name:
        return False
    return not any(p.search(name) for p in FORBIDDEN)


def main(argv):
    if len(argv) != 2:
        print("usage: feed_schema.py FILE", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as f:
            raw = f.read()
        validate(json.loads(raw), raw)
    except Reject as e:
        print(f"REJECT: {e}", file=sys.stderr)
        return 1
    except Exception as e:  # malformed json, unreadable file, etc.
        print(f"REJECT: {type(e).__name__}", file=sys.stderr)
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
