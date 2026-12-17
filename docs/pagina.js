(function () {
  // ---------------------------------------------------------------- gráficos Plotly, desenhados quando chegam perto
  var config = { displayModeBar: false, responsive: true, scrollZoom: false };

  // Em tela estreita, os nomes das linhas saem do eixo e vão para cima de cada linha, para sobrar largura ao gráfico.
  function adaptar(fig, largura) {
    var meta = fig.layout.meta || {};
    var lay = JSON.parse(JSON.stringify(fig.layout));
    var estreita = largura < 560;
    if (estreita && meta.titulo_curto) {
      if (lay.xaxis && lay.xaxis.title && lay.xaxis.title.text) lay.xaxis.title.text = meta.titulo_curto;
      (lay.annotations || []).forEach(function (a) { if (a.name === "titulo_x") a.text = meta.titulo_curto; });
    }
    // Legenda no topo que quebra em várias linhas na tela estreita: mais espaço acima dos painéis.
    if (estreita && lay.legend && lay.legend.yref === "container" && fig.data.filter(function (t) { return t.showlegend !== false && t.name; }).length > 2)
      lay.margin.t = (lay.margin.t || 50) + 34;
    var acima = estreita && meta.rotulos;
    if (acima) {
      Object.keys(lay).forEach(function (k) { if (/^yaxis\d*$/.test(k)) lay[k].showticklabels = false; });
      lay.margin.l = 8;
      lay.margin.t = (lay.margin.t || 50) + 16;
      lay.height = Math.round(lay.height * 1.25);
      lay.annotations = (lay.annotations || []).concat(meta.rotulos.map(function (r, i) {
        return { text: r, xref: "paper", x: 0, xanchor: "left", yref: "y", y: i - 0.22, yanchor: "bottom",
                 showarrow: false, font: { size: 12, color: "#d5dae1" } };
      }));
      if (!lay.legend || lay.legend.yref !== "container")
        lay.legend = { orientation: "h", x: 0, xanchor: "left", y: 1.02, yanchor: "bottom", font: { size: 11 } };
    }
    var minimo = meta.largura_minima ? (acima ? meta.largura_minima - 170 : meta.largura_minima) : 0;
    return { data: fig.data, layout: lay, minimo: minimo };
  }

  function desenhar(div) {
    if (div.dataset.pronto || !window.Plotly) return;
    div.dataset.pronto = "1";
    var fig = adaptar(JSON.parse(div.nextElementSibling.textContent), div.parentNode.offsetWidth);
    div.style.height = fig.layout.height + "px";
    div.style.minWidth = fig.minimo ? fig.minimo + "px" : "";
    Plotly.newPlot(div, fig.data, fig.layout, config);
  }
  var divs = document.querySelectorAll(".grafico-plotly");
  if (!("IntersectionObserver" in window)) {
    divs.forEach(desenhar);
  } else {
    var obs = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (e) {
        if (e.isIntersecting && e.target.offsetWidth) { desenhar(e.target); obs.unobserve(e.target); }
      });
    }, { rootMargin: "300px 0px" });
    divs.forEach(function (d) { obs.observe(d); });
  }

  // ---------------------------------------------------------------- link para um bloco recolhido: abre o bloco
  function irParaAlvo() {
    if (!location.hash) return;
    var alvo = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (!alvo) return;
    var d = alvo.closest("details");
    if (d) d.open = true;
    alvo.scrollIntoView();
  }
  window.addEventListener("hashchange", irParaAlvo);
  irParaAlvo();

  // ---------------------------------------------------------------- sumário: destaca a seção que está na tela
  var links = document.querySelectorAll(".sumario a");
  if (links.length && "IntersectionObserver" in window) {
    var porId = {};
    links.forEach(function (a) { porId[decodeURIComponent(a.getAttribute("href").slice(1))] = a; });
    var obsSecao = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (e) {
        if (!e.isIntersecting) return;
        links.forEach(function (a) { a.classList.remove("ativo"); });
        var a = porId[e.target.id];
        if (a) a.classList.add("ativo");
      });
    }, { rootMargin: "-15% 0px -75% 0px" });
    document.querySelectorAll("main h1[id], main h2[id]").forEach(function (h) { obsSecao.observe(h); });
  }
})();
