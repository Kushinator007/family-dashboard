// Development studio: touchscreen and phone side by side, for the production app, proposals and
// the original FamilyFrame (reference instance). Choices persist per browser in localStorage.
(function () {
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const ui = Object.assign({ screensrc: "prod", phonesrc: "prod", preset: "1024x600", orient: "landscape",
                             phonepreset: "390x844", prodpage: "/tasks", refpage: "" },
                           JSON.parse(localStorage.getItem("ff-studio2") || "{}"));
  const save = () => localStorage.setItem("ff-studio2", JSON.stringify(ui));
  // ref = the original (port 8100); fix = the same commit with the proposed visual fixes (8101).
  let ref = { running: false }, fix = { running: false }, prod = { states: {}, phone_pages: [] };
  const target = () => ui.screensrc === "fixes" ? "fixes" : "ref";
  const active = () => ui.screensrc === "fixes" ? fix : ref;
  const comparing = () => ui.screensrc === "compare";
  // In compare mode every control acts on both copies (scenes are matched by name: ids differ).
  const targets = () => comparing() ? ["ref", "fixes"] : [target()];
  const KIND = {
    prod: ["prod", "PRODUCTION · this repo, runs on the Pi"],
    proposal: ["proposal", "PROPOSAL · production page + responsive CSS, dev only"],
    ref: ["ref", "ORIGINAL · pi-display-ui reference instance"],
    fixes: ["proposal", "PROPOSAL · original + visual-fixes patch, dev only"],
    compare: ["ref", "ORIGINAL (left) vs PROPOSAL: original + fixes (right), same screen and settings"],
  };
  const HINT = {
    prod: "Anton's kiosk page (/display) with demo data.",
    proposal: "Same page, data and scripts, plus one proposed stylesheet. Identical at 1024 × 600; scales elsewhere.",
    ref: "Your original FamilyFrame display, unchanged, from the pinned commit.",
    fixes: "The same commit with docs/proposals/patches/familyframe-visual-fixes.patch applied. Own demo data.",
    compare: "Both at the chosen size. Screen, direction, appearance and events are applied to both copies.",
  };

  function toast(msg, href) {
    const t = $("toast"), a = t.querySelector("a");
    t.querySelector("span").textContent = msg;
    a.hidden = !href; if (href) a.href = href;
    t.classList.add("on");
    clearTimeout(toast.timer); toast.timer = setTimeout(() => t.classList.remove("on"), href ? 9000 : 3500);
  }

  async function call(method, path, body) {
    const r = await fetch(path, { method, headers: body ? { "Content-Type": "application/json" } : {},
                                  body: body ? JSON.stringify(body) : undefined });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.detail || r.statusText);
    return data;
  }
  const refApi = (m, p, b, t) => call(m, "/dev/api/reference" + p + (p.includes("?") ? "&" : "?") + "target=" + (t || target()), b);
  const fail = e => toast("Failed: " + e.message);
  const refAll = (m, p, b) => Promise.all(targets().map(t => refApi(m, p, b, t)));

  // ---------- frames ----------
  function urls() {
    const base = ref.running ? ref.base : null;
    return {
      screen: { prod: "/display", proposal: "/dev/proposals/display", ref: base && base + "/display",
                fixes: fix.running ? fix.base + "/display" : null, compare: base && base + "/display" }[ui.screensrc],
      screen2: comparing() && fix.running ? fix.base + "/display" : null,
      phone: ui.phonesrc === "prod"
        ? (ui.prodpage === "/login" ? "/login" : `/dev/login/${ui.prodpage === "/admin" ? "Admin" : "Alex"}?next=${ui.prodpage}`)
        : base && `/dev/api/reference/phone-login?target=ref&page=${encodeURIComponent(ui.refpage)}`,
    };
  }

  function setFrame(frame, open, url, force) {
    const target = url || "about:blank";
    if (force || frame.dataset.src !== target) { frame.src = target; frame.dataset.src = target; }
    open.href = target;
  }

  function load(force) {
    const u = urls();
    setFrame($("sframe"), $("screenopen"), u.screen, force === "screen");
    $("sbezel2").hidden = !comparing();
    if (comparing()) setFrame($("sframe2"), document.createElement("a"), u.screen2, force === "screen");
    if (comparing()) { $("sbezel").dataset.label = "ORIGINAL"; $("sbezel2").dataset.label = "ORIGINAL + FIXES"; }
    else delete $("sbezel").dataset.label;
    setFrame($("pframe"), $("phoneopen"), u.phone, force === "phone");
    for (const [el, key] of [[$("screenkind"), ui.screensrc], [$("phonekind"), ui.phonesrc]]) {
      el.className = "kind " + KIND[key][0]; el.textContent = KIND[key][1];
    }
    $("screenhint").textContent = HINT[ui.screensrc];
    const onRef = ui.screensrc === "ref" || ui.screensrc === "fixes" || comparing();
    const fixNeeded = (ui.screensrc === "fixes" || comparing()) && !fix.running;
    $("prodsection").hidden = onRef;
    $("refsection").hidden = !(onRef && active().running && !fixNeeded);
    $("refmissing").hidden = !((onRef && (!active().running || fixNeeded)) || (ui.phonesrc === "ref" && !ref.running));
    $("refmissing").querySelector("p").innerHTML = fixNeeded
      ? "The copy with the proposed fixes isn't running. Prepare it once with <code>python scripts/reference.py prepare-fixes</code>, then restart <code>python scripts/dev.py --reference</code>."
      : "Not running. Start the environment with <code>python scripts/dev.py --reference</code> (first time: <code>python scripts/reference.py prepare --source &lt;path-or-git-url&gt;</code>).";
    $("phonehint").innerHTML = ui.phonesrc === "prod"
      ? "Opens signed in as demo user <code>Alex</code> (Admin for the admin page). Password for every demo user: " +
        `<code>${esc(prod.password || "")}</code>.`
      : ref.running ? `Opens signed in as the original's demo admin (<code>${esc(ref.username)}</code> / <code>${esc(ref.password)}</code>, local demo data).` : "";
    renderPhonePages();
    layout();
  }

  function layout() {
    let [w, h] = ui.preset.split("x").map(Number);
    if (ui.orient === "portrait") [w, h] = [Math.min(w, h), Math.max(w, h)];
    const stage = $("screenstage"), n = comparing() ? 2 : 1;
    const s = Math.min((stage.clientWidth - 28 * n - 14 * (n - 1)) / (w * n), (stage.clientHeight - 28) / h, 1);
    for (const [scr, bez] of [[$("sscreen"), $("sbezel")], [$("sscreen2"), $("sbezel2")]]) {
      scr.style.width = w + "px"; scr.style.height = h + "px"; scr.style.transform = `scale(${s})`;
      bez.style.width = w * s + "px"; bez.style.height = h * s + "px";
    }
    $("screeninfo").textContent = `${w} × ${h} · shown at ${Math.round(s * 100)}%`;
    const [pw, ph] = ui.phonepreset.split("x").map(Number);
    $("phone").style.width = pw + 24 + "px"; $("phone").style.height = ph + 24 + "px";
    $("phoneinfo").textContent = `${pw} × ${ph}`;
    document.querySelectorAll("[data-orient]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.orient === ui.orient)));
  }

  function renderPhonePages() {
    const sel = $("phonepage");
    const pages = ui.phonesrc === "prod"
      ? prod.phone_pages.map(p => [p.url, p.label])
      : (ref.phone_pages || []).map(p => [p.hash, p.label]);
    const html = pages.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join("");
    if (sel.dataset.html !== html) { sel.innerHTML = html; sel.dataset.html = html; }
    sel.value = ui.phonesrc === "prod" ? ui.prodpage : ui.refpage;
  }

  // ---------- production ----------
  function renderProd() {
    $("prodstates").innerHTML = Object.entries(prod.states)
      .map(([k, label]) => `<button type="button" data-state="${esc(k)}">${esc(label)}</button>`).join("");
    $("prodstates").querySelectorAll("[data-state]").forEach(b => b.addEventListener("click", async () => {
      try {
        const r = await call("POST", "/dev/api/production/state/" + b.dataset.state);
        toast(r.note || b.textContent);
        load("screen");   // the kiosk page polls slowly (night settings every 5 min); reload to see it now
      } catch (e) { fail(e); }
    }));
  }

  // ---------- original (reference) ----------
  function renderRef() {
    const ref = active();
    const dirs = $("directions");
    if (!ref.running) { dirs.innerHTML = ""; $("scene").innerHTML = ""; $("appearance").innerHTML = ""; return; }
    dirs.innerHTML = Object.entries(ref.directions).map(([k, label]) =>
      `<button type="button" data-dir="${esc(k)}">${esc(label)}</button>`).join("");
    dirs.querySelectorAll("[data-dir]").forEach(b => b.addEventListener("click", () =>
      refAll("POST", "/direction/" + b.dataset.dir).then(() => { toast(b.textContent); refresh(); }).catch(fail)));

    const groups = {};
    for (const s of ref.scenes) (groups[s.group] = groups[s.group] || []).push(s);
    $("scene").innerHTML = Object.entries(groups).map(([g, list]) => `<optgroup label="${esc(g)}">` +
      list.map(s => `<option value="${s.id}">${esc(s.name.replace(/^Review · /, ""))}</option>`).join("") + "</optgroup>").join("");
    const prog = ref.program && ref.program.program;
    const shownId = prog && prog.scenes && prog.scenes[0] && prog.scenes[0].scene && prog.scenes[0].scene.id;
    if (shownId) $("scene").value = shownId;
    const now = ref.now || {};
    $("refnow").innerHTML = now.source === "override"
      ? `Showing <b>${esc($("scene").selectedOptions[0] ? $("scene").selectedOptions[0].textContent : "")}</b>, forced by you.`
      : `Showing <b>${esc(now.label || "")}</b> from ${now.source === "schedule" ? "a schedule" : "the default program"}` +
        (now.night ? " (night)" : "") + ".";

    const opts = ref.appearance_options || {};
    $("appearance").innerHTML = Object.entries(opts).map(([k, values]) =>
      `<label class="field">${esc(k.replace(/_/g, " "))}<select data-app="${esc(k)}">` +
      values.map(v => `<option value='${esc(JSON.stringify(v))}'>${esc(String(v))}</option>`).join("") +
      "</select></label>").join("");
    $("appearance").querySelectorAll("[data-app]").forEach(sel => {
      sel.value = JSON.stringify(ref.appearance[sel.dataset.app]);
      sel.addEventListener("change", () => refAll("POST", "/appearance", { [sel.dataset.app]: JSON.parse(sel.value) })
        .then(() => toast(`${sel.dataset.app} = ${sel.value}`)).catch(fail));
    });
  }

  function showScene(id) {
    if (!comparing()) return refApi("POST", "/show/" + id).then(refresh).catch(fail);
    const name = (ref.scenes.find(s => String(s.id) === String(id)) || {}).name;
    const twin = (fix.scenes || []).find(s => s.name === name);
    if (!twin) {
      toast(`"${name}" doesn't exist in the fixes copy`);
      return refApi("POST", "/show/" + id, undefined, "ref").then(refresh).catch(fail);
    }
    return Promise.all([refApi("POST", "/show/" + id, undefined, "ref"),
                        refApi("POST", "/show/" + twin.id, undefined, "fixes")]).then(refresh).catch(fail);
  }

  async function refresh() {
    try { ref = await refApi("GET", "", undefined, "ref"); } catch (e) { ref = { running: false }; }
    if (ui.screensrc === "fixes" || comparing()) {
      try { fix = await refApi("GET", "", undefined, "fixes"); } catch (e) { fix = { running: false }; }
    }
    renderRef(); load();
  }

  // ---------- wiring ----------
  for (const name of ["screensrc", "phonesrc"]) {
    document.querySelectorAll(`input[name=${name}]`).forEach(r => {
      r.checked = r.value === ui[name];
      r.addEventListener("change", () => { ui[name] = r.value; save(); load(); refresh(); });
    });
  }
  for (const id of ["preset", "phonepreset"]) {
    $(id).value = ui[id];
    $(id).addEventListener("change", () => { ui[id] = $(id).value; save(); layout(); });
  }
  $("phonepage").addEventListener("change", () => {
    ui[ui.phonesrc === "prod" ? "prodpage" : "refpage"] = $("phonepage").value; save(); load();
  });
  document.querySelectorAll("[data-orient]").forEach(b => b.addEventListener("click", () => { ui.orient = b.dataset.orient; save(); layout(); }));
  $("reloadscreen").addEventListener("click", () => load("screen"));
  $("prodreset").addEventListener("click", () => call("POST", "/dev/api/production/reset")
    .then(() => { toast("Demo data reset"); load("screen"); load("phone"); }).catch(fail));
  $("scene").addEventListener("change", () => showScene($("scene").value));
  for (const [id, step] of [["prev", -1], ["next", 1]]) {
    $(id).addEventListener("click", () => {
      const o = [...$("scene").options], i = o.findIndex(x => x.value === $("scene").value);
      showScene(o[(i + step + o.length) % o.length].value);
    });
  }
  $("back").addEventListener("click", () => refAll("POST", "/back").then(refresh).catch(fail));
  $("refreset").addEventListener("click", () => refAll("POST", "/restore-defaults").then(() => { toast("Defaults restored"); refresh(); }).catch(fail));
  document.querySelectorAll("[data-mock]").forEach(b => b.addEventListener("click", () =>
    refAll("POST", "/mock/" + b.dataset.mock).then(() => toast(b.textContent)).catch(fail)));
  document.querySelectorAll("[data-msg]").forEach(b => b.addEventListener("click", () =>
    refAll("POST", "/message/" + b.dataset.msg).then(() => toast(b.textContent + " sent")).catch(fail)));

  // ---------- clean window and screenshots ----------
  function screenSize() {
    let [w, h] = ui.preset.split("x").map(Number);
    if (ui.orient === "portrait") [w, h] = [Math.min(w, h), Math.max(w, h)];
    return [w, h];
  }
  function screenUrls() {
    const u = urls();
    return [[u.screen, comparing() ? "original" : ui.screensrc], [u.screen2, "original-fixes"]].filter(([url]) => url);
  }
  $("cleanwin").addEventListener("click", () => {
    const [w, h] = screenSize();
    screenUrls().forEach(([url], i) =>
      window.open(url, "ff-clean-" + i, `popup,width=${w},height=${h},left=${40 + i * (w + 20)},top=40`));
    toast(`Opened at ${w} × ${h}. Press F11 in that window for fullscreen.`);
  });
  async function shoot(list, w, h) {
    toast("Capturing…");
    try {
      let last;
      for (const [url, label] of list) last = await call("POST", "/dev/api/screenshot", { url, width: w, height: h, label });
      toast(`Saved ${list.length > 1 ? list.length + " screenshots " : ""}in .devoutput/screenshots/`, last.url);
    } catch (e) { fail(e); }
  }
  $("shotscreen").addEventListener("click", () => { const [w, h] = screenSize(); shoot(screenUrls(), w, h); });
  $("shotphone").addEventListener("click", () => {
    const [w, h] = ui.phonepreset.split("x").map(Number);
    const page = ui.phonesrc === "prod" ? ui.prodpage : (ui.refpage || "home");
    shoot([[urls().phone, `phone-${ui.phonesrc}-${page}`]], w, h);
  });
  new ResizeObserver(layout).observe($("screenstage"));

  call("GET", "/dev/api/production").then(p => { prod = p; renderProd(); load(); }).catch(fail);
  refresh();
  setInterval(() => { if (active().running && (ui.screensrc === "ref" || ui.screensrc === "fixes" || comparing())) refresh(); }, 15000);
})();
