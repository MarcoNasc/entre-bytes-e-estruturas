// As miniaturas só se movem enquanto estão na tela.
(function () {
  if (!("IntersectionObserver" in window)) return;
  var olho = new IntersectionObserver(function (es) {
    es.forEach(function (e) { e.target.classList.toggle("parada", !e.isIntersecting); });
  });
  document.querySelectorAll(".mini-quadro").forEach(function (m) { olho.observe(m); });
})();
