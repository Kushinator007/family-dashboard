// Development studio: touchscreen and phone side by side, for production, proposals and the
// reference instance of the original FamilyFrame. Per-window choices persist in localStorage.
(function () {
  const $ = id => document.getElementById(id);
  const ui = Object.assign({ screensrc: "prod", phonesrc: "prod", preset: "1024x600", orient: "landscape",
                             phonepreset: "390x844" }, JSON.parse(localStorage.getItem("ff-studio") || "{}"));
  let ref = { running: false };
  const KIND = {
    prod: ["prod", "PRODUCTION · this repo"],
    proposal: ["proposal", "PROPOSAL · dev-only, not deployed"],
    ref: ["ref", "REFERENCE · original FamilyFrame, not in this repo"],
  };
  const save = () => localStorage.setItem("ff-studio", JSON.stringify(ui));

  async function api(method, path) {
    const r = await fetch("/dev/api/reference" + path, { method });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || r.statusText);
    return data;
  }

  function urls() {
    const base = ref.running ? ref.base : null;
    return {
      screen: { prod: "/display", proposal: "/dev/proposals/clock", ref: base && base + "/display" }[ui.screensrc],
      phone: { prod: "/", ref: base && base + "/app/" }[ui.phonesrc],
    };
  }

  function setKind(el, key) { el.className = "kind " + KIND[key][0]; el.textContent = KIND[key][1]; }

  function load() {
    const u = urls();
    const note = $("refnote");
    const needRef = ui.screensrc === "ref" || ui.phonesrc === "ref";
    note.hidden = !(needRef);
    note.innerHTML = !needRef ? "" : ref.running
      ? `Reference phone app sign-in (local demo data only): <code>${Dev.esc(ref.username)}</code> / <code>${Dev.esc(ref.password)}</code>`
      : "The reference instance isn't running. Start the environment with <code>python scripts/dev.py --reference</code> " +
        "(first time: <code>python scripts/reference.py prepare --source &lt;path-or-git-url&gt;</code>).";
    for (const [frame, open, url] of [[$("sframe"), $("screenopen"), u.screen], [$("pframe"), $("phoneopen"), u.phone]]) {
      const target = url || "about:blank";
      if (frame.dataset.src !== target) { frame.src = target; frame.dataset.src = target; }
      open.href = target;
    }
    setKind($("screenkind"), ui.screensrc);
    setKind($("phonekind"), ui.phonesrc);
    const refOn = ui.screensrc === "ref" || ui.phonesrc === "ref";
    $("refcontrols").classList.toggle("disabled", !(refOn && ref.running));
    $("refmock").hidden = !(refOn && ref.running);
    $("prodmock").hidden = refOn && ref.running;
    layout();
  }

  function layout() {
    let [w, h] = ui.preset.split("x").map(Number);
    if (ui.orient === "portrait") [w, h] = [Math.min(w, h), Math.max(w, h)];
    const stage = $("screenstage");
    const s = Math.min((stage.clientWidth - 28) / w, (stage.clientHeight - 28) / h, 1);
    const scr = $("sscreen");
    scr.style.width = w + "px"; scr.style.height = h + "px"; scr.style.transform = `scale(${s})`;
    $("sbezel").style.width = w * s + "px"; $("sbezel").style.height = h * s + "px";
    $("screeninfo").textContent = `${w} × ${h} · ${Math.round(s * 100)}%`;
    const [pw, ph] = ui.phonepreset.split("x").map(Number);
    const phone = $("phone");
    phone.style.width = pw + 24 + "px"; phone.style.height = ph + 24 + "px";
    $("phoneinfo").textContent = `${pw} × ${ph}`;
    document.querySelectorAll("[data-orient]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.orient === ui.orient)));
  }

  function renderRef() {
    const dirs = $("directions");
    dirs.innerHTML = "";
    if (!ref.running) { $("scene").innerHTML = ""; return; }
    for (const [key, label] of Object.entries(ref.directions)) {
      const b = document.createElement("button");
      b.type = "button"; b.textContent = label; b.dataset.dir = key;
      b.addEventListener("click", () => api("POST", "/direction/" + key).then(refresh).catch(e => alert(e.message)));
      dirs.appendChild(b);
    }
    const sel = $("scene");
    const prog = ref.program && ref.program.program;
    const active = prog && prog.scenes && prog.scenes[0] && prog.scenes[0].scene && prog.scenes[0].scene.id;
    sel.innerHTML = ref.scenes.map(s => `<option value="${s.id}">${Dev.esc(s.name)}</option>`).join("");
    if (active) sel.value = active;
  }

  async function refresh() {
    try { ref = await api("GET", ""); } catch (e) { ref = { running: false }; }
    renderRef(); load();
  }

  // wiring
  for (const id of ["screensrc", "phonesrc", "preset", "phonepreset"]) {
    $(id).value = ui[id];
    $(id).addEventListener("change", () => { ui[id] = $(id).value; save(); load(); });
  }
  document.querySelectorAll("[data-orient]").forEach(b => b.addEventListener("click", () => { ui.orient = b.dataset.orient; save(); layout(); }));
  $("scene").addEventListener("change", () => api("POST", "/show/" + $("scene").value).catch(e => alert(e.message)));
  $("back").addEventListener("click", () => api("POST", "/back").then(refresh));
  document.querySelectorAll("[data-mock]").forEach(b => b.addEventListener("click", () =>
    api("POST", "/mock/" + b.dataset.mock).catch(e => alert(e.message))));
  new ResizeObserver(layout).observe($("screenstage"));
  refresh();
})();
