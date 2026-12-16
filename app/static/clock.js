// Local clock: no server round-trips, keeps working if the network drops.
(function () {
  const clock = document.getElementById("clock");
  const date = document.getElementById("date");
  const timeFmt = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" });
  const dateFmt = new Intl.DateTimeFormat(undefined, { weekday: "long", month: "long", day: "numeric" });
  function tick() {
    const now = new Date();
    clock.textContent = timeFmt.format(now);
    date.textContent = dateFmt.format(now);
  }
  tick();
  setInterval(tick, 1000);
  // Reload hourly so a deployed update shows without touching the Pi.
  setTimeout(() => location.reload(), 60 * 60 * 1000);
})();
