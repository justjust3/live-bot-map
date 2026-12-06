// Shared feed loader. Renders feed values with textContent only (no HTML string sinks).
(function () {
  "use strict";
  const C = window.BOT_MAP_CONFIG;
  const STATES = { active: "1 小時內", recent: "24 小時內", idle: "7 天內", dormant: "較久以前" };

  function valid(feed) {
    return feed && feed.schema === 1 && Array.isArray(feed.bots) && Array.isArray(feed.clusters) &&
      Array.isArray(feed.events) && typeof feed.generatedAtMs === "number" &&
      feed.bots.every(b => b && typeof b.id === "string" && typeof b.name === "string" && typeof b.cluster === "string");
  }

  const fmt = new Intl.DateTimeFormat("zh-TW", { timeZone: C.DISPLAY_TZ, month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });
  function fmtTime(iso) { if (!iso) return "—"; const d = new Date(iso); return isNaN(d) ? "—" : fmt.format(d) + " " + C.TZ_ABBR; }
  function ago(iso) {
    if (!iso) return "沒有紀錄";
    const m = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
    if (m < 1) return "剛剛"; if (m < 60) return m + " 分鐘前";
    const h = Math.round(m / 60); if (h < 24) return h + " 小時前";
    return Math.round(h / 24) + " 天前";
  }
  function el(tag, attrs, text) {
    const e = document.createElement(tag);
    if (attrs) for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    return e;
  }
  function svg(tag, attrs, text) {
    const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
    if (attrs) for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    return e;
  }
  function banner(kind, msg) {
    const b = document.getElementById("banner");
    if (!b) return; b.className = kind || ""; b.textContent = msg || "";
  }
  function header(feed) {
    const s = document.getElementById("stats"); if (!s) return;
    s.replaceChildren();
    const add = (label, v) => { const sp = el("span", null, label + " "); sp.appendChild(el("b", null, String(v))); s.appendChild(sp); };
    add("bot", feed.counts.total); add("24h 活躍", feed.counts.active24h); add("更新", fmtTime(feed.generatedAt));
  }
  function ticker(feed) {
    const t = document.getElementById("ticker"); if (!t) return;
    const byId = Object.fromEntries(feed.bots.map(b => [b.id, b]));
    t.replaceChildren();
    if (!feed.events.length) { t.appendChild(el("span", null, "最近 7 天沒有動態")); return; }
    for (const e of feed.events) {
      const b = byId[e.bot]; if (!b) continue;
      t.appendChild(el("span", null, "● " + b.name + " 有新動態 · " + ago(e.t)));
    }
  }
  async function load(render) {
    try {
      const url = C.FEED_URL + "?t=" + Math.floor(Date.now() / 60000);
      const r = await fetch(url, { cache: "no-store", credentials: "omit" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      const feed = await r.json();
      if (!valid(feed)) throw new Error("bad feed");
      const ageMin = (Date.now() - feed.generatedAtMs) / 60000;
      if (ageMin > C.STALE_AFTER_MIN) banner("stale", "資料已經 " + Math.round(ageMin) + " 分鐘沒更新（最後更新 " + fmtTime(feed.generatedAt) + "）");
      else banner("", "");
      header(feed); ticker(feed); render(feed);
    } catch (err) {
      banner("error", "目前讀不到 bot 資料，稍後會自動重試。");
    }
  }
  function start(render) {
    document.title = C.TITLE;
    const h = document.getElementById("title"); if (h) h.textContent = C.TITLE;
    load(render); setInterval(() => load(render), C.POLL_MS);
  }
  window.BotMap = { start, el, svg, fmtTime, ago, STATES };
})();
