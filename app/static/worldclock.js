// Clock mode (docs/DESIGN.md): world clocks, and the timer/stopwatch shared with the phones.
(function () {
  // World clocks: local formatting only, once a second.
  const cities = [...document.querySelectorAll(".city")].map((el) => ({
    time: el.querySelector(".city-time"), day: el.querySelector(".city-day"), off: el.querySelector(".city-off"),
    fmt: new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit", timeZone: el.dataset.tz }),
    hour: new Intl.DateTimeFormat("en-US", { hour: "numeric", hourCycle: "h23", timeZone: el.dataset.tz }),
    zone: new Intl.DateTimeFormat("en-US", { timeZoneName: "shortOffset", timeZone: el.dataset.tz }),
  }));
  function tickCities() {
    const now = new Date();
    for (const c of cities) {
      c.time.textContent = c.fmt.format(now);
      const h = parseInt(c.hour.format(now), 10);
      c.day.textContent = h >= 6 && h < 18 ? "Day ☀" : "Night ☾";
      const z = c.zone.formatToParts(now).find((p) => p.type === "timeZoneName");
      c.off.textContent = z ? z.value.replace("GMT", "UTC") : "";
    }
  }
  tickCities();
  setInterval(tickCities, 1000);

  // Timer and stopwatch: the server holds the state; the screen counts locally between checks.
  const box = document.getElementById("tools");
  if (!box) return;
  const idle = box.querySelector(".tools-idle"), presets = box.querySelector(".tools-presets"), run = box.querySelector(".tools-run");
  const label = run.querySelector(".tool-label"), time = run.querySelector(".tool-time"), actions = run.querySelector(".tool-actions");
  let st = null, base = 0, choosing = false;

  function fmt(sec, tenths) {
    sec = Math.max(0, sec);
    const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = Math.floor(sec % 60);
    const mmss = (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(s).padStart(2, "0");
    return tenths ? mmss + "." + Math.floor((sec * 10) % 10) : mmss;
  }
  function buttons(list) {
    actions.innerHTML = "";
    for (const [text, act] of list) {
      const b = document.createElement("button");
      b.className = "tool-small"; b.textContent = text; b.dataset.act = act;
      actions.appendChild(b);
    }
  }
  let shown = "";
  function render() {
    if (!st) return;
    const elapsed = (Date.now() / 1000) - base;
    let mode = "idle";
    if (st.timer_end) mode = "timer"; else if (st.sw_running || st.sw_elapsed > 0) mode = "sw";
    if (mode === "idle" && choosing) mode = "presets";
    idle.hidden = mode !== "idle"; presets.hidden = mode !== "presets"; run.hidden = !(mode === "timer" || mode === "sw");
    if (mode === "timer") {
      const left = st.timer_left - elapsed;
      box.classList.toggle("done", left <= 0);
      label.textContent = left <= 0 ? "Time's up" : "Timer";
      time.textContent = fmt(left, false);
      const key = left <= 0 ? "t-done" : "t-run";
      if (shown !== key) { buttons(left <= 0 ? [["OK", "timer-cancel"]] : [["Cancel", "timer-cancel"]]); shown = key; }
    } else if (mode === "sw") {
      box.classList.remove("done");
      label.textContent = "Stopwatch";
      time.textContent = fmt(st.sw_elapsed + (st.sw_running ? elapsed : 0), true);
      const key = st.sw_running ? "s-run" : "s-pause";
      if (shown !== key) { buttons(st.sw_running ? [["Pause", "sw-pause"], ["Reset", "sw-reset"]] : [["Resume", "sw-start"], ["Reset", "sw-reset"]]); shown = key; }
    } else { box.classList.remove("done"); shown = ""; }
  }
  function apply(data) { st = data; base = Date.now() / 1000; render(); }
  async function load() {
    try { const r = await fetch("/display/clock/state.json", { cache: "no-store" }); if (r.ok) apply(await r.json()); } catch (e) {}
  }
  async function act(action, minutes) {
    const body = new URLSearchParams({ action, minutes: minutes || "" });
    try { const r = await fetch("/display/clock", { method: "POST", body }); if (r.ok) apply(await r.json()); } catch (e) {}
  }
  box.addEventListener("click", (ev) => {
    const b = ev.target.closest("button");
    if (!b) return;
    if (b.dataset.show) { choosing = b.dataset.show === "presets"; render(); return; }
    choosing = false;
    act(b.dataset.act, b.dataset.min);
  });
  load();
  setInterval(load, 3000);          // pick up timers started from a phone
  setInterval(render, 200);
})();
