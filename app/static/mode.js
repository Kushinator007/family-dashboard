// Switches the screen when an admin picks another mode: checks every 10 s and reloads on change.
(function () {
  const current = document.body.dataset.mode;
  // Pages with data-reload (Home's cards) refresh their data every N seconds; inline scripts are blocked by CSP.
  const every = parseInt(document.body.dataset.reload || "0", 10);
  if (every > 0) setTimeout(() => window.safeReload(), every * 1000);
  setInterval(async () => {
    try {
      const r = await fetch("/display/mode.json", { cache: "no-store" });
      if (!r.ok) return;
      const { mode } = await r.json();
      if (mode && mode !== current) location.reload();
    } catch (e) { /* app restarting; try again next time */ }
  }, 10 * 1000);
})();
