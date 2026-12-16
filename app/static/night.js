// Night mode: dims the screen during the hours set on the phones' Settings page.
// A tap while dimmed only wakes the screen (it doesn't tick anything); it dims again after a minute.
(function () {
  const layer = document.getElementById("night");
  let cfg = { night_enabled: false, night_start: "22:00", night_end: "06:30" };
  let awakeUntil = 0;

  const minutes = (hhmm) => { const [h, m] = hhmm.split(":").map(Number); return h * 60 + m; };

  function isNight() {
    if (!cfg.night_enabled) return false;
    const d = new Date(), now = d.getHours() * 60 + d.getMinutes();
    const s = minutes(cfg.night_start), e = minutes(cfg.night_end);
    if (s === e) return false;
    return s < e ? now >= s && now < e : now >= s || now < e;
  }

  function apply() {
    layer.style.opacity = "";
    layer.hidden = !(isNight() && Date.now() > awakeUntil);
    if (!layer.hidden && cfg.night_dim) layer.style.opacity = String(cfg.night_dim / 100);
  }

  async function load() {
    try {
      const r = await fetch("/display/config.json", { cache: "no-store" });
      if (r.ok) {
        cfg = await r.json();
        window.dashboardConfig = cfg;
        document.dispatchEvent(new CustomEvent("dashboard-config", { detail: cfg }));
      }
    } catch (e) { /* keep last settings */ }
    apply();
  }

  layer.addEventListener("click", (ev) => { ev.stopPropagation(); awakeUntil = Date.now() + 60 * 1000; apply(); });
  load();
  setInterval(load, 5 * 60 * 1000);
  setInterval(apply, 15 * 1000);
})();
