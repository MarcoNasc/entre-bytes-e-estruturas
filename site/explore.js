// Páginas interativas (docs/explore/). Cada painel guarda o seu estado e se redesenha inteiro a partir dele.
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
  function pct(v) { return num(v, v % 1 ? 1 : 0) + "%"; }
  function cor(nome) { return getComputedStyle(document.documentElement).getPropertyValue(nome).trim(); }
  function bytes(hex) { return hex.match(/../g).map(function (h) { return parseInt(h, 16); }); }
  function painel(nome, iniciar) {
    var el = um('[data-painel="' + nome + '"]');
    if (!el) return;
    var partes = {};
    todos("[data-l]", el).forEach(function (e) { partes[e.dataset.l] = e; });
    iniciar(el, JSON.parse(um('script[type="application/json"]', el).textContent), partes);
  }
  function escolha(caixa, nome, aoMudar) {
    var botoes = todos('[data-escolha="' + nome + '"] button', caixa);
    botoes.forEach(function (b) {
      b.addEventListener("click", function () {
        botoes.forEach(function (o) { o.setAttribute("aria-pressed", String(o === b)); });
        aoMudar(b.dataset.valor);
      });
    });
  }
  function pintar(tela, larg, cores) {
    var ctx = tela.getContext("2d"), img = ctx.createImageData(larg, cores.length / larg);
    cores.forEach(function (c, i) { img.data.set([c[0], c[1], c[2], 255], 4 * i); });
    ctx.putImageData(img, 0, 0);
  }
  // Ajusta a tela à densidade de pixels; devolve o contexto já em pixels de CSS.
  function preparar(tela, l, a) {
    var d = window.devicePixelRatio || 1;
    if (tela.width !== Math.round(l * d) || tela.height !== Math.round(a * d)) {
      tela.width = Math.round(l * d);
      tela.height = Math.round(a * d);
    }
    var ctx = tela.getContext("2d");
    ctx.setTransform(d, 0, 0, d, 0, 0);
    ctx.clearRect(0, 0, l, a);
    return ctx;
  }
  function aoRedimensionar(el, f) {
    if ("ResizeObserver" in window) new ResizeObserver(f).observe(el); else window.addEventListener("resize", f);
  }

  // ------------------------------------------------------------------------------------------------ a viagem do arquivo
  // Cada byte tem posição, cor e opacidade em cada etapa. Ao trocar de etapa, todos partem de onde estão.
  painel("viagem", function (caixa, d, el) {
    var lados = ["ransomware", "legitimo"], N = 1024, ESPACO = 512, passos = todos(".viagem-passo", caixa), tela = el.quadro;
    var dados = lados.map(function (k) { return { v: bytes(d.arquivos[k].bytes), pe: d.arquivos[k].pe }; });
    var campoDe = lados.map(function (k) {
      var m = {};
      d.campos.forEach(function (c, i) { for (var b = 0; b < c[k].em[1]; b++) m[c[k].em[0] + b] = [i, b]; });
      return m;
    });
    var atual = -1, de = null, para = null, agora = null, inicio = 0, quadro = 0, L = 0, A = 0;
    var DURACAO = 900, destaque = cor("--destaque"), texto = cor("--texto"), fraco = cor("--texto-fraco"), titulo = cor("--titulo"), borda = cor("--borda");
    passos.forEach(function () { el.pontos.appendChild(document.createElement("i")); });

    function cinza(v) { var t = v / 255; return [52 + 150 * t, 62 + 150 * t, 76 + 150 * t]; }
    function rgb(hex) { return [1, 3, 5].map(function (i) { return parseInt(hex.substr(i, 2), 16); }); }
    var azul = rgb(destaque);

    // [x, y, lado do quadrado, r, g, b, opacidade] de cada byte
    function arranjo(nome) {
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
      var ctx = preparar(tela, L, A), nome = passos[atual].dataset.passo, i, b;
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
    function ir(n) {
      if (n === atual || !L) return;
      atual = n;
      para = arranjo(passos[n].dataset.passo);
      de = agora ? agora.slice() : para;
      agora = agora || para.slice();
      inicio = performance.now();
      cancelAnimationFrame(quadro);
      quadro = requestAnimationFrame(andar);
      passos.forEach(function (p, i) { p.classList.toggle("ativo", i === n); el.pontos.children[i].classList.toggle("ativo", i === n); });
      tela.setAttribute("aria-label", T("Os bytes dos dois arquivos na etapa: {0}", um("h2", passos[n]).textContent));
    }
    function medir() {
      caixa.style.setProperty("--topo", um(".topo").offsetHeight + "px");   // no celular a figura para logo abaixo da barra
      var r = tela.getBoundingClientRect();
      if (!r.width || (Math.abs(r.width - L) < 1 && Math.abs(r.height - A) < 1)) return;
      L = r.width; A = r.height;
      var n = atual < 0 ? 0 : atual;
      atual = -1; agora = null;                                 // sem animação ao mudar de tamanho
      ir(n);
    }
    // A etapa é a do último texto que passou da linha de leitura: o meio da tela ou, no celular, logo abaixo da figura.
    function acompanhar() {
      var fig = tela.parentNode.getBoundingClientRect(), largo = fig.width < caixa.clientWidth * 0.8;
      var linha = largo ? window.innerHeight * 0.55 : fig.bottom + (window.innerHeight - fig.bottom) * 0.5, n = 0;
      passos.forEach(function (p, i) { if (p.getBoundingClientRect().top < linha) n = i; });
      ir(n);
    }
    medir();
    acompanhar();
    aoRedimensionar(tela, function () { medir(); acompanhar(); });
    window.addEventListener("scroll", acompanhar, { passive: true });
  });

  // ---------------------------------------------------------------------------------------------- a régua de dificuldade
  painel("regua", function (caixa, d, el) {
    var e = { teste: 0, entrada: "todas", quais: "principais", fixo: "RANDOM_FOREST.bytes" };
    d.itens.forEach(function (it) {
      var li = document.createElement("li");
      li.innerHTML = '<button type="button"><span class="rg-pos"></span><span class="rg-nome">' + it.nome + "<small>" + d.entradas[it.entrada] +
        '</small></span><span class="rg-trilho" aria-hidden="true"><i></i></span><span class="rg-valor"></span></button>';
      li.style.setProperty("--cor-entrada", "var(--e-" + it.entrada + ")");
      it.li = li;
      li.firstChild.addEventListener("click", function () { e.fixo = e.fixo === it.id ? "" : it.id; desenhar(); });
    });
    function lugar(n) {                                          // 1º, 2º; em inglês, 1st, 2nd, 11th
      return n + (!INGLES ? "º" : n % 100 > 10 && n % 100 < 14 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th");
    }
    function visiveis(t) {
      return d.itens.filter(function (i) { return (e.entrada === "todas" || i.entrada === e.entrada) && (e.quais === "todos" || i.principal); })
        .sort(function (a, b) { return b.m[t] - a.m[t]; });
    }
    function desenhar() {
      var antes = new Map(), lista = visiveis(e.teste);
      todos("li", el.lista).forEach(function (li) { antes.set(li, li.offsetTop); });
      d.itens.forEach(function (i) { if (i.li.parentNode && lista.indexOf(i) < 0) i.li.remove(); });
      lista.forEach(function (i, n) {
        if (el.lista.children[n] !== i.li) el.lista.insertBefore(i.li, el.lista.children[n] || null);
        um(".rg-pos", i.li).textContent = n + 1;
        um(".rg-valor", i.li).textContent = num(i.m[e.teste], 3);
        i.li.style.setProperty("--x", (i.m[e.teste] - 0.5) / 0.5);
        i.li.firstChild.setAttribute("aria-pressed", String(i.id === e.fixo));
      });
      if (!semMovimento.matches) lista.forEach(function (i) {
        var dy = antes.has(i.li) ? antes.get(i.li) - i.li.offsetTop : 0;
        if (dy && i.li.animate) i.li.animate([{ transform: "translateY(" + dy + "px)" }, { transform: "none" }], { duration: 650, easing: "cubic-bezier(0.3, 0.8, 0.3, 1)" });
      });
      var t = d.testes[e.teste], f = lista.filter(function (i) { return i.id === e.fixo; })[0];
      el.nome.textContent = t.nome + ".";
      el.texto.textContent = t.texto;
      el.barra.value = e.teste;
      el.barra.setAttribute("aria-valuetext", t.nome);
      todos("[data-ir]", caixa).forEach(function (b, i) { b.setAttribute("aria-pressed", String(i === e.teste)); });
      if (!f) { el.escolhido.textContent = T("Clique num modelo para acompanhá-lo de um teste a outro."); return; }
      var pos = d.testes.map(function (_, k) { return visiveis(k).indexOf(f) + 1; });
      el.escolhido.innerHTML = "<strong>" + f.nome + ", " + d.entradas[f.entrada].toLowerCase() + ":</strong> " + (e.teste ? T("{0} de {1} no teste mais fácil e {2} em {3}.", lugar(pos[0]), lista.length, lugar(pos[e.teste]), t.nome) + " " +
        (f.m[e.teste] < f.m[0] ? T("Da mesma coleta para cá, perde {0} pontos.", num(100 * (f.m[0] - f.m[e.teste]), 1))
          : T("Da mesma coleta para cá, ganha {0} pontos.", num(100 * (f.m[e.teste] - f.m[0]), 1)))
        : T("{0} de {1} no teste mais fácil.", lugar(pos[0]), lista.length)) +
        ' <a href="' + d.pasta + f.pagina + '.html">' + T("Ver a página do modelo") + "</a>";
    }
    el.barra.addEventListener("input", function () { e.teste = +el.barra.value; desenhar(); });
    todos("[data-ir]", caixa).forEach(function (b) { b.addEventListener("click", function () { e.teste = +b.dataset.ir; desenhar(); }); });
    escolha(caixa, "entrada", function (v) { e.entrada = v; desenhar(); });
    escolha(caixa, "quais", function (v) { e.quais = v; desenhar(); });
    desenhar();
  });

  // ---------------------------------------------------------------------------------------------- o laboratório do ataque
  painel("ataque-lab", function (caixa, d, el) {
    var codigo = 0, caixas = todos("[data-grupo]", caixa), v = bytes(d.bytes);
    todos(".doador-trilho", caixa).forEach(function (t) { for (var i = 0; i < 20; i++) t.appendChild(document.createElement("i")); });
    function desenhar() {
      var editado = {}, quantos = 0;
      caixas.forEach(function (c, i) {
        c.checked = !!(codigo >> i & 1);
        if (c.checked) d.grupos[i].trechos.forEach(function (t) { for (var b = t[0]; b < t[1]; b++) { editado[b] = 1; quantos++; } });
      });
      pintar(el.cabecalho, 64, v.map(function (b, i) {
        var t = b / 255;
        return editado[i] ? [27 + 90 * t, 175 + 60 * t, 159 + 70 * t] : [38 + 95 * t, 46 + 95 * t, 58 + 95 * t];
      }));
      el.editados.textContent = quantos ? T("{0} dos 1.024 bytes vêm de um programa legítimo (em verde).", quantos) : T("Nenhum byte editado ainda. Cada ponto da figura é um byte do cabeçalho.");
      todos(".doador", caixa).forEach(function (linha) {
        var p = d.modelos[linha.dataset.modelo].arquivo[codigo], engana = p.filter(function (x) { return x < 0.5; }).length;
        todos(".doador-trilho i", linha).forEach(function (i, k) {
          var x = p[p.length > 1 ? k : 0];
          i.style.setProperty("--x", x);
          i.className = x < 0.5 ? "enganado" : "";
        });
        um(".doador-valor", linha).textContent = p.length > 1 ? T("enganado por {0} de 20", engana) : pct(Math.round(1000 * p[0]) / 10) + " ransomware";
      });
      todos(".cai", caixa).forEach(function (linha) {
        var m = d.modelos[linha.dataset.modelo], x = { antes: m.media[0], media: m.media[codigo], melhor: m.melhor[codigo] };
        ["antes", "media", "melhor"].forEach(function (k) { um("." + k, linha).style.setProperty("--x", x[k] / 100); });
        um(".cai-valor", linha).textContent = codigo ? pct(x.media) + " | " + pct(x.melhor) : pct(x.antes);
      });
      if (!codigo) { el.texto.innerHTML = T("Sem ataque, os quatro modelos reconhecem este ransomware. Ligue um campo para começar."); return; }
      var pior = todos(".cai", caixa).map(function (l) { return { nome: um("strong", l).textContent, v: d.modelos[l.dataset.modelo].melhor[codigo] }; })
        .sort(function (a, b) { return a.v - b.v; });
      var alvo = "<strong>" + pior[0].nome + "</strong>";
      el.texto.innerHTML = T("Quem tenta os 20 programas e fica com o melhor derruba mais {0}: {1} dos {2} ransomwares ainda são detectados. Quem mais resiste: {3}, com {4}.",
        /^Random/.test(pior[0].nome) ? T("o {0}", alvo) : T("a {0}", alvo), pct(pior[0].v), d.ransomwares, pior[3].nome, pct(pior[3].v));
    }
    caixas.forEach(function (c, i) { c.addEventListener("change", function () { codigo = c.checked ? codigo | 1 << i : codigo & ~(1 << i); desenhar(); }); });
    todos("[data-tudo]", caixa).forEach(function (b) { b.addEventListener("click", function () { codigo = +b.dataset.tudo; desenhar(); }); });
    desenhar();
  });

  // ---------------------------------------------------------------------------------------------- o simulador de antivírus
  painel("antivirus", function (caixa, d, el) {
    var e = { raro: 0.5, modelo: um("select", caixa).value, base: "rands", rigor: "comum" }, conta;
    var cores = { detectado: cor("--ransomware"), falso: "#f0c24b", livre: cor("--fundo-3") };
    function grade() {
      var l = el.mil.clientWidth, col = l < 480 ? 25 : 50, lin = 1000 / col, q = l / col, ctx;
      if (!l) return;
      el.mil.style.height = q * lin + "px";
      ctx = preparar(el.mil, l, q * lin);
      for (var i = 0; i < 1000; i++) {
        var x = (i % col) * q + 1, y = Math.floor(i / col) * q + 1, s = q - 2;
        var tipo = i < conta.detectado ? "detectado" : i < conta.ransomware ? "escapou" : i < conta.ransomware + conta.falso ? "falso" : "livre";
        if (tipo === "escapou") { ctx.strokeStyle = cores.detectado; ctx.lineWidth = 1.5; ctx.strokeRect(x + 0.75, y + 0.75, s - 1.5, s - 1.5); }
        else { ctx.fillStyle = cores[tipo]; ctx.fillRect(x, y, s, s); }
      }
    }
    function desenhar() {
      var t = d.taxas[e.base][e.rigor][e.modelo], r = Math.round(1000 * e.raro), razao = t[1] * (1 - e.raro) / (t[0] * e.raro);
      conta = { ransomware: r, detectado: Math.round(r * t[0]), falso: Math.round((1000 - r) * t[1]) };
      conta.escapou = r - conta.detectado;
      conta.livre = 1000 - r - conta.falso;
      el.razao.textContent = razao >= 10 ? num(razao, 0) : razao >= 0.1 ? num(razao, 1) : num(razao, 3);
      el["razao-texto"].textContent = razao < 2 ? T("alarme falso para cada ransomware detectado") : T("alarmes falsos para cada ransomware detectado");
      ["detectado", "escapou", "falso", "livre"].forEach(function (k) { el[k].textContent = conta[k]; });
      el.texto.innerHTML = "<strong>" + d.nomes[e.modelo] + ":</strong> " +
        T("detecta {0}% dos ransomwares e acusa {1}% dos programas legítimos. Essas duas taxas não mudam com a raridade; o que muda é o que há para detectar.",
          num(100 * t[0], 1), num(100 * t[1], e.rigor === "rigido" ? 2 : 1));
      grade();
    }
    escolha(caixa, "raro", function (v) { e.raro = +v; desenhar(); });
    escolha(caixa, "base", function (v) { e.base = v; desenhar(); });
    escolha(caixa, "rigor", function (v) { e.rigor = v; desenhar(); });
    um("select", caixa).addEventListener("change", function () { e.modelo = this.value; desenhar(); });
    desenhar();
    aoRedimensionar(caixa, grade);
  });

  // ------------------------------------------------------------------------------------------------------- você acerta?
  painel("jogo", function (caixa, d, el) {
    var n, fase, palpites;                                      // fase: 0 só bytes, 1 com campos, 2 resposta
    var total = d.arquivos.length, nomes = [T("programa legítimo"), "ransomware"];
    var botoes = todos("[data-palpite]", caixa);
    function comecar() { n = 0; fase = 0; palpites = []; desenhar(); }
    function acertos(k) { return palpites.filter(function (p, i) { return p[k] === d.arquivos[i].ransomware; }).length; }
    function doModelo(m) { return d.arquivos.filter(function (a) { return (a.modelos[m] >= 0.5 ? 1 : 0) === a.ransomware; }).length; }
    function desenhar() {
      var fim = n >= total;
      el.mesa.hidden = fim;
      el.fim.hidden = !fim;
      todos("i", el.pontos).forEach(function (i, k) {
        var p = palpites[k], pronto = p && p.length === 2 && (k < n || fase === 2);
        i.className = pronto ? (p[1] === d.arquivos[k].ransomware ? "certo" : "errado") : k === n ? "atual" : "";
      });
      if (fim) return terminar();
      var a = d.arquivos[n], v = bytes(a.bytes), p = palpites[n];
      el.rodada.textContent = T("Arquivo {0} de {1}", n + 1, total);
      pintar(el.imagem, 32, v.map(function (b) { return d.cores[b]; }));
      el.hex.textContent = v.slice(0, 1024).reduce(function (s, b) { return s + (b > 31 && b < 127 ? String.fromCharCode(b) : "·"); }, "");
      el["campos-titulo"].textContent = fase ? T("Alguns dos campos") : T("Os campos aparecem depois do primeiro palpite");
      el.campos.className = "jogo-campos" + (fase ? "" : " escondido");
      el.campos.innerHTML = d.campos.map(function (c, i) {
        return "<div><dt>" + c.nome + "<small>" + c.texto + "</small></dt><dd>" + (fase ? a.campos[i] : "?") + "</dd></div>";
      }).join("");
      el.palpites.hidden = fase === 2;
      el.resposta.hidden = fase !== 2;
      botoes.forEach(function (b) { b.setAttribute("aria-pressed", String(fase === 1 && +b.dataset.palpite === p[0])); });
      if (fase === 0) el.texto.innerHTML = T("<strong>Primeiro palpite, só com os bytes:</strong> ransomware ou programa legítimo?");
      if (fase === 1) el.texto.innerHTML = T("<strong>Agora com os campos.</strong> Você disse {0}. Mantém ou muda?", nomes[p[0]]);
      if (fase === 2) {
        el.texto.innerHTML = "<strong>" + (p[1] === a.ransomware ? T("Acertou.") : T("Errou.")) + " " + (a.ransomware ? T("É um ransomware.") : T("É um programa legítimo.")) + "</strong> " +
          (p[0] === p[1] ? T("Você manteve o palpite.") : p[1] === a.ransomware ? T("Os campos ajudaram: só com os bytes, você teria errado.") : T("Os campos atrapalharam: só com os bytes, você teria acertado."));
        el.modelos.innerHTML = d.modelos.map(function (m, i) {
          var x = a.modelos[i], certo = (x >= 0.5 ? 1 : 0) === a.ransomware;
          return '<div class="jm"><span>' + m.nome + '</span><span class="jm-trilho" aria-hidden="true"><i style="--x:' + x + '"></i></span><span>' +
            num(100 * x, x < 0.01 && x > 0 ? 1 : 0) + "%, " + (certo ? T("acertou") : T("errou")) + "</span></div>";
        }).join("");
        el.proximo.textContent = n + 1 < total ? T("Próximo arquivo") : T("Ver o placar");
      }
    }
    function terminar() {
      el.rodada.textContent = T("Placar final");
      var linhas = [[T("Você, só com os bytes"), acertos(0), 1], [T("Você, com os campos"), acertos(1), 1]].concat(d.modelos.map(function (m, i) { return [m.nome, doModelo(i), 0]; }));
      var dif = acertos(1) - acertos(0);
      el.fim.innerHTML = '<div class="placar">' + linhas.map(function (l) {
        return '<div class="placar-linha' + (l[2] ? " voce" : "") + '"><span>' + l[0] + '</span><span class="placar-barra" aria-hidden="true">' +
          d.arquivos.map(function (_, i) { return "<i" + (i < l[1] ? ' class="sim"' : "") + "></i>"; }).join("") + "</span><strong>" + T("{0} de {1}", l[1], total) + "</strong></div>";
      }).join("") + '</div><p class="passo-texto">' + (dif > 0 ? T("Com os campos, você acertou {0} a mais.", dif) : dif < 0 ? T("Com os campos, você acertou {0} a menos. Acontece: dez arquivos são poucos.", -dif) : T("Os campos não mudaram o seu placar.")) +
        " " + T("No teste inteiro, com {0} arquivos, os modelos acertam de {1}% a {2}%.", d.noTeste, num(Math.min.apply(0, d.modelos.map(function (m) { return m.teste; })), 1),
        num(Math.max.apply(0, d.modelos.map(function (m) { return m.teste; })), 1)) + '</p><div class="jogo-acoes"><button type="button">' + T("Jogar de novo") + "</button></div>";
      um("button", el.fim).addEventListener("click", function () { comecar(); caixa.focus({ preventScroll: true }); });
    }
    botoes.forEach(function (b) {
      b.addEventListener("click", function () {
        if (fase === 0) palpites[n] = [+b.dataset.palpite]; else palpites[n][1] = +b.dataset.palpite;
        fase++;
        desenhar();
        if (fase === 2) el.proximo.focus({ preventScroll: true });
      });
    });
    el.proximo.addEventListener("click", function () {
      n++;
      fase = 0;
      desenhar();
      (n < total ? botoes[0] : um("button", el.fim)).focus({ preventScroll: true });
      var topo = caixa.getBoundingClientRect().top;
      if (topo < 0) window.scrollBy({ top: topo - 80, behavior: semMovimento.matches ? "auto" : "smooth" });
    });
    comecar();
  });
})();
