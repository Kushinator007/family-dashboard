// Clock screen views (docs/DESIGN.md, round 6): Time, Analog, World. The last one picked is remembered on this screen.
(function () {
  const root = document.getElementById("clockviews");
  if (!root) return;
  const tabs = [...root.querySelectorAll(".cv-tabs button")];
  function show(v) {
    if (!["time", "analog", "world"].includes(v)) v = "time";
    root.dataset.view = v;
    tabs.forEach((b) => b.classList.toggle("on", b.dataset.view === v));
    try { localStorage.setItem("clockView", v); } catch (e) {}
  }
  tabs.forEach((b) => b.addEventListener("click", () => show(b.dataset.view)));
  let saved = "time";
  try { saved = localStorage.getItem("clockView") || "time"; } catch (e) {}
  show(saved);
})();
