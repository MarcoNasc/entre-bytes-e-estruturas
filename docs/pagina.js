(function () {
  // ---------------------------------------------------------------- tema claro ou escuro
  // O tema inicial já vem escolhido por um script na cabeça da página; aqui fica o botão do topo, que troca e salva a escolha.
  var raiz = document.documentElement;
  function temaClaro() { return raiz.dataset.tema === "claro"; }

  // Os gráficos saem do gerador com as cores do tema escuro. No claro, cada cor vira a equivalente; o mapa de calor também
  // se inverte (claro no valor baixo, escuro no alto), e o texto das células troca junto.
  var CLARAS = {
    "#d5dae1": "#3b2f24", "#c9d1d9": "#4a3b2c", "#8b949e": "#75644f", "#6e7681": "#8a7a64", "#0e1116": "#f5efe4",
    "#161b22": "#ede4d3", "#2a313c": "#d3c3a6", "#3a4350": "#c9b99c", "#4a5361": "#a8977c",
    "#4493f8": "#2f5f8a", "#79c0ff": "#4a7fae", "#f0883e": "#b5651d", "#ff7b72": "#b3361f", "#ffa198": "#cf6a4c",
    "#f85149": "#8c1d10", "#d2a8ff": "#7a4f8c", "#a371f7": "#5e3f78", "#3fb950": "#5d7a2e", "#7ee787": "#8a9a4a",
    "#e3b341": "#a0711c", "#db61a2": "#a3456f", "#56d4dd": "#2f7a72",
    "#1c2533": "#efe5d2", "#1f5fae": "#e0bb94", "#8cc8ff": "#7a3518"
  };
  function corClara(c) {
    if (typeof c !== "string") return c;
    var k = c.toLowerCase();
    if (CLARAS[k]) return CLARAS[k];
    var m = /^rgba\((\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\)$/.exec(k);
    if (!m) return c;
    var hex = "#" + [m[1], m[2], m[3]].map(function (v) { return ("0" + (+v).toString(16)).slice(-2); }).join("");
    var nova = CLARAS[hex];
    if (!nova) return c;
    return "rgba(" + [1, 3, 5].map(function (i) { return parseInt(nova.substr(i, 2), 16); }).join(",") + "," + m[4] + ")";
  }
  // percorre a figura e troca os valores das chaves de cor (color, bgcolor, gridcolor, colorscale...)
  function clarear(o, chave) {
    if (Array.isArray(o)) return o.map(function (v) { return clarear(v, chave); });
    if (o && typeof o === "object") {
      var r = {};
      Object.keys(o).forEach(function (k) { r[k] = clarear(o[k], k); });
      return r;
    }
    return /color/i.test(chave || "") ? corClara(o) : o;
  }
  function noTema(fig) {
    return temaClaro() ? { data: clarear(fig.data), layout: clarear(fig.layout), minimo: fig.minimo } : fig;
  }

  var botaoTema = document.querySelector(".botao-tema");
  function rotularTema() {
    if (!botaoTema) return;
    var texto = temaClaro() ? botaoTema.dataset.escuro : botaoTema.dataset.claro;
    botaoTema.setAttribute("aria-label", texto);
    botaoTema.title = texto;
  }
  rotularTema();
  if (botaoTema) botaoTema.addEventListener("click", function () {
    var novo = temaClaro() ? "escuro" : "claro";
    raiz.dataset.tema = novo;
    try { localStorage.setItem("tema", novo); } catch (e) { /* sem armazenamento: vale só nesta página */ }
    rotularTema();
    // Os desenhos em canvas guardam as cores ao começar: nessas páginas, recarrega para redesenhar no tema novo.
    var canvas = Array.prototype.some.call(document.querySelectorAll("canvas"), function (c) { return !c.closest(".grafico-plotly"); });
    if (canvas) { location.reload(); return; }
    document.querySelectorAll(".grafico-plotly[data-pronto]").forEach(function (div) {
      var fig = noTema(div._figura);
      Plotly.react(div, fig.data, fig.layout, config).then(function () { abrirEspacoLegenda(div, fig.layout); });
    });
  });

  // ---------------------------------------------------------------- gráficos Plotly, desenhados quando chegam perto
  var config = { displayModeBar: false, responsive: true, scrollZoom: false };

  // Em tela estreita, os nomes das linhas saem do eixo e vão para cima de cada linha, para sobrar largura ao gráfico.
  // Um nome que não cabe na largura quebra em duas linhas, no "×" da comparação ou no último espaço que couber.
  function quebrarRotulo(r, cabem) {
    if (r.length <= cabem || r.indexOf("<br>") >= 0) return r;
    var i = r.indexOf(" × "), corte = i > 0 ? i + 2 : r.lastIndexOf(" ", cabem);
    return corte > 0 ? r.slice(0, corte) + "<br>" + r.slice(corte + 1) : r;
  }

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
      // painel da largura toda: o título que não cabe diminui
      var aEsquerda = a.xanchor === "left" && a.x === 0;
      if (a.yanchor === "bottom" && a.yref === "paper" && a.text && a.text.indexOf("<br>") < 0 && (aEsquerda || (a.x > 0.4 && a.x < 0.6))) {
        var tam = (a.font && a.font.size) || 14, cabe = (largura - (aEsquerda ? 52 : 12)) / (a.text.length * 0.53);
        if (cabe < tam) { a.font = a.font || {}; a.font.size = Math.max(9, Math.floor(cabe)); }
      }
    });
    var acima = estreita && meta.rotulos;
    if (acima) {
      Object.keys(lay).forEach(function (k) { if (/^yaxis\d*$/.test(k)) lay[k].showticklabels = false; });
      lay.margin.l = 8;
      var rotulos = meta.rotulos.map(function (r) {
        return meta.largura_minima ? r : quebrarRotulo(r, Math.floor((largura - 16) / 5.9));
      });
      var duasLinhas = rotulos.some(function (r) { return r.indexOf("<br>") >= 0; });
      lay.margin.t = (lay.margin.t || 50) + (rotulos[0].indexOf("<br>") >= 0 ? 32 : 16);
      // a primeira linha com nome em duas linhas precisa de mais espaço abaixo da legenda
      if (rotulos[0].indexOf("<br>") >= 0) Object.keys(lay).forEach(function (k) {
        if (/^yaxis\d*$/.test(k) && lay[k].range) lay[k].range = [lay[k].range[0], -0.85];
      });
      lay.height = Math.round(lay.height * (duasLinhas ? 1.55 : 1.25));
      lay.annotations = (lay.annotations || []).concat(rotulos.map(function (r, i) {
        return { text: r, xref: "paper", x: 0, xanchor: "left", yref: "y", y: i - 0.22, yanchor: "bottom",
                 align: "left", showarrow: false, font: { size: 12, color: "#d5dae1" } };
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
    div._figura = adaptar(JSON.parse(div.nextElementSibling.textContent), div.parentNode.offsetWidth);
    var fig = noTema(div._figura);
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
