// Local clock: no server round-trips, keeps working if the network drops.
(function () {
  const clock = document.getElementById("clock");
  const date = document.getElementById("date");
  const timeFmt = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" });
  const dateFmt = new Intl.DateTimeFormat(undefined, { weekday: "long", month: "long", day: "numeric" });
  function tick() {
    const now = new Date();
    // Modes without a clock simply leave these out; the heartbeat below must keep running.
    if (clock && clock.dataset.fmt === "mil") {   // military: 1429
      clock.textContent = String(now.getHours()).padStart(2, "0") + String(now.getMinutes()).padStart(2, "0");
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
  setTimeout(() => location.reload(), 60 * 60 * 1000);
})();
