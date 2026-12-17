// Touchscreen simulator. Screen size/scale are per-window (localStorage and URL);
// panel, network and system state are the shared simulated hardware on the server.
(function () {
  const $ = id => document.getElementById(id);
  const stage = $("stage"), bezel = $("bezel"), screen = $("screen"), frame = $("frame");
  const params = new URLSearchParams(location.search);
  const saved = JSON.parse(localStorage.getItem("ff-sim") || "{}");
  const ui = Object.assign({ preset: "1024x600", w: 1024, h: 600, scale: "fit", showtouch: true }, saved);
  if (params.has("w") && params.has("h")) Object.assign(ui, { preset: "custom", w: +params.get("w"), h: +params.get("h") });
  if (params.has("scale")) ui.scale = params.get("scale");
  let hw = null;
  let rebootTimer = null;

  function save() { localStorage.setItem("ff-sim", JSON.stringify(ui)); }

  function viewport() {
    const big = Math.max(ui.w, ui.h), small = Math.min(ui.w, ui.h);
    const portrait = hw && hw.display.orientation === "portrait";
    return portrait ? [small, big] : [big, small];
  }

  function layout() {
    const [vw, vh] = viewport();
    screen.style.width = vw + "px";
    screen.style.height = vh + "px";
    const pad = 28; // bezel padding, both sides
    const availW = stage.clientWidth - pad - 16, availH = stage.clientHeight - pad - 48;
    const s = ui.scale === "fit" ? Math.min(availW / vw, availH / vh, 1) : +ui.scale;
    screen.style.transform = `scale(${s})`;
    bezel.style.width = vw * s + "px";
    bezel.style.height = vh * s + "px";
    $("sizeinfo").textContent = `Viewport ${vw} × ${vh} CSS px, shown at ${Math.round(s * 100)}%.`;
    $("statusline").textContent = `${vw} × ${vh} · ${hw ? hw.display.orientation : ""} · ${Math.round(s * 100)}%` +
      (hw ? ` · Wi-Fi ${hw.wifi.connected ? hw.wifi.ssid : "off"} · internet ${hw.internet ? "on" : "off"} · hardware SIMULATED` : "");
  }

  // ---- controls bound to local UI state ---------------------------------
  const preset = $("preset");
  preset.value = [...preset.options].some(o => o.value === ui.preset) ? ui.preset : "custom";
  $("customsize").hidden = preset.value !== "custom";
  $("cw").value = ui.w; $("ch").value = ui.h;
  preset.addEventListener("change", () => {
    ui.preset = preset.value;
    $("customsize").hidden = preset.value !== "custom";
    if (preset.value !== "custom") [ui.w, ui.h] = preset.value.split("x").map(Number);
    else { ui.w = +$("cw").value; ui.h = +$("ch").value; }
    save(); layout();
  });
  ["cw", "ch"].forEach(id => $(id).addEventListener("input", () => {
    ui.w = +$("cw").value || 200; ui.h = +$("ch").value || 200; save(); layout();
  }));
  $("scale").value = ui.scale;
  $("scale").addEventListener("change", e => { ui.scale = e.target.value; save(); layout(); });
  $("showtouch").checked = ui.showtouch;
  $("showtouch").addEventListener("change", e => { ui.showtouch = e.target.checked; save(); });
  $("reload").addEventListener("click", () => frame.contentWindow.location.reload());
  $("fullscreen").addEventListener("click", () => stage.requestFullscreen && stage.requestFullscreen());

  function setClean(on) {
    document.body.classList.toggle("clean", on);
    const u = new URL(location.href);
    on ? u.searchParams.set("clean", "1") : u.searchParams.delete("clean");
    history.replaceState(null, "", u);
    requestAnimationFrame(layout);
  }
  $("clean").addEventListener("click", () => setClean(true));
  $("exitclean").addEventListener("click", () => setClean(false));
  addEventListener("keydown", e => { if (e.key === "Escape") setClean(false); });
  if (params.get("clean") === "1") setClean(true);
  new ResizeObserver(layout).observe(stage);

  // ---- touch visualisation (the iframe is same-origin) -------------------
  function attachTouches() {
    const doc = frame.contentDocument;
    if (!doc) return;
    doc.addEventListener("pointerdown", e => {
      if (!ui.showtouch) return;
      const dot = document.createElement("span");
      dot.className = "touch";
      dot.style.left = e.clientX + "px";
      dot.style.top = e.clientY + "px";
      $("touches").appendChild(dot);
      setTimeout(() => dot.remove(), 600);
    });
  }
  frame.addEventListener("load", attachTouches);

  // ---- simulated hardware -------------------------------------------------
  async function patch(changes) { render(await Dev.api("PATCH", "", changes)); }

  document.querySelectorAll("[data-orient]").forEach(b =>
    b.addEventListener("click", () => patch({ display: { orientation: b.dataset.orient } })));
  $("brightness").addEventListener("input", e => patch({ display: { brightness_pct: +e.target.value } }));
  $("sleep").addEventListener("click", () => patch({ display: { power: "off" } }));
  $("wake").addEventListener("click", () => patch({ display: { power: "on" } }));
  $("off").addEventListener("pointerdown", () => {
    if (hw && hw.capabilities.touch && hw.power === "running") patch({ display: { power: "on" } });
  });
  document.querySelectorAll("[data-path]").forEach(el => el.addEventListener("change", () => {
    const v = el.type === "checkbox" ? el.checked : Number(el.value);
    patch(Dev.nest(el.dataset.path, v)).catch(err => alert(err.message));
  }));
  $("join").addEventListener("click", async () => {
    const r = await Dev.api("POST", "/wifi/connect", { ssid: $("ssid").value, password: $("wifipw").value });
    $("joinresult").textContent = r.ok ? `Joined ${$("ssid").value} (simulated).` : `Failed: ${r.error} (simulated).`;
    render(await Dev.api("GET"));
  });
  document.querySelectorAll("[data-power]").forEach(b => b.addEventListener("click", async () => {
    render(await Dev.api("POST", "/power/" + b.dataset.power));
  }));
  $("hwreset").addEventListener("click", async () => render(await Dev.api("POST", "/reset")));

  function render(s) {
    if (!s) return;
    hw = s;
    document.querySelectorAll("[data-path]").forEach(el => {
      if (el === document.activeElement) return;
      const v = Dev.get(s, el.dataset.path);
      if (el.type === "checkbox") el.checked = !!v; else el.value = v;
    });
    document.querySelectorAll("[data-orient]").forEach(b =>
      b.setAttribute("aria-pressed", String(b.dataset.orient === s.display.orientation)));
    const b = s.display.brightness_pct;
    if (document.activeElement !== $("brightness")) $("brightness").value = b;
    $("brightout").textContent = b + "%";
    $("dim").style.opacity = ((100 - b) / 100) * 0.85;
    $("brightnote").textContent = s.capabilities.brightness_control ? "" :
      "Software brightness is marked unavailable (the current HDMI panel has none). This previews dimming only.";
    $("off").hidden = !(s.display.power === "off" && s.power === "running");
    const ssid = $("ssid");
    if (ssid.options.length !== s.wifi_networks.length) {
      ssid.innerHTML = s.wifi_networks.map(n =>
        `<option value="${Dev.esc(n.ssid)}">${Dev.esc(n.ssid)} (${n.signal_pct}%${n.secure ? ", secured" : ""})</option>`).join("");
    }
    const notice = $("powernotice");
    notice.hidden = s.power === "running";
    if (s.power === "rebooting") {
      $("powertext").textContent = "Rebooting… (simulated)";
      if (!rebootTimer) rebootTimer = setTimeout(async () => {
        rebootTimer = null;
        render(await Dev.api("POST", "/power/power_on"));
        frame.contentWindow.location.reload();
      }, 3000);
    } else if (s.power === "shut_down") {
      $("powertext").textContent = "Shut down (simulated). Press “Power on”.";
    }
    $("raw").textContent = JSON.stringify(s, null, 2);
    layout();
  }

  Dev.pollHardware(render);
  layout();
})();
