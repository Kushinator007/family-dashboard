// Shared helpers for the development pages. Never loaded by /display.
window.Dev = (function () {
  async function api(method, path, body) {
    const r = await fetch("/dev/api/hardware" + (path || ""), {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || r.statusText);
    return data;
  }

  // Poll the shared simulated state so every open window stays in step.
  function pollHardware(cb, ms) {
    let stopped = false;
    async function tick() {
      try { cb(await api("GET")); } catch (e) { cb(null, e); }
      if (!stopped) setTimeout(tick, ms || 1500);
    }
    tick();
    return () => { stopped = true; };
  }

  function get(obj, path) {
    return path.split(".").reduce((o, k) => (o == null ? undefined : o[k]), obj);
  }

  // "wifi.connected", true -> {wifi: {connected: true}}
  function nest(path, value) {
    const keys = path.split(".");
    const out = {};
    keys.reduce((o, k, i) => (o[k] = i === keys.length - 1 ? value : {}), out);
    return out;
  }

  function esc(v) {
    return String(v).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  }

  function summaryHtml(s) {
    if (!s) return "Server not reachable.";
    const on = b => (b ? "yes" : "no");
    const rows = [
      ["Source", s.source === "simulated" ? "Simulated (not real readings)" : s.source],
      ["Power", s.power],
      ["Screen", `${s.display.power}, ${s.display.brightness_pct}% brightness, ${s.display.orientation}`],
      ["Wi-Fi", s.wifi.connected ? `${s.wifi.ssid} (${s.wifi.signal_pct}%)` : "disconnected"],
      ["Internet", on(s.internet)],
      ["Tailscale", on(s.tailscale.connected)],
      ["CPU temperature", `${s.cpu_temp_c} °C`],
      ["Memory", `${s.memory_used_mb} / ${s.memory_total_mb} MB`],
      ["Storage free", `${s.storage_free_gb} / ${s.storage_total_gb} GB`],
      ["Uptime", `${Math.floor(s.uptime_s / 3600)} h ${Math.floor((s.uptime_s % 3600) / 60)} min`],
    ];
    return "<dl>" + rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("") + "</dl>";
  }

  return { api, pollHardware, get, nest, esc, summaryHtml };
})();
