// O desenho da viagem do arquivo, usado na página da viagem (explore.js) e na abertura da página inicial (no fim deste arquivo).
// Cada byte tem posição, cor e opacidade em cada etapa. Ao trocar de etapa, todos partem de onde estão.
(function () {
  var semMovimento = window.matchMedia("(prefers-reduced-motion: reduce)");
  function cor(nome) { return getComputedStyle(document.documentElement).getPropertyValue(nome).trim(); }
  function bytes(hex) { return hex.match(/../g).map(function (h) { return parseInt(h, 16); }); }

  // tela: o canvas; d: os bytes dos dois arquivos, as cores da imagem e os campos. Devolve ir(etapa) e medir().
  window.quadroViagem = function (tela, d) {
    var lados = ["ransomware", "legitimo"], N = 1024, ESPACO = 512;
    var dados = lados.map(function (k) { return { v: bytes(d.arquivos[k].bytes), pe: d.arquivos[k].pe }; });
    var campoDe = lados.map(function (k) {
      var m = {};
      d.campos.forEach(function (c, i) { for (var b = 0; b < c[k].em[1]; b++) m[c[k].em[0] + b] = [i, b]; });
      return m;
    });
    var nome = "", de = null, para = null, agora = null, inicio = 0, quadro = 0, L = 0, A = 0;
    var DURACAO = 900, destaque = cor("--destaque"), fraco = cor("--texto-fraco"), titulo = cor("--titulo"), borda = cor("--borda");

    // Ajusta a tela à densidade de pixels; devolve o contexto já em pixels de CSS.
    function preparar() {
      var p = window.devicePixelRatio || 1, ctx = tela.getContext("2d");
      if (tela.width !== Math.round(L * p) || tela.height !== Math.round(A * p)) {
        tela.width = Math.round(L * p);
        tela.height = Math.round(A * p);
      }
      ctx.setTransform(p, 0, 0, p, 0, 0);
      ctx.clearRect(0, 0, L, A);
      return ctx;
    }
    // byte 0 perto do fundo e 255 o mais contrastado: no tema claro, a escala se inverte
    var claro = document.documentElement.dataset.tema === "claro";
    function cinza(v) {
      var t = v / 255;
      return claro ? [232 - 150 * t, 223 - 150 * t, 207 - 150 * t] : [52 + 150 * t, 62 + 150 * t, 76 + 150 * t];
    }
    function rgb(hex) { return [1, 3, 5].map(function (i) { return parseInt(hex.substr(i, 2), 16); }); }
    var azul = rgb(destaque);

    // [x, y, lado do quadrado, r, g, b, opacidade] de cada byte
    function arranjo() {
      var meio = L < 420 ? 14 : 26, larg = (L - meio) / 2, saida = new Float32Array(2 * N * 7);
      for (var s = 0; s < 2; s++) {
        var x0 = s * (larg + meio), f = dados[s];
        for (var i = 0; i < N; i++) {
          var v = f.v[i], c = cinza(v), op = 1, x, y, q, passo, campo = campoDe[s][i];
          if (nome === "fila") {                                // blocos de 16, 4 por linha
            passo = (larg - 9) / 64; q = passo * 0.82;
            x = (i % 64) * passo + Math.floor((i % 64) / 16) * 3; y = A / 2 + (Math.floor(i / 64) - 8) * Math.min(A / 16.5, passo * 4.2);
          } else if (nome === "alinhado") {                     // espaço fixo de 512 bytes antes da assinatura PE
            var p = i < f.pe ? i : ESPACO + i - f.pe;
            passo = Math.min(larg / 32, A / 40); q = passo * 0.86;
            x = (larg - 32 * passo) / 2 + (p % 32) * passo; y = (A - 40 * passo) / 2 + Math.floor(p / 32) * passo;
            if (p >= 1280) op = 0;
          } else {
            passo = Math.min(larg, A) / 32; q = passo * (nome === "imagem" ? 1.02 : 0.86);
            x = (larg - 32 * passo) / 2 + (i % 32) * passo; y = (A - 32 * passo) / 2 + Math.floor(i / 32) * passo;
          }
          if (nome === "imagem") c = d.cores[v];
          if (nome === "problema" || nome === "alinhado") { if (campo) c = azul; else op *= 0.3; }
          if (nome === "campos") {
            if (campo) { var h = A / d.campos.length; c = azul; q = 7; x = campo[1] * 9; y = campo[0] * h + h * 0.18; }
            else op = 0;
          }
          saida.set([x0 + x, y, q, c[0], c[1], c[2], op], 7 * (s * N + i));
        }
      }
      return saida;
    }
    function centro(s, i, est) {
      var b = 7 * (s * N + d.campos[i][lados[s]].em[0]), q = est[b + 2];
      return [est[b] + (s ? 0 : q * d.campos[i][lados[s]].em[1]), est[b + 1] + q / 2];
    }
    function desenhar(t) {                                      // t: de 0 a 1, quanto a troca já andou
      var ctx = preparar(), i, b;
      for (i = 0; i < 2 * N; i++) {
        b = 7 * i;
        if (agora[b + 6] < 0.01) continue;
        ctx.globalAlpha = agora[b + 6];
        ctx.fillStyle = "rgb(" + (agora[b + 3] | 0) + "," + (agora[b + 4] | 0) + "," + (agora[b + 5] | 0) + ")";
        ctx.fillRect(agora[b], agora[b + 1], agora[b + 2], agora[b + 2]);
      }
      var surge = Math.max(0, (t - 0.6) / 0.4);
      ctx.globalAlpha = surge;
      if (nome === "problema" || nome === "alinhado") {
        ctx.strokeStyle = titulo; ctx.lineWidth = 1;
        d.campos.forEach(function (_, k) {
          var p = centro(0, k, agora), q = centro(1, k, agora);
          ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(q[0], q[1]); ctx.stroke();
        });
      }
      if (nome === "campos") {
        var h = A / d.campos.length, meio = L < 420 ? 14 : 26, larg = (L - meio) / 2, fonte = cor("--fonte") || "sans-serif";
        d.campos.forEach(function (c, k) {
          lados.forEach(function (lado, s) {
            var x = s * (larg + meio), y = k * h + h * 0.18;
            ctx.textBaseline = "top";
            ctx.fillStyle = fraco; ctx.font = (L < 420 ? 10 : 11.5) + "px " + fonte;
            ctx.fillText(c.nome, x + 42, y - 2, larg - 42);
            ctx.fillStyle = titulo; ctx.font = "600 " + (L < 420 ? 12 : 14) + "px " + fonte;
            ctx.fillText(c[lado].valor, x, y + 12, larg);
            ctx.strokeStyle = borda; ctx.beginPath(); ctx.moveTo(x, (k + 1) * h - 1); ctx.lineTo(x + larg, (k + 1) * h - 1); ctx.stroke();
          });
        });
      }
      ctx.globalAlpha = 1;
    }
    function andar(hora) {
      var t = semMovimento.matches ? 1 : Math.min(1, (hora - inicio) / DURACAO), e = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(2 - 2 * t, 3) / 2;
      for (var i = 0; i < agora.length; i++) agora[i] = de[i] + (para[i] - de[i]) * e;
      desenhar(t);
      quadro = t < 1 ? requestAnimationFrame(andar) : 0;
    }
    function mover() {
      para = arranjo();
      de = agora ? agora.slice() : para;
      agora = agora || para.slice();
      inicio = performance.now();
      cancelAnimationFrame(quadro);
      quadro = requestAnimationFrame(andar);
    }
    return {
      ir: function (etapa) {
        if (etapa === nome) return;
        nome = etapa;
        if (L) mover();
      },
      medir: function () {
        var r = tela.getBoundingClientRect();
        if (!r.width || (Math.abs(r.width - L) < 1 && Math.abs(r.height - A) < 1)) return;
        L = r.width; A = r.height;
        agora = null;                                           // sem animação ao mudar de tamanho
        if (nome) mover();
      }
    };
  };

  // ------------------------------------------------------------------------------------------ a abertura da página inicial
  // Passa uma vez pelas etapas, quando aparece na tela, e para na última. Com movimento reduzido, só os botões trocam a etapa.
  var caixa = document.querySelector(".previa");
  if (!caixa) return;
  var tela = caixa.querySelector("canvas"), tocar = caixa.querySelector(".previa-tocar"), TEMPO = 3600, espera = 0, atual = 0;
  var etapas = Array.prototype.slice.call(caixa.querySelectorAll("[data-etapa]")), legendas = caixa.querySelectorAll(".previa-legendas p");
  var desenho = window.quadroViagem(tela, JSON.parse(caixa.querySelector('script[type="application/json"]').textContent));

  function mostrar(n) {
    atual = n;
    desenho.ir(etapas[n].dataset.etapa);
    tela.setAttribute("aria-label", etapas[n].dataset.descricao);
    etapas.forEach(function (b, i) {
      b.setAttribute("aria-pressed", String(i === n));
      legendas[i].classList.toggle("ativa", i === n);
    });
  }
  function botao() {                                            // pausar, continuar ou, no fim, repetir
    var acao = espera ? "pausar" : atual < etapas.length - 1 ? "continuar" : "repetir";
    tocar.dataset.acao = acao;
    tocar.setAttribute("aria-label", tocar.dataset[acao]);
    tocar.title = tocar.dataset[acao];
  }
  function parar() { clearTimeout(espera); espera = 0; botao(); }
  function seguir() {
    espera = setTimeout(function () {
      mostrar(atual + 1);
      if (atual < etapas.length - 1) seguir(); else parar();
    }, TEMPO);
    botao();
  }
  etapas.forEach(function (b, n) { b.addEventListener("click", function () { jaTocou = true; mostrar(n); parar(); }); });
  tocar.addEventListener("click", function () {
    jaTocou = true;
    if (espera) return parar();
    mostrar(atual < etapas.length - 1 ? atual + 1 : 0);
    if (atual < etapas.length - 1) seguir(); else parar();
  });
  var jaTocou = false;
  mostrar(0);
  botao();
  desenho.medir();
  if ("ResizeObserver" in window) new ResizeObserver(desenho.medir).observe(tela); else window.addEventListener("resize", desenho.medir);
  if (!semMovimento.matches && "IntersectionObserver" in window) {
    var visto = new IntersectionObserver(function (entradas) {
      if (!entradas[entradas.length - 1].isIntersecting) return;
      visto.disconnect();
      if (!jaTocou) seguir();
    }, { threshold: 0.6 });
    visto.observe(tela);
  }
})();
