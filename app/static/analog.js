// Clock mode: moves the analog hands (digital time and date come from clock.js).
(function () {
  const h = document.getElementById("hand-h"), m = document.getElementById("hand-m"), s = document.getElementById("hand-s");
  function tick() {
    const d = new Date();
    const sec = d.getSeconds(), min = d.getMinutes() + sec / 60, hr = (d.getHours() % 12) + min / 60;
    h.setAttribute("transform", `rotate(${hr * 30})`);
    m.setAttribute("transform", `rotate(${min * 6})`);
    s.setAttribute("transform", `rotate(${sec * 6})`);
  }
  tick();
  setInterval(tick, 1000);
})();
