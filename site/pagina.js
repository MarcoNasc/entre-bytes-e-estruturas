// Desenha cada gráfico Plotly quando ele chega perto da tela (são vários, e os que estão dentro de blocos fechados só
// têm largura depois de abertos).
(function () {
  var config = { displayModeBar: false, responsive: true, scrollZoom: false };

  // Em tela estreita, os nomes das linhas saem do eixo e vão para cima de cada linha, para sobrar largura ao gráfico.
  function adaptar(fig, largura) {
    var meta = fig.layout.meta || {};
    if (largura >= 560 || !meta.rotulos) return fig;
    var lay = JSON.parse(JSON.stringify(fig.layout));
    lay.yaxis.showticklabels = false;
    lay.margin.l = 8;
    lay.height = Math.round(lay.height * 1.25);
    lay.annotations = (lay.annotations || []).concat(meta.rotulos.map(function (r, i) {
      return { text: r, xref: "paper", x: 0, xanchor: "left", yref: "y", y: i - 0.22, yanchor: "bottom",
               showarrow: false, font: { size: 12, color: "#d5dae1" } };
    }));
    if (meta.titulo_curto) lay.xaxis.title.text = meta.titulo_curto;
    lay.legend = { orientation: "h", x: 0, xanchor: "left", y: 1.02, yanchor: "bottom", font: { size: 11 } };
    return { data: fig.data, layout: lay };
  }

  function desenhar(div) {
    if (div.dataset.pronto || !window.Plotly) return;
    div.dataset.pronto = "1";
    var fig = adaptar(JSON.parse(div.nextElementSibling.textContent), div.offsetWidth);
    div.style.height = fig.layout.height + "px";
    Plotly.newPlot(div, fig.data, fig.layout, config);
  }
  var divs = document.querySelectorAll(".grafico-plotly");
  if (!("IntersectionObserver" in window)) { divs.forEach(desenhar); return; }
  var obs = new IntersectionObserver(function (entradas) {
    entradas.forEach(function (e) {
      if (e.isIntersecting && e.target.offsetWidth) { desenhar(e.target); obs.unobserve(e.target); }
    });
  }, { rootMargin: "300px 0px" });
  divs.forEach(function (d) { obs.observe(d); });
})();
