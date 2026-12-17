// Dock (docs/DESIGN.md): when it's hidden, a tap on the bottom edge shows it for 10 seconds.
(function () {
  const peek = document.getElementById("dock-peek");
  if (!peek) return;
  let timer;
  peek.addEventListener("click", () => {
    document.body.classList.add("dock-peeking");
    clearTimeout(timer);
    timer = setTimeout(() => document.body.classList.remove("dock-peeking"), 10 * 1000);
  });
})();
