// Rotating photo wallpaper. Photos come from the phones' Photos tab (/display/photos.json).
// Preloads each photo before fading it in, so a slow decode never shows a half-drawn image.
(function () {
  const EVERY_MS = 5 * 60 * 1000;
  const layers = [document.getElementById("bg-a"), document.getElementById("bg-b")];
  let front = 0, index = -1, list = [];

  async function refreshList() {
    try {
      const album = document.body.dataset.album || "background";
      const r = await fetch("/display/photos.json?album=" + album, { cache: "no-store" });
      if (r.ok) list = (await r.json()).photos || [];
    } catch (e) { /* keep the old list if the app is restarting */ }
  }

  function show(photo) {
    const url = photo.url;
    const img = new Image();
    img.onload = () => {
      const back = layers[1 - front];
      back.style.backgroundImage = 'url("' + url + '")';
      back.style.backgroundSize = photo.fit === "fill" ? "cover" : "contain";
      back.classList.add("on");
      const blur = document.getElementById("bg-blur");  // photo mode: soft blurred fill behind letterboxed photos
      if (blur) blur.style.backgroundImage = photo.fit === "fill" ? "none" : 'url("' + url + '")';
      layers[front].classList.remove("on");
      front = 1 - front;
      document.body.classList.add("has-photo");
    };
    img.src = url;
  }

  async function next() {
    await refreshList();
    if (!list.length) {
      layers.forEach((l) => l.classList.remove("on"));
      document.body.classList.remove("has-photo");
      return;
    }
    const prev = list[index];
    index = (index + 1) % list.length;
    // A single photo stays put: don't re-fade the same picture every interval.
    if (list.length === 1 && prev && prev.url === list[0].url && document.body.classList.contains("has-photo")) return;
    show(list[index]);
  }

  // Interval comes from Settings (night.js loads /display/config.json and announces it).
  let timer = setInterval(next, EVERY_MS), everyMs = EVERY_MS;
  document.addEventListener("dashboard-config", (e) => {
    const ms = (e.detail.photo_minutes || 5) * 60 * 1000;
    if (ms !== everyMs) { everyMs = ms; clearInterval(timer); timer = setInterval(next, everyMs); }
  });
  next();
})();
