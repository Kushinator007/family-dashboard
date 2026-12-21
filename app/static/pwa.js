/* Phone app: registers the service worker, shows an "offline" bar, and holds changes while offline. */
(function () {
  if (location.port === "8090" || location.pathname.startsWith("/admin")) return;  // admin site: not part of the app
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").then(function (reg) {
      if (location.pathname === "/login" && reg.active) reg.active.postMessage("signed-out");
    }).catch(function () {});
  }
  var bar = null;
  function show() {
    if (navigator.onLine) { if (bar) { bar.remove(); bar = null; } return; }
    if (bar) return;
    bar = document.createElement("div");
    bar.className = "offline-bar";
    bar.setAttribute("role", "status");
    bar.textContent = "Offline: showing the last saved copy. Changes need the connection.";
    document.body.prepend(bar);
  }
  window.addEventListener("online", show);
  window.addEventListener("offline", show);
  document.addEventListener("DOMContentLoaded", show);
  // A change sent while offline would fail with a browser error page; keep the form and say why instead.
  document.addEventListener("submit", function (e) {
    if (!navigator.onLine) { e.preventDefault(); show(); alert("You're offline. Try again when the phone has a connection."); }
  }, true);
})();
