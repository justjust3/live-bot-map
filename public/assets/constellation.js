(function () {
  "use strict";
  const { el, ago } = window.BotMap;
  const cv = document.getElementById("sky"), ctx = cv.getContext("2d");
  const tip = document.getElementById("tip"), legend = document.getElementById("legend");
  let stars = [], bg = [], feed = null, raf = 0;
  function seed(s) { let h = 2166136261; for (const ch of s) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619); } return () => ((h = Math.imul(h ^ (h >>> 15), 2246822507) >>> 0) / 4294967296); }
  function layout() {
    const dpr = window.devicePixelRatio || 1;
    const W = cv.clientWidth, H = cv.clientHeight;
    cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    bg = Array.from({ length: 220 }, (_, i) => { const r = seed("bg" + i); return { x: r() * W, y: r() * H, s: r() * 1.2, p: r() * 6 }; });
    if (!feed) return;
    const cl = feed.clusters.filter(c => c.count > 0);
    const cols = Math.ceil(Math.sqrt(cl.length * W / H)), rows = Math.ceil(cl.length / cols);
    stars = [];
    cl.forEach((c, i) => {
      const gx = ((i % cols) + .5) * W / cols, gy = (Math.floor(i / cols) + .5) * H / rows;
      const spread = Math.min(W / cols, H / rows) * .36;
      feed.bots.filter(b => b.cluster === c.id).forEach(b => {
        const r = seed(b.id);
        stars.push({ b, c, x: gx + (r() - .5) * 2 * spread, y: gy + (r() - .5) * 2 * spread, ph: r() * 6,
          mag: { active: 4, recent: 3.2, idle: 2.2, dormant: 1.5 }[b.state] });
      });
      stars.push({ label: c.label, c, x: gx, y: gy - spread - 14 });
    });
  }
  function draw(t) {
    const W = cv.clientWidth, H = cv.clientHeight;
    ctx.clearRect(0, 0, W, H);
    for (const s of bg) { ctx.globalAlpha = .3 + .3 * Math.sin(t / 900 + s.p); ctx.fillStyle = "#fff"; ctx.fillRect(s.x, s.y, s.s, s.s); }
    ctx.globalAlpha = 1;
    const byC = {};
    for (const s of stars) if (s.b) (byC[s.c.id] = byC[s.c.id] || []).push(s);
    for (const id in byC) { // constellation lines: nearest-neighbour chain
      const arr = byC[id].slice().sort((a, b) => a.x - b.x);
      ctx.strokeStyle = arr[0].c.color; ctx.globalAlpha = .25; ctx.beginPath();
      arr.forEach((s, i) => i ? ctx.lineTo(s.x, s.y) : ctx.moveTo(s.x, s.y)); ctx.stroke();
    }
    for (const s of stars) {
      if (s.label) { ctx.globalAlpha = .9; ctx.fillStyle = s.c.color; ctx.font = "bold 14px sans-serif"; ctx.textAlign = "center"; ctx.fillText(s.label, s.x, s.y); continue; }
      const tw = s.b.state === "active" ? .6 + .4 * Math.sin(t / 300 + s.ph) : .85;
      ctx.globalAlpha = tw; ctx.fillStyle = s.c.color;
      ctx.shadowColor = s.c.color; ctx.shadowBlur = s.mag * 4;
      ctx.beginPath(); ctx.arc(s.x, s.y, s.mag, 0, Math.PI * 2); ctx.fill(); ctx.shadowBlur = 0;
    }
    ctx.globalAlpha = 1;
    raf = requestAnimationFrame(draw);
  }
  cv.addEventListener("mousemove", e => {
    const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    const hit = stars.find(s => s.b && Math.hypot(s.x - x, s.y - y) < 10);
    if (!hit) { tip.style.display = "none"; return; }
    tip.textContent = hit.b.name + " · " + hit.c.label + " · " + ago(hit.b.lastActiveAt);
    tip.style.display = "block"; tip.style.left = e.clientX + 12 + "px"; tip.style.top = e.clientY + 12 + "px";
  });
  window.addEventListener("resize", layout);
  function render(f) {
    feed = f; layout();
    legend.replaceChildren(el("div", null, "星星越亮 = 越近有動態；滑過看名字"));
    if (!raf) raf = requestAnimationFrame(draw);
  }
  window.BotMap.start(render);
})();
