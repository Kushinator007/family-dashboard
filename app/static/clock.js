// Local clock: no server round-trips, keeps working if the network drops.
// Reload only when the app answers: a blind reload while it restarts (deploy, crash) or the network is down
// would replace the screen with the browser's error page. If it doesn't answer, keep the current page and retry.
window.safeReload = function safeReload(retryMs) {
  fetch("/healthz", { cache: "no-store" })
    .then(r => { if (r.ok) location.reload(); else throw new Error(r.status); })
    .catch(() => setTimeout(() => window.safeReload(retryMs), retryMs || 30 * 1000));
};

(function () {
  const clock = document.getElementById("clock");
  const date = document.getElementById("date");
  const timeFmt = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" });
  const dateFmt = new Intl.DateTimeFormat(undefined, { weekday: "long", month: "long", day: "numeric" });
  const W = {"0":160,"1":56,"2":112,"3":100,"4":110,"5":104,"6":108,"7":104,"8":104,"9":108,":":44};   // digit widths, viewBox units (height 160)
  function digits(t) {
    return t.split("").map(ch => { const id = ch === ":" ? "c" : ch;
      return `<svg class="hd-g" viewBox="0 0 ${W[ch]} 160" style="aspect-ratio:${W[ch]}/160"><use href="#hd${id}"/></svg>`; }).join("");
  }
  function tick() {
    const now = new Date();
    // Modes without a clock simply leave these out; the heartbeat below must keep running.
    if (clock && clock.dataset.fmt === "digits") {   // Home: 24-hour 00:00 drawn with SVG digits
      const t = String(now.getHours()).padStart(2, "0") + ":" + String(now.getMinutes()).padStart(2, "0");
      if (clock.dataset.t !== t) { clock.dataset.t = t; clock.setAttribute("aria-label", t); clock.innerHTML = digits(t); }
    } else if (clock) clock.textContent = timeFmt.format(now);
    if (date) date.textContent = dateFmt.format(now);
  }
  tick();
  setInterval(tick, 1000);
  // Tell the app the screen is alive; the kiosk watchdog restarts Chromium if this stops.
  function ping() { fetch("/api/v1/display/ping", { method: "POST" }).catch(() => {}); }
  ping();
  setInterval(ping, 30 * 1000);
  // Reload hourly so a deployed update shows without touching the Pi.
  setTimeout(() => window.safeReload(), 60 * 60 * 1000);
})();
