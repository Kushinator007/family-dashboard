// Timed-reminder pop-up: htmx loads #alerts every 20 s. When a new reminder appears, wake the
// screen (night mode) and play a soft chime; repeat the chime every 2 minutes while it's showing.
(function () {
  const box = document.getElementById("alerts");
  let shownIds = "", lastChime = 0, ctx = null;

  function chime() {
    try {
      ctx = ctx || new (window.AudioContext || window.webkitAudioContext)();
      [659.25, 783.99, 1046.5].forEach((f, i) => {
        const o = ctx.createOscillator(), g = ctx.createGain(), t = ctx.currentTime + i * 0.35;
        o.type = "sine"; o.frequency.value = f;
        g.gain.setValueAtTime(0.0001, t);
        g.gain.exponentialRampToValueAtTime(0.25, t + 0.03);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 1.2);
        o.connect(g).connect(ctx.destination); o.start(t); o.stop(t + 1.3);
      });
    } catch (e) { /* no audio device: the pop-up still shows */ }
    lastChime = Date.now();
  }

  function check() {
    const overlay = box.querySelector(".alert-overlay");
    const ids = overlay ? overlay.dataset.ids : "";
    if (ids && (ids !== shownIds || Date.now() - lastChime > 2 * 60 * 1000)) chime();
    shownIds = ids;
  }

  new MutationObserver(check).observe(box, { childList: true, subtree: true });
  setInterval(check, 30 * 1000);
})();
