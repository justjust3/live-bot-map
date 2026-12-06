(function () {
  "use strict";
  const { svg } = window.BotMap;
  const root = document.getElementById("map");
  const q = document.getElementById("q");
  let nodes = [];
  function applySearch() {
    const term = (q.value || "").trim().toLowerCase();
    for (const n of nodes) n.g.classList.toggle("dim", !!term && !n.name.toLowerCase().includes(term));
  }
  q.addEventListener("input", applySearch);
  function render(feed) {
    const W = root.clientWidth || 1200, H = root.clientHeight || 800;
    root.setAttribute("viewBox", `0 0 ${W} ${H}`);
    root.replaceChildren(); nodes = [];
    const clusters = feed.clusters.filter(c => c.count > 0);
    const cx = W / 2, cy = H / 2, R = Math.min(W, H) * 0.33;
    const layer = svg("g");
    root.appendChild(layer);
    clusters.forEach((c, i) => {
      const a = (i / clusters.length) * Math.PI * 2 - Math.PI / 2;
      const hx = cx + Math.cos(a) * R * (W > H ? 1.25 : 1), hy = cy + Math.sin(a) * R;
      const members = feed.bots.filter(b => b.cluster === c.id);
      const orbit = Math.max(55, Math.min(115, 22 + members.length * 10));
      layer.appendChild(svg("line", { x1: cx, y1: cy, x2: hx, y2: hy, stroke: c.color, "stroke-opacity": .18 }));
      layer.appendChild(svg("circle", { cx: hx, cy: hy, r: orbit, fill: "none", stroke: c.color, "stroke-opacity": .25, "stroke-dasharray": "3 5" }));
      const hub = svg("g");
      hub.appendChild(svg("circle", { cx: hx, cy: hy, r: 26, fill: c.color, "fill-opacity": .22, stroke: c.color }));
      hub.appendChild(svg("text", { x: hx, y: hy + 5, "text-anchor": "middle", class: "hub-label" }, c.label));
      const spin = svg("g");
      const dur = 120 + i * 17;
      spin.appendChild(svg("animateTransform", { attributeName: "transform", type: "rotate", from: `0 ${hx} ${hy}`, to: `${i % 2 ? -360 : 360} ${hx} ${hy}`, dur: dur + "s", repeatCount: "indefinite" }));
      members.forEach((b, j) => {
        const ba = (j / members.length) * Math.PI * 2;
        const bx = hx + Math.cos(ba) * orbit, by = hy + Math.sin(ba) * orbit;
        const g = svg("g", { class: "bot" });
        const r = b.state === "active" ? 7 : b.state === "recent" ? 6 : 4.5;
        if (b.state === "active" || b.state === "recent") g.appendChild(svg("circle", { cx: bx, cy: by, r, fill: c.color, class: "pulse" }));
        g.appendChild(svg("circle", { cx: bx, cy: by, r, fill: c.color, "fill-opacity": b.state === "dormant" ? .35 : 1 }));
        const t = svg("text", { x: bx, y: by - 10, "text-anchor": "middle", class: "bot-label" }, b.name.length > 14 ? b.name.slice(0, 13) + "…" : b.name);
        // counter-rotate labels so they stay upright
        t.appendChild(svg("animateTransform", { attributeName: "transform", type: "rotate", from: `0 ${bx} ${by - 10}`, to: `${i % 2 ? 360 : -360} ${bx} ${by - 10}`, dur: dur + "s", repeatCount: "indefinite" }));
        g.appendChild(t);
        g.appendChild(svg("title", null, `${b.name} · ${window.BotMap.STATES[b.state]}`));
        spin.appendChild(g);
        nodes.push({ g, name: b.name });
      });
      layer.appendChild(spin);
      layer.appendChild(hub);
    });
    const core = svg("g");
    core.appendChild(svg("circle", { cx, cy, r: 34, fill: "#1b2340", stroke: "#3b4a7a" }));
    core.appendChild(svg("text", { x: cx, y: cy - 2, "text-anchor": "middle", class: "hub-label" }, String(feed.counts.total)));
    core.appendChild(svg("text", { x: cx, y: cy + 15, "text-anchor": "middle", class: "bot-label" }, "個 bot"));
    layer.appendChild(core);
    applySearch();
  }
  window.BotMap.start(render);
})();
