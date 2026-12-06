(function () {
  "use strict";
  const { el, ago, fmtTime, STATES } = window.BotMap;
  const root = document.getElementById("list");
  const q = document.getElementById("q");
  let last = null;
  q.addEventListener("input", () => last && render(last));
  function render(feed) {
    last = feed;
    const term = (q.value || "").trim().toLowerCase();
    root.replaceChildren();
    let shown = 0;
    for (const c of feed.clusters) {
      const bots = feed.bots.filter(b => b.cluster === c.id && (!term || b.name.toLowerCase().includes(term)));
      if (!bots.length) continue;
      const g = el("section", { class: "group" });
      const h = el("h2");
      const dot = el("span", { class: "dot" }); dot.style.background = c.color;
      h.append(dot, document.createTextNode(c.label + "（" + bots.length + "）"));
      g.appendChild(h);
      const cards = el("div", { class: "cards" });
      bots.sort((a, b) => (b.lastActiveAt || "").localeCompare(a.lastActiveAt || ""));
      for (const b of bots) {
        const card = el("div", { class: "card" }); card.style.setProperty("--c", c.color);
        card.appendChild(el("div", { class: "n" }, b.name));
        const m = el("div", { class: "m" });
        m.appendChild(el("span", { class: "badge s-" + b.state }, STATES[b.state]));
        m.appendChild(document.createTextNode(ago(b.lastActiveAt)));
        m.title = fmtTime(b.lastActiveAt);
        card.appendChild(m);
        cards.appendChild(card); shown++;
      }
      g.appendChild(cards); root.appendChild(g);
    }
    if (!shown) root.appendChild(el("div", { class: "empty" }, "找不到符合的 bot"));
  }
  window.BotMap.start(render);
})();
