// Páginas dos modelos. Cada painel guarda o seu estado num objeto e se redesenha inteiro a partir dele: assim, cliques
// rápidos ou com a animação tocando mostram sempre a última escolha.
(function () {
  var semMovimento = window.matchMedia("(prefers-reduced-motion: reduce)");
  // Textos: a chave é a frase em português; nas páginas em inglês, window.TEXTOS (textos.js) traz a tradução.
  var INGLES = document.documentElement.lang === "en";
  function T(frase) {
    var valores = arguments;
    return (INGLES ? window.TEXTOS[frase] || frase : frase).replace(/\{(\d)\}/g, function (_, i) { return valores[+i + 1]; });
  }
  function um(sel, el) { return (el || document).querySelector(sel); }
  function todos(sel, el) { return Array.prototype.slice.call((el || document).querySelectorAll(sel)); }
  function num(v, casas) { var s = v.toFixed(casas); return INGLES ? s : s.replace(".", ","); }
  function lerDados(el) { return JSON.parse(um('script[type="application/json"]', el).textContent); }
  function painel(nome, iniciar) { var el = um('[data-painel="' + nome + '"]'); if (el) iniciar(el); }

  // Botões de escolha única; devolve uma função que marca um valor sem disparar a ação.
  function escolha(el, aoMudar) {
    var botoes = todos("button", el);
    function marcar(v) { botoes.forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.valor === v)); }); }
    botoes.forEach(function (b) {
      b.addEventListener("click", function () { marcar(b.dataset.valor); aoMudar(b.dataset.valor); });
    });
    return marcar;
  }

  var ouvintes = [];                       // painéis que mudam quando se troca de modelo

  // ------------------------------------------------------------------------------------------------ dica
  var dica = um(".dica");
  function mostrarDica(texto, x, y) {
    dica.textContent = texto;
    dica.hidden = false;
    var l = dica.offsetWidth, a = dica.offsetHeight;
    dica.style.left = Math.max(6, Math.min(x - l / 2, document.documentElement.clientWidth - l - 6)) + "px";
    dica.style.top = (y - a - 14 < 6 ? y + 18 : y - a - 14) + "px";
  }
  function esconderDica() { dica.hidden = true; }
  window.addEventListener("scroll", esconderDica, { passive: true });

  // ------------------------------------------------------------------------------------------------ tocador
  // Botões, barra e relógio de um passo a passo. op: total, espera(passo) em ms, salto(passo), desenhar(passo, tocando), que
  // devolve o texto da posição para leitores de tela. Um relógio só, que para sozinho fora da tela ou com a aba escondida.
  function tocador(caixa, op) {
    var t = { passo: semMovimento.matches ? op.total : 0, tocando: false }, visivel = false, comecou = false, relogio = null;
    var barra = um('input[type="range"]', caixa), botao = um('[data-acao="tocar"]', caixa);

    t.redesenhar = function () {
      barra.value = t.passo;
      barra.setAttribute("aria-valuetext", op.desenhar(t.passo, t.tocando));
      var rotulo = t.tocando ? T("Pausar") : t.passo === op.total ? T("Tocar de novo") : T("Tocar");
      caixa.classList.toggle("tocando", t.tocando);
      botao.setAttribute("aria-label", rotulo);
      botao.title = rotulo;
    };
    function andar() {
      clearTimeout(relogio);
      if (!t.tocando || !visivel || document.hidden) return;
      relogio = setTimeout(function () {
        t.passo += op.salto ? op.salto(t.passo) : 1;
        if (t.passo >= op.total) { t.passo = op.total; t.tocando = false; }
        t.redesenhar();
        andar();
      }, op.espera(t.passo));
    }
    function tocar(sim) {
      if (sim && t.passo >= op.total) t.passo = 0;
      t.tocando = sim;
      comecou = true;
      t.redesenhar();
      andar();
    }
    t.ir = function (n) {
      t.passo = Math.max(0, Math.min(op.total, n));
      tocar(false);
    };
    t.recomecar = function () {            // ao trocar de arquivo ou de modelo
      if (semMovimento.matches) t.ir(op.total); else { t.passo = 0; tocar(true); }
    };
    todos("[data-acao]", caixa).forEach(function (b) {
      b.addEventListener("click", function () {
        var a = b.dataset.acao;
        if (op.aoUsar) op.aoUsar();
        if (a === "tocar") tocar(!t.tocando); else t.ir(a === "inicio" ? 0 : t.passo + (a === "antes" ? -1 : 1));
      });
    });
    barra.addEventListener("input", function () { if (op.aoUsar) op.aoUsar(); t.ir(+barra.value); });
    document.addEventListener("visibilitychange", andar);
    t.iniciar = function () {
      t.redesenhar();
      if (!("IntersectionObserver" in window)) { visivel = true; return; }
      new IntersectionObserver(function (es) {
        visivel = es[es.length - 1].isIntersecting;
        if (visivel && !comecou && !semMovimento.matches) tocar(true); else andar();
      }, { threshold: 0.35 }).observe(caixa);
    };
    return t;
  }

  function partes(caixa) {
    var el = {};
    todos("[data-l]", caixa).forEach(function (e) { el[e.dataset.l] = e; });
    return el;
  }
  function criar(pai, quantos, etiqueta) {
    for (var i = 0; i < quantos; i++) pai.appendChild(document.createElement(etiqueta));
    return pai.children;
  }
  function decisao(nome, p, arquivo, extra) {
    return "<strong>" + (p >= 0.5 ? T("Decisão: ransomware.") : T("Decisão: programa legítimo.")) + "</strong> " +
      T("{0} termina com {1}% de probabilidade de ser ransomware{2}.", nome, num(100 * p, p < 0.001 ? 2 : 1), extra || "") + " " +
      ((p >= 0.5) === (arquivo === "ransomware") ? T("Acertou.") : T("Errou."));
  }

  // ------------------------------------------------------------------------------------------------ 1a. rede recorrente
  painel("leitura", function (caixa) {
    var d = lerDados(caixa), N = 64, el = partes(caixa), modelos = Object.keys(d.modelos);
    var estado = { modelo: modelos[0], arquivo: "ransomware" }, tetoVoto = 0;

    modelos.forEach(function (m) {
      Object.keys(d.modelos[m]).forEach(function (a) {
        var r = d.modelos[m][a], bin = atob(r.memoria);
        r.mem = function (passo, j) { return bin.charCodeAt(passo * 64 + j) / 127.5 - 1; };
        r.votos.forEach(function (v) { tetoVoto = Math.max(tetoVoto, Math.abs(v)); });
      });
    });
    criar(el.bytes, 16, "span");
    criar(el.memoria, N, "i");
    criar(el.votos, N, "i");
    var linha = um(".curva-linha", caixa), sombra = um(".curva-sombra", caixa);

    function caminho(p, ate) {
      var s = "";
      for (var k = 0; k < ate; k++) s += (k ? "L" : "M") + (k + 0.5) + " " + (100 - 100 * p[k]).toFixed(2);
      return s;
    }
    // A região com mais bytes dentro do bloco
    function regiaoDoBloco(k) {
      var melhor = null, maior = 0;
      d.arquivos[estado.arquivo].segmentos.forEach(function (s) {
        var n = Math.min(s[2], 16 * k + 16) - Math.max(s[1], 16 * k);
        if (n > maior) { maior = n; melhor = s[0]; }
      });
      return melhor;
    }

    function trocarArquivo() {             // o que só muda com o modelo ou o arquivo
      var r = d.modelos[estado.modelo][estado.arquivo];
      el.regioes.innerHTML = "";
      d.arquivos[estado.arquivo].segmentos.forEach(function (s) {
        var e = document.createElement("span"), parte = (s[2] - s[1]) / 1024;
        e.className = "regiao" + (parte < 0.07 ? " estreita" : "") + (parte > (5.6 * d.regioes[s[0]].curto.length + 6) / 292 ? " larga" : "");   // larga: o nome cabe no celular
        e.style.left = 100 * s[1] / 1024 + "%";
        e.style.width = 100 * parte + "%";
        e.dataset.regiao = s[0];
        e.innerHTML = "<b>" + d.regioes[s[0]].curto + "</b>";
        el.regioes.appendChild(e);
      });
      r.votos.forEach(function (v, k) {
        var e = el.votos.children[k];
        e.className = v >= 0 ? "cima" : "baixo";
        e.style.setProperty("--h", (Math.abs(v) / tetoVoto).toFixed(3));
        e.style.setProperty("--cor", v >= 0 ? "var(--ransomware)" : "var(--legitimo)");
      });
      sombra.setAttribute("d", caminho(r.probabilidade, N));
    }

    function resumoFinal(r) {
      var p = r.probabilidade, virou = 0;
      for (var k = 1; k < N; k++) if ((p[k] >= 0.5) !== (p[k - 1] >= 0.5)) virou = k + 1;
      return decisao(T("A {0}", d.nomes[estado.modelo]), p[N - 1], estado.arquivo, virou ? T(" e mudou de lado pela última vez no bloco {0}", virou) : "");
    }

    function desenhar(n) {
      var r = d.modelos[estado.modelo][estado.arquivo], k = n - 1, lido = n > 0;
      var p = lido ? r.probabilidade[k] : 0.5, v = lido ? r.votos[k] : 0, hex = d.arquivos[estado.arquivo].bytes;
      var regiao = lido ? regiaoDoBloco(k) : -1;
      el.situacao.textContent = n === 0 ? T("Nada lido ainda") : n === N ? T("Leitura completa") : T("Lendo o bloco {0} de 64", n);
      el.bloco.textContent = lido ? T("Bytes {0} a {1}", 16 * k, 16 * k + 15) : T("Bloco de 16 bytes");
      for (var i = 0; i < 16; i++) {
        var h = lido ? hex.substr(2 * (16 * k + i), 2).toUpperCase() : "··", s = el.bytes.children[i];
        s.textContent = h;
        s.className = h === "00" || !lido ? "zero" : "";
      }
      for (i = 0; i < 64; i++) {
        var m = lido ? r.mem(k, i) : 0, a = Math.min(1, Math.abs(m));
        el.memoria.children[i].style.backgroundColor = a < 0.04 ? "" :
          (m > 0 ? "rgba(" + getComputedStyle(document.documentElement).getPropertyValue("--titulo-rgb").trim() + "," : "rgba(124,130,200,") + (0.12 + 0.8 * a).toFixed(2) + ")";
        el.votos.children[i].classList.toggle("lido", i < n);
      }
      el.voto.textContent = lido ? (v >= 0 ? "+" : "−") + num(Math.abs(v), 1) : "–";
      el["voto-classe"].textContent = lido ? (v >= 0 ? "ransomware" : T("programa legítimo")) : T("sem voto");
      el["voto-classe"].style.setProperty("--classe", !lido ? "transparent" : v >= 0 ? "var(--ransomware)" : "var(--legitimo)");
      el.texto.innerHTML = n === N ? resumoFinal(r)
        : lido ? "<strong>" + d.regioes[regiao].nome + ".</strong> " + d.regioes[regiao].texto
        : T("A rede ainda não leu nada. Toque para ver a leitura, bloco a bloco.");
      todos(".regiao", el.regioes).forEach(function (e) { e.classList.toggle("ativa", +e.dataset.regiao === regiao); });
      linha.setAttribute("d", caminho(r.probabilidade, n));
      var x = 100 * (lido ? k + 0.5 : 0) / N, y = 100 - 100 * p;
      el.cursor.style.left = el.ponto.style.left = x + "%";
      el.ponto.style.top = y + "%";
      el.ponto.style.setProperty("--classe", p >= 0.5 ? "var(--ransomware)" : "var(--legitimo)");
      el.valor.textContent = num(100 * p, p > 0.1 && p < 0.9 ? 0 : 1) + "%";
      el.valor.style.top = "calc(" + y + "% " + (p >= 0.5 ? "+ 0.5rem" : "- 1.75rem") + ")";
      el.valor.style.left = "calc(" + x + "% " + (x > 80 ? "- 3.6rem" : "+ 0.5rem") + ")";
      el.ponto.hidden = el.valor.hidden = el.cursor.hidden = !lido;
      return lido ? T("Bloco {0} de 64, {1}, voto {2}, probabilidade de ransomware {3}", n, d.regioes[regiao].nome, el.voto.textContent, el.valor.textContent)
        : T("Nada lido ainda");
    }

    var t = tocador(caixa, { total: N, espera: function () { return 170; }, desenhar: desenhar });
    function recomecar() { trocarArquivo(); t.recomecar(); }
    escolha(um('[data-escolha="arquivo"]', caixa), function (v) { estado.arquivo = v; recomecar(); });
    ouvintes.push(function (m) { if (d.modelos[m]) { estado.modelo = m; recomecar(); } });
    el.tempo.addEventListener("click", function (e) {
      var q = el.tempo.getBoundingClientRect();
      t.ir(Math.min(N, Math.floor(N * (e.clientX - q.left) / q.width) + 1));
    });
    trocarArquivo();
    t.iniciar();
  });

  // ------------------------------------------------------------------------------------------------ 1b. CNN pequena
  painel("cnn", function (caixa) {
    var d = lerDados(caixa), el = partes(caixa), arquivo = "ransomware", FIM = d.etapas.length - 1, teto = 0, mostrada = null;
    Object.keys(d.arquivos).forEach(function (a) {
      d.arquivos[a].votos.forEach(function (v) { teto = Math.max(teto, Math.abs(v)); });
    });
    var quadrados = criar(el.votos, 64, "i");

    function pintar(tela, lado, cor) {     // cor(i) devolve [r, g, b, a]
      var c = tela.getContext("2d"), img = c.createImageData(lado, lado);
      for (var i = 0; i < lado * lado; i++) img.data.set(cor(i), 4 * i);
      c.putImageData(img, 0, 0);
    }
    function trocarArquivo() {
      var a = d.arquivos[arquivo];
      pintar(el.imagem, 32, function (i) { return d.cores[parseInt(a.bytes.substr(2 * i, 2), 16)].concat(255); });
      el.regioes.innerHTML = a.segmentos.map(function (s) {
        var parte = (s[2] - s[1]) / 1024;
        return '<span style="top:' + 100 * s[1] / 1024 + "%;height:" + 100 * parte + '%">' +
          (parte > 0.055 ? "<b>" + d.regioes[s[0]] + "</b>" : "") + "</span>";
      }).join("");
      a.votos.forEach(function (v, i) {
        quadrados[i].style.backgroundColor = "rgba(" + (v >= 0 ? "230,103,103," : "27,175,159,") + (0.1 + 0.85 * Math.abs(v) / teto).toFixed(2) + ")";
      });
      mostrada = null;
    }
    function mapas(camada) {
      var caixaMapas = document.createElement("div");
      caixaMapas.className = "mapas m" + camada.n;
      camada.mapas.forEach(function (m) {
        var bin = atob(m), tela = document.createElement("canvas");
        tela.width = tela.height = camada.lado;
        pintar(tela, camada.lado, function (i) { return [124, 196, 250, bin.charCodeAt(i)]; });
        caixaMapas.appendChild(tela);
      });
      return caixaMapas;
    }
    function escala() {
      var e = document.createElement("div"), faixa = [0, 32, 64, 96, 128, 160, 192, 224, 255].map(function (v) { return "rgb(" + d.cores[v] + ")"; });
      e.className = "escala-cores";
      e.innerHTML = '<div style="background:linear-gradient(90deg,' + faixa.join(",") + ')"></div><p><span>byte 00</span><span>80</span><span>FF</span></p>';
      return e;
    }
    function placar(a) {
      var e = document.createElement("div"), media = a.votos.reduce(function (x, y) { return x + y; }, 0) / 64;
      e.className = "placar";
      e.style.setProperty("--classe", a.probabilidade >= 0.5 ? "var(--ransomware)" : "var(--legitimo)");
      e.innerHTML = '<p>' + T("Média dos 64 votos") + '</p><p class="voto">' + (media >= 0 ? "+" : "−") + num(Math.abs(media), 1) +
        '</p><p>' + T("Probabilidade de ransomware") + '</p><p class="voto">' + num(100 * a.probabilidade, a.probabilidade < 0.001 ? 2 : 1) + '%</p><p class="voto-classe">' +
        (a.probabilidade >= 0.5 ? "ransomware" : T("programa legítimo")) + "</p>";
      return e;
    }
    function varrer() {                    // a janela do filtro percorre a imagem enquanto os mapas aparecem
      var quadros = [], LINHAS = 8, ms = 2200;
      for (var i = 0; i < LINHAS; i++) {
        quadros.push({ left: "0%", top: 100 * i / LINHAS + "%", offset: i / LINHAS });
        quadros.push({ left: "90.6%", top: 100 * i / LINHAS + "%", offset: (i + 0.98) / LINHAS });
      }
      quadros.push({ left: "90.6%", top: "90.6%", offset: 1 });
      el.janela.animate(quadros, { duration: ms });
      el.mapas.firstChild.animate([{ clipPath: "inset(0 0 100% 0)" }, { clipPath: "inset(0 0 0% 0)" }], { duration: ms });
    }

    function desenhar(n, tocando) {
      var a = d.arquivos[arquivo], e = d.etapas[n];
      el.situacao.textContent = T("Etapa {0} de {1}: {2}", n + 1, FIM + 1, e.nome);
      el.titulo.textContent = e.titulo;
      el.texto.innerHTML = n === FIM ? decisao(T("A CNN pequena"), a.probabilidade, arquivo) + " " + e.texto : e.texto;
      caixa.classList.toggle("votando", n === FIM);
      el.janela.hidden = n !== 1;
      if (mostrada !== n) {                // só refaz os mapas quando a etapa muda
        mostrada = n;
        el.mapas.innerHTML = "";
        el.mapas.appendChild(n === 0 ? escala() : n === FIM ? placar(a) : mapas(a.camadas[n - 1]));
        if (semMovimento.matches || !el.janela.animate) return el.situacao.textContent;
        if (n === 1) varrer(); else el.mapas.firstChild.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 350 });
      }
      return el.situacao.textContent;
    }

    var t = tocador(caixa, { total: FIM, espera: function (n) { return n === 1 ? 3600 : 3000; }, desenhar: desenhar });
    escolha(um('[data-escolha="arquivo"]', caixa), function (v) { arquivo = v; trocarArquivo(); t.recomecar(); });
    function sobre(ev) {
      if (!caixa.classList.contains("votando")) return;
      var q = el.quadro.getBoundingClientRect(), lado = q.width / 8;
      var c = Math.max(0, Math.min(7, Math.floor((ev.clientX - q.left) / lado))), l = Math.max(0, Math.min(7, Math.floor((ev.clientY - q.top) / lado)));
      var v = d.arquivos[arquivo].votos[8 * l + c];
      mostrarDica(T("Linhas {0} a {1}, colunas {2} a {3} · voto {4}", 4 * l + 1, 4 * l + 4, 4 * c + 1, 4 * c + 4,
        (v >= 0 ? "+" : "−") + num(Math.abs(v), 1)), q.left + (c + 0.5) * lado, q.top + l * lado);
    }
    el.quadro.addEventListener("pointermove", sobre);
    el.quadro.addEventListener("pointerdown", sobre);
    el.quadro.addEventListener("pointerleave", esconderDica);
    trocarArquivo();
    t.iniciar();
  });

  // ------------------------------------------------------------------------------------------------ 1c. Random Forest
  painel("floresta", function (caixa) {
    var d = lerDados(caixa), el = partes(caixa), N = 500, DEVAGAR = 4, arquivo = "ransomware", escolhida = null;
    var quadrados = criar(el.arvores, N, "i");
    Object.keys(d.arquivos).forEach(function (a) {       // por árvore, os campos que ela consultou, sem repetir
      d.arquivos[a].consultas = d.arquivos[a].arvores.map(function (t) {
        return t[1].map(function (q) { return q[0]; }).filter(function (c, i, todas) { return todas.indexOf(c) === i; });
      });
    });

    function formatar(v, tipo) {
      if (tipo === "data") { var q = new Date(1000 * v); return INGLES ? q.toLocaleDateString("en-US", { timeZone: "UTC", year: "numeric", month: "short", day: "numeric" }) : q.toLocaleDateString("pt-BR", { timeZone: "UTC" }); }
      if (tipo === "versao") return num(Math.floor(100 * v + 1e-6) / 100, 2);
      return Math.floor(v).toLocaleString(INGLES ? "en-US" : "pt-BR", { useGrouping: "always" });
    }
    function caminho(i) {
      var a = d.arquivos[arquivo], arvore = a.arvores[i];
      el.titulo.textContent = T("As perguntas da árvore {0}", i + 1);
      el.perguntas.innerHTML = '<ol class="caminho">' + arvore[1].map(function (q) {
        var c = d.campos[q[0]], v = a.valores[q[0]], sim = v <= q[1];
        if (c.tipo === "sim") return "<li><span>" + T("Tem {0}?", c.nome) + "</span><span></span><b>" + (sim ? T("não") : T("sim")) + "</b></li>";
        return "<li><span>" + T("{0} até {1}?", c.nome, formatar(q[1], c.tipo)) + "</span><span>" + formatar(v, c.tipo) + "</span><b>" + (sim ? T("sim") : T("não")) + "</b></li>";
      }).join("") + '</ol><p class="voto-classe" style="--classe:var(--' + (arvore[0] >= 0.5 ? "ransomware" : "legitimo") + ')">' +
        (arvore[0] >= 0.5 ? T("Voto: ransomware") : T("Voto: programa legítimo")) + "</p>";
    }
    function ranking(n) {
      var soma = d.campos.map(function (c, i) { return { c: c, n: 0, i: i }; });
      d.arquivos[arquivo].consultas.slice(0, n).forEach(function (t) { t.forEach(function (c) { soma[c].n++; }); });
      soma.sort(function (a, b) { return b.n - a.n || a.i - b.i; });
      el.titulo.textContent = T("Campos mais consultados: em quantas árvores");
      el.perguntas.innerHTML = '<ol class="ranking">' + soma.slice(0, 7).map(function (s) {
        var nome = s.c.nome.charAt(0).toUpperCase() + s.c.nome.slice(1);
        return '<li><span>' + nome + "</span><b>" + s.n + '</b><i style="--h:' + (s.n / N).toFixed(3) + '"></i></li>';
      }).join("") + "</ol>";
    }

    function desenhar(n, tocando) {
      var a = d.arquivos[arquivo], sim = 0;
      for (var i = 0; i < N; i++) {
        var voto = a.arvores[i][0] >= 0.5;
        if (i < n && voto) sim++;
        quadrados[i].className = (i < n ? (voto ? "r" : "l") : "") + (i === (escolhida === null ? n - 1 : escolhida) && n > 0 ? " atual" : "");
      }
      el.situacao.textContent = n === 0 ? T("Nenhuma árvore votou") : n === N ? T("Votação completa") : T("Árvore {0} de 500", n);
      el.sim.textContent = sim;
      el.nao.textContent = n - sim;
      el.voltar.hidden = escolhida === null;
      if (escolhida !== null) caminho(escolhida);
      else if (n === 0) { el.titulo.textContent = T("As perguntas de cada árvore"); el.perguntas.innerHTML = ""; }
      else if (n === N || (tocando && n > DEVAGAR)) ranking(n);
      else caminho(n - 1);
      el.texto.innerHTML = n === N ? decisao(T("O Random Forest"), a.probabilidade, arquivo) + " " + T("Toque num quadrado para ver as perguntas daquela árvore.")
        : n === 0 ? T("Nenhuma árvore votou ainda. Toque para ver as perguntas e os votos.")
        : tocando && n > DEVAGAR ? T("Cada árvore foi treinada com uma amostra diferente dos arquivos, e por isso faz outras perguntas. Pause para ver as de uma delas.")
        : T("Cada resposta escolhe a próxima pergunta, até o voto. À direita de cada pergunta, o valor deste arquivo.");
      return n === 0 ? T("Nenhuma árvore votou") : T("{0} árvores votaram: {1} ransomware, {2} programa legítimo", n, sim, n - sim);
    }

    var t = tocador(caixa, { total: N, desenhar: desenhar, aoUsar: function () { escolhida = null; },
      espera: function (n) { return n === 0 ? 500 : n < DEVAGAR ? 2600 : n === DEVAGAR ? 2600 : 50; },
      salto: function (n) { return n < DEVAGAR ? 1 : 4; } });
    escolha(um('[data-escolha="arquivo"]', caixa), function (v) { arquivo = v; escolhida = null; t.recomecar(); });
    el.arvores.addEventListener("click", function (e) {
      var i = Array.prototype.indexOf.call(quadrados, e.target);
      if (i < 0) return;
      escolhida = i;
      t.ir(Math.max(t.passo, i + 1));
    });
    el.voltar.addEventListener("click", function () { escolhida = null; t.ir(N); });
    t.iniciar();
  });

  // ------------------------------------------------------------------------------------------------ 2. desempenho
  painel("desempenho", function (caixa) {
    var R = window.MODELOS, MAX = 25, MIN = 0.5;
    var el = {};
    todos("[data-d]", caixa).forEach(function (e) { el[e.dataset.d] = e; });
    var botoes = todos('[data-escolha="entrada"] button', caixa);
    var estado = { modelo: caixa.dataset.modelos.split(",")[0], entrada: botoes[0].dataset.valor, outro: "" };
    var marcarEntrada = escolha(um('[data-escolha="entrada"]', caixa), function (v) { estado.entrada = v; desenhar(); });

    var linhas = todos("[data-teste]", caixa).map(function (l) {
      var t = um(".trilho", l), pontos = { eu: [], outro: [] };
      ["outro", "eu"].forEach(function (quem) {
        for (var i = 0; i <= MAX; i++) {   // o último é a média
          var p = document.createElement("i");
          p.className = (quem === "outro" ? "outro " : "") + (i === MAX ? "media " : "") + "fora";
          p.style.setProperty("--x", 0.5);
          t.appendChild(p);
          pontos[quem].push(p);
        }
      });
      var linha = { teste: l.dataset.teste, trilho: t, valor: um(".teste-valor", l), pontos: pontos, vistos: [] };
      t.addEventListener("pointermove", function (e) { dicaDoPonto(linha, e); });
      t.addEventListener("pointerdown", function (e) { dicaDoPonto(linha, e); });
      t.addEventListener("pointerleave", esconderDica);
      return linha;
    });

    function nome(chave) { var c = chave.split("|"); return R.nomes[c[0]] + ", " + R.entradas[c[1]].nome.toLowerCase(); }
    function colocar(linha, quem, chave, centro) {
      var r = chave ? R.resultados[chave][linha.teste] : null;
      linha.pontos[quem].forEach(function (p, i) {
        var media = i === MAX, v = r ? (media ? r.m : r.v[i]) : undefined;
        p.classList.toggle("fora", v === undefined);
        if (v === undefined) return;
        var y = centro + (media ? 0 : ((i * 7) % 5 - 2) * 2.6);   // espalha de leve os pontos que cairiam juntos
        var x = Math.max(v, MIN);   // uma rodada abaixo de 0,5 fica na borda; a dica mostra o valor real
        p.style.setProperty("--x", ((x - MIN) / (1 - MIN)).toFixed(4));
        p.style.top = y + "px";
        linha.vistos.push({ v: x, y: y, texto: nome(chave) + ": " + num(v, 3) +
                            (media ? T(", média de {0} rodadas", r.v.length) : T(" em uma rodada")) });
      });
      return r;
    }
    function dicaDoPonto(linha, e) {
      var q = linha.trilho.getBoundingClientRect(), x = e.clientX - q.left, y = e.clientY - q.top, perto = null, menor = 18;
      linha.vistos.forEach(function (p) {
        var dist = Math.hypot((p.v - MIN) / (1 - MIN) * q.width - x, p.y - y);
        if (dist <= menor) { menor = dist; perto = p; }
      });
      if (perto) mostrarDica(perto.texto, q.left + (perto.v - MIN) / (1 - MIN) * q.width, q.top + perto.y); else esconderDica();
    }
    function desenhar() {
      var temEntrada = function (e) { return R.resultados[estado.modelo + "|" + e]; };
      if (!temEntrada(estado.entrada)) estado.entrada = botoes.map(function (b) { return b.dataset.valor; }).filter(temEntrada)[0];
      var eu = estado.modelo + "|" + estado.entrada;
      if (estado.outro === eu) estado.outro = "";      // comparar com ele mesmo não diz nada
      var visiveis = 0;
      botoes.forEach(function (b) { b.hidden = !temEntrada(b.dataset.valor); visiveis += !b.hidden; });
      marcarEntrada(estado.entrada);
      todos("option", el.comparar).forEach(function (o) { o.disabled = o.value === eu; });
      el.comparar.value = estado.outro;
      caixa.style.setProperty("--cor-entrada", "var(--e-" + estado.entrada + ")");
      el["entrada-texto"].textContent = R.entradas[estado.entrada].texto +
        (visiveis > 1 ? "" : " " + (R.masculinos.indexOf(estado.modelo) < 0 ? T("A {0} só foi testada com esta entrada.", R.nomes[estado.modelo])
          : T("O {0} só foi testado com esta entrada.", R.nomes[estado.modelo])));
      el.legenda.innerHTML = "<span>" + nome(eu) + "</span>" +
        (estado.outro ? '<span class="outro">' + nome(estado.outro) + "</span>" : "");
      linhas.forEach(function (l) {
        l.vistos = [];
        var o = colocar(l, "outro", estado.outro, 38), r = colocar(l, "eu", eu, o ? 15 : 26);
        l.valor.innerHTML = num(r.m, 3) + (o ? "<small>" + num(o.m, 3) + "</small>" : "");
      });
    }
    el.comparar.addEventListener("change", function () { estado.outro = el.comparar.value; desenhar(); });
    ouvintes.push(function (m) { estado.modelo = m; desenhar(); });
    desenhar();
  });

  // ------------------------------------------------------------------------------------------------ 3. foco
  painel("foco", function (caixa) {
    var area = um(".foco-barras", caixa), barras = todos(".barra", area), atual = null;
    function sair() { if (atual) atual.classList.remove("sob"); atual = null; esconderDica(); }
    function sobre(e) {
      var q = area.getBoundingClientRect(), b = barras[Math.max(0, Math.min(63, Math.floor(64 * (e.clientX - q.left) / q.width)))];
      if (atual !== b) { sair(); atual = b; b.classList.add("sob"); }
      var c = b.getBoundingClientRect();
      mostrarDica(b.dataset.dica, c.left + c.width / 2, c.bottom - c.height * parseFloat(b.style.getPropertyValue("--h")));
    }
    area.addEventListener("pointermove", sobre);
    area.addEventListener("pointerdown", sobre);
    area.addEventListener("pointerleave", sair);
  });

  // ------------------------------------------------------------------------------------------------ 4. ataque
  painel("ataque", function (caixa) {
    var d = lerDados(caixa), quadros = todos(".cem i", caixa), n = um('[data-a="n"]', caixa), texto = um('[data-a="texto"]', caixa);
    var estado = { alvo: d.alvos[0], ataque: d.cenarios[0].id }, qual = um('[data-escolha="alvo"]', caixa);
    function mostrar() {
      var c = d.cenarios.filter(function (x) { return x.id === estado.ataque; })[0], quantos = c.n[estado.alvo];
      n.textContent = quantos;
      texto.textContent = c.texto;
      quadros.forEach(function (q, i) {
        q.style.setProperty("--atraso", semMovimento.matches ? "0ms" : Math.abs(i - quantos) * 4 + "ms");
        q.classList.toggle("visto", i < quantos);
      });
    }
    escolha(um('[data-escolha="ataque"]', caixa), function (v) { estado.ataque = v; mostrar(); });
    if (qual) escolha(qual, function (v) { estado.alvo = v; mostrar(); });
    mostrar();
  });

  // ------------------------------------------------------------------------------------------------ troca de modelo
  function trocarModelo(m) {
    todos("[data-so]").forEach(function (a) { a.hidden = a.dataset.so === m; });
    todos(".exps li").forEach(function (li) { li.hidden = li.dataset.modelos.split(",").indexOf(m) < 0; });
    todos(".exp-grupo").forEach(function (g) { g.hidden = todos("li", g).every(function (li) { return li.hidden; }); });
    ouvintes.forEach(function (f) { f(m); });
  }
  var seletor = um('[data-escolha="modelo"]');
  if (seletor) escolha(seletor, trocarModelo);
})();
