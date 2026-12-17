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
    // Títulos de painel longos quebram antes do parêntese, para não encostarem no painel ao lado.
    if (estreita) (lay.annotations || []).forEach(function (a) {
      if (tituloPainel(a) && a.text.indexOf(" (") > 0 && a.text.indexOf("<br>") < 0)
        a.text = a.text.replace(" (", "<br>(");
    });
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
    Plotly.newPlot(div, fig.data, fig.layout, config).then(function () { abrirEspacoLegenda(div, fig.layout); });
  }

  function tituloPainel(a) { return a.yanchor === "bottom" && a.yref === "paper" && a.y >= 1 && typeof a.text === "string"; }

  // Legenda presa ao topo do quadro: se ela quebrou em várias linhas, aumenta a margem de cima até caber a legenda e
  // os títulos dos painéis, sem sobrepor.
  function abrirEspacoLegenda(div, lay) {
    if (!lay.legend || lay.legend.yref !== "container") return;
    var legenda = div.querySelector("g.legend");
    if (!legenda) return;
    var altLegenda = legenda.getBBox().height;
    var linhasTitulo = 0;
    (lay.annotations || []).forEach(function (a) {
      if (tituloPainel(a)) linhasTitulo = Math.max(linhasTitulo, a.text.split("<br>").length);
    });
    var preciso = Math.ceil(altLegenda + 14 + linhasTitulo * 17 + (linhasTitulo ? 8 : 0));
    var atual = lay.margin.t || 50;
    if (preciso <= atual) return;
    var altura = lay.height + (preciso - atual);
    div.style.height = altura + "px";
    Plotly.relayout(div, { "margin.t": preciso, height: altura });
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
  if (links.length) {
    var porId = {};
    links.forEach(function (a) { porId[decodeURIComponent(a.getAttribute("href").slice(1))] = a; });
    var titulos = Array.prototype.filter.call(document.querySelectorAll("main h1[id], main h2[id]"),
                                              function (h) { return porId[h.id]; });
    var marcado = null, pendente = false;
    // a seção atual é a do último título que já passou de 30% da altura da tela
    var marcar = function () {
      pendente = false;
      var linha = window.innerHeight * 0.3, atual = null;
      for (var k = 0; k < titulos.length; k++) {
        if (titulos[k].getBoundingClientRect().top <= linha) atual = titulos[k]; else break;
      }
      var a = atual ? porId[atual.id] : null;
      if (a === marcado) return;
      if (marcado) marcado.classList.remove("ativo");
      if (a) a.classList.add("ativo");
      marcado = a;
    };
    window.addEventListener("scroll", function () {
      if (!pendente) { pendente = true; requestAnimationFrame(marcar); }
    }, { passive: true });
    marcar();
  }

  // ---------------------------------------------------------------- telas menores: sumário abre pelo botão "Seções"
  var botao = document.querySelector(".botao-secoes");
  var painel = document.getElementById("sumario");
  var topo = document.querySelector(".topo");
  function fecharSumario() {
    if (!painel || !painel.classList.contains("aberto")) return;
    painel.classList.remove("aberto");
    botao.setAttribute("aria-expanded", "false");
  }
  if (botao && painel) {
    botao.addEventListener("click", function (e) {
      e.stopPropagation();
      document.documentElement.style.setProperty("--altura-topo", topo.getBoundingClientRect().bottom + "px");
      var abrir = !painel.classList.contains("aberto");
      painel.classList.toggle("aberto", abrir);
      botao.setAttribute("aria-expanded", String(abrir));
      if (abrir) {
        var ativo = painel.querySelector("a.ativo");
        if (ativo) ativo.scrollIntoView({ block: "center" });
      }
    });
    painel.addEventListener("click", function (e) { if (e.target.closest("a")) fecharSumario(); });
    document.addEventListener("click", function (e) { if (!painel.contains(e.target)) fecharSumario(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") { fecharSumario(); botao.focus(); } });
    // no celular a barra de endereço some ao rolar e dispara "resize": só fecha se a largura mudou
    var larguraAnterior = window.innerWidth;
    window.addEventListener("resize", function () {
      if (window.innerWidth !== larguraAnterior) { larguraAnterior = window.innerWidth; fecharSumario(); }
    });
  }

  // ---------------------------------------------------------------- botão de voltar ao topo
  var voltar = document.querySelector(".voltar-topo");
  if (voltar) {
    var mostrar = function () { voltar.classList.toggle("visivel", window.scrollY > 1200); };
    window.addEventListener("scroll", mostrar, { passive: true });
    mostrar();
    voltar.addEventListener("click", function () {
      window.scrollTo({ top: 0, behavior: "smooth" });
      if (location.hash) history.replaceState(null, "", location.pathname + location.search);
    });
  }
})();
