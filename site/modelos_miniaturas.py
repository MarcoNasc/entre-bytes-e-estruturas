"""Miniaturas animadas dos modelos: um desenho SVG por página, com a animação em CSS (docs/modelos/miniaturas.css).

São esquemas de como cada modelo trabalha, sem dados reais. Cada miniatura tem uma linha do tempo só, que se repete; os
instantes abaixo são frações dela. Só mudam posição e opacidade. Com "reduzir movimento", fica o quadro final.
"""

ESTILO = """/* Gerado por site/modelos_miniaturas.py. */
.mini { display: block; width: 100%; height: auto; }
.mini .b { fill: var(--fundo-3); stroke: var(--linha); }
.mini .a { fill: var(--destaque); }
.mini .t { fill: var(--titulo); }
.mini .f { fill: var(--linha); }
.mini .r { fill: var(--ransomware, #e66767); }
.mini .l { fill: var(--legitimo, #1baf9f); }
.mini .x { fill: none; stroke: var(--linha); stroke-width: 1.5; }
.mini .xa { fill: none; stroke: var(--destaque); stroke-width: 2; }
.mini .xt { fill: none; stroke: var(--titulo); stroke-width: 2; }
.mini text { fill: var(--titulo); font: 600 13px system-ui, "Segoe UI", sans-serif; text-anchor: middle; }
.parada .mini * { animation-play-state: paused !important; }
.mini-quadro { display: block; }

/* cartões da galeria e da faixa na versão curta */
.cartoes { --e-bytes: #3987e5; --e-alinhados: #d95926; --e-campos: #199e70; --e-sequencia: #c98500; display: grid; grid-template-columns: repeat(auto-fill, minmax(225px, 1fr)); gap: 0.9rem; margin: 1.2rem 0; }
.cartao { display: flex; flex-direction: column; padding: 0.9rem; border: 1px solid var(--borda); border-radius: 10px; background: var(--fundo-2); color: var(--texto); }
.cartao:hover { border-color: var(--texto-fraco); text-decoration: none; }
.cartao:focus-visible { outline: 2px solid var(--destaque); outline-offset: 2px; }
.cartao h3 { margin: 0.8rem 0 0.25rem; color: var(--titulo); font-size: 1.05rem; line-height: 1.3; }
.cartao p { margin: 0 0 0.8rem; font-size: 0.9rem; line-height: 1.5; }
.cartao ul { display: flex; flex-wrap: wrap; gap: 0.15rem 0.8rem; margin: auto 0 0; padding: 0; list-style: none; color: var(--texto-fraco); font-size: 0.76rem; }
.cartao li { margin: 0; }
.cartao li::before { content: ""; display: inline-block; width: 0.55rem; height: 0.55rem; margin-right: 0.3rem; border-radius: 50%; background: var(--cor-entrada); }
@media (prefers-reduced-motion: no-preference) { @view-transition { navigation: auto; } }
"""


class Mini:
    def __init__(self, slug, segundos):
        self.slug, self.segundos, self.corpo, self.regras, self.paradas = slug, segundos, [], [], []

    def regra(self, pontos, parada):
        """pontos: [(instante, css)]; parada: o css do quadro sem movimento. Devolve a classe."""
        nome = f"m-{self.slug}-{len(self.regras)}"
        quadros = "".join(f"{100 * t:.1f}%{{{css}}}" for t, css in pontos)
        self.regras.append(f"@keyframes {nome}{{{quadros}}}\n.{nome}{{animation:{nome} {self.segundos}s linear infinite}}")
        self.paradas.append(f".{nome}{{animation:none;{parada}}}")
        return nome

    def surge(self, t, ate=0.95):
        """Aparece no instante t e fica até o fim do ciclo."""
        return self.regra([(0, "opacity:0"), (t, "opacity:0"), (min(t + 0.03, ate), "opacity:1"), (ate, "opacity:1"), (1, "opacity:0")],
                          "opacity:1")

    def pisca(self, ini, fim, base=0.0, parada=0.0):
        """Acende entre ini e fim."""
        return self.regra([(0, f"opacity:{base}"), (ini, f"opacity:{base}"), (ini + 0.02, "opacity:1"), (fim, "opacity:1"),
                           (min(fim + 0.03, 1), f"opacity:{base}"), (1, f"opacity:{base}")], f"opacity:{parada or base}")

    def anda(self, pontos):
        """pontos: [(chega, sai, dx, dy)]: fica parado em cada posição e desliza entre elas."""
        quadros = []
        for chega, sai, dx, dy in pontos:
            quadros += [(chega, f"transform:translate({dx}px,{dy}px)"), (sai, f"transform:translate({dx}px,{dy}px)")]
        return self.regra(quadros, quadros[-1][1])

    def poe(self, *partes):
        self.corpo += partes

    def svg(self):
        return f'<svg class="mini" viewBox="0 0 240 120" aria-hidden="true" focusable="false">{"".join(self.corpo)}</svg>'


def ret(x, y, l, a, classe, r=3, extra=""):
    return f'<rect x="{x:g}" y="{y:g}" width="{l:g}" height="{a:g}" rx="{r}" class="{classe}"{extra}/>'


def bola(x, y, r, classe):
    return f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" class="{classe}"/>'


def linha(x1, y1, x2, y2, classe):
    return f'<path d="M{x1:g} {y1:g}L{x2:g} {y2:g}" class="{classe}"/>'


def grupo(classe, *partes):
    return f'<g class="{classe}">{"".join(partes)}</g>'


def memoria(x, y, apagados=()):
    """Quadro de 3 x 3 pontos, a memória da rede."""
    return ret(x - 15, y - 15, 30, 30, "b", 6) + "".join(
        bola(x - 8 + 8 * (i % 3), y - 8 + 8 * (i // 3), 2.6, "f" if i in apagados else "t") for i in range(9))


def _sequencia(m, portas):
    """A memória passa de bloco em bloco. Com portas, só parte dela muda a cada um."""
    xs = [24 + 33 * i for i in range(6)]
    tempos = [0.04 + 0.14 * i for i in range(6)]
    for x, t in zip(xs, tempos):
        m.poe(ret(x - 12, 82, 24, 24, "b", 4), ret(x - 12, 82, 24, 24, "a " + m.regra(
            [(0, "opacity:0"), (t, "opacity:0"), (t + 0.03, "opacity:1"), (t + 0.11, "opacity:1"), (t + 0.16, "opacity:.28"),
             (0.95, "opacity:.28"), (1, "opacity:0")], "opacity:.28"), 4))
        m.poe(linha(x, 78, x, 54, "xa " + m.pisca(t + 0.02, t + 0.1)))
    passos = [(0, tempos[0] + 0.1, 0, 0)] + [(t, t + 0.1, x - xs[0], 0) for x, t in zip(xs[1:], tempos[1:])] + [(0.96, 1, xs[-1] - xs[0], 0)]
    dentro = memoria(xs[0], 34, (2, 4, 6))
    for i, k in enumerate((2, 4, 6)):
        dentro += bola(xs[0] - 8 + 8 * (k % 3), 26 + 8 * (k // 3), 2.6, "a " + m.surge(tempos[2 * i if portas else i] + 0.06))
    if portas:
        sobe = [(0, "transform:translateY(0)")]
        for t in tempos[::2]:
            sobe += [(t, "transform:translateY(0)"), (t + 0.03, "transform:translateY(-12px)"), (t + 0.1, "transform:translateY(-12px)"),
                     (t + 0.12, "transform:translateY(0)")]
        classe = m.regra(sobe + [(1, "transform:translateY(0)")], "")
        dentro += grupo(classe, ret(xs[0] - 22, 19, 4, 30, "a", 2)) + ret(xs[0] + 18, 19, 4, 30, "a", 2)
    m.poe(grupo(m.anda(passos), dentro), bola(225, 34, 8, "b"), bola(225, 34, 8, ("l " if portas else "r ") + m.surge(0.88)))


def rnn(m):
    _sequencia(m, False)


def gru(m):
    _sequencia(m, True)


def transformer(m):
    xs = [24 + 38.4 * i for i in range(6)]
    for x in xs:
        m.poe(ret(x - 12, 82, 24, 24, "b", 4))
    for n, i in enumerate((0, 3, 5, 1)):
        ini, fim = 0.03 + 0.23 * n, 0.22 + 0.23 * n
        arcos = "".join(f'<path d="M{xs[i]:g} 80Q{(xs[i] + x) / 2:g} {80 - 0.62 * abs(xs[i] - x) - 10:g} {x:g} 80" class="xa"/>'
                        for j, x in enumerate(xs) if j != i)
        m.poe(grupo(m.pisca(ini, fim, parada=1 if n == 1 else 0), arcos, ret(xs[i] - 12, 82, 24, 24, "a", 4)))


def _tom(i):
    """Um tom fixo para cada quadradinho da imagem de exemplo."""
    return 0.12 + ((i * 37 + i * i * 11) % 9) / 11


def cnn(m):
    for i in range(64):
        m.poe(ret(18 + 11 * (i % 8), 16 + 11 * (i // 8), 10, 10, "a", 1, f' opacity="{_tom(i):.2f}"'))
    posicoes = [(dx, dy) for dy in (0, 27, 55) for dx in (0, 27, 55)]
    tempos = [0.03 + 0.095 * k for k in range(9)]
    m.poe(grupo(m.anda([(t if k else 0, t + 0.07, dx, dy) for k, (t, (dx, dy)) in enumerate(zip(tempos, posicoes))] + [(0.97, 1, 55, 55)]),
                ret(17, 15, 34, 34, "xt", 3)))
    m.poe(linha(118, 60, 138, 60, "x"), '<path d="M133 55l6 5l-6 5" class="x"/>')
    for k, t in enumerate(tempos):
        x, y = 152 + 24 * (k % 3), 25 + 24 * (k // 3)
        m.poe(ret(x, y, 21, 21, "b"), grupo(m.surge(t + 0.03), ret(x, y, 21, 21, "a", 3, f' opacity="{_tom(3 * k + 2):.2f}"')))


def cnn_recorrentes(m):
    for i in range(15):
        m.poe(ret(14 + 14.2 * i, 92, 12, 16, "a", 2, f' opacity="{_tom(i):.2f}"'))
    tempos = [0.04 + 0.18 * k for k in range(5)]
    m.poe(grupo(m.anda([(t if k else 0, t + 0.12, 42.6 * k, 0) for k, t in enumerate(tempos)] + [(0.97, 1, 170.4, 0)]),
                ret(12, 89, 43, 22, "xt", 3)))
    for k, t in enumerate(tempos):
        x = 33 + 42.6 * k
        m.poe(linha(x, 86, x, 76, "x"), ret(x - 10, 54, 20, 20, "b"), ret(x - 10, 54, 20, 20, "a " + m.surge(t + 0.04)))
    m.poe(grupo(m.anda([(0, tempos[0] + 0.14, 0, 0)] + [(t + 0.06, t + 0.14, 42.6 * (k + 1), 0) for k, t in enumerate(tempos[1:])]
                       + [(0.97, 1, 170.4, 0)]), memoria(33, 26)))


def _arvore(m, x, y, escala, t, voto, lado):
    """Uma árvore de dois níveis; o caminho aceso vai da raiz a uma das quatro folhas."""
    e = escala
    filhos = [(x - 16 * e, y + 24 * e), (x + 16 * e, y + 24 * e)]
    folhas = [(x - 24 * e, y + 48 * e), (x - 8 * e, y + 48 * e), (x + 8 * e, y + 48 * e), (x + 24 * e, y + 48 * e)]
    p = "".join(linha(x, y, *f, "x") for f in filhos)
    p += "".join(linha(*filhos[i // 2], *f, "x") for i, f in enumerate(folhas))
    p += "".join(bola(*f, 4.5 * e, "b") for f in [(x, y)] + filhos + folhas)
    meio, fim = filhos[lado // 2], folhas[lado]
    p += grupo(m.surge(t), bola(x, y, 4.5 * e, "a"))
    p += grupo(m.surge(t + 0.06), linha(x, y, *meio, "xa"), bola(*meio, 4.5 * e, "a"))
    p += grupo(m.surge(t + 0.12), linha(*meio, *fim, "xa"), bola(*fim, 5.5 * e, voto))
    return p


def random_forest(m):
    for k, (x, voto, lado) in enumerate([(36, "r", 1), (100, "l", 0), (164, "r", 3)]):
        m.poe(_arvore(m, x, 16, 1, 0.04 + 0.2 * k, voto, lado), ret(x - 8, 90, 16, 16, "b"),
              ret(x - 8, 90, 16, 16, f"{voto} " + m.surge(0.2 + 0.2 * k)))
    m.poe(linha(176, 98, 198, 98, "x"), bola(216, 98, 11, "b"), bola(216, 98, 11, "r " + m.surge(0.74)))


def boosting(m):
    for k, (x, altura, lado) in enumerate([(34, 40, 2), (112, 20, 1), (190, 7, 2)]):
        t = 0.04 + 0.29 * k
        m.poe(_arvore(m, x, 14, 0.8, t, "a", lado))
        m.poe(ret(x - 9, 68, 18, 42, "b"), grupo(m.surge(t + 0.17), ret(x - 9, 110 - altura, 18, altura, "r")))
        if k < 2:
            m.poe(f'<path d="M{x + 16} 92h38m-6 -5l6 5l-6 5" class="xa {m.surge(t + 0.22)}"/>')


def vizinhos(m):
    pontos = [(30, 24, "l"), (52, 52, "l"), (28, 78, "l"), (64, 92, "l"), (78, 30, "l"), (92, 70, "l"), (60, 70, "l"),
              (148, 46, "r"), (176, 26, "r"), (186, 62, "r"), (208, 40, "r"), (170, 88, "r"), (212, 84, "r"), (198, 104, "r")]
    m.poe(*(bola(x, y, 5, c) for x, y, c in pontos))
    cresce = m.regra([(0, "transform:scale(.1);opacity:0"), (0.2, "transform:scale(.1);opacity:1"), (0.5, "transform:scale(1);opacity:1"),
                      (0.95, "transform:scale(1);opacity:1"), (1, "transform:scale(1);opacity:0")], "")
    m.poe(f'<g style="transform:translate(122px,62px)"><g class="{cresce}"><circle r="30.5" class="xa" vector-effect="non-scaling-stroke"/></g></g>')
    m.poe(linha(122, 62, 148, 46, "xt " + m.surge(0.5)), grupo(m.surge(0.06), bola(122, 62, 7, "t")), bola(122, 62, 7, "r " + m.surge(0.62)))


def regressao_logistica(m):
    m.poe(linha(120, 10, 120, 110, "x"))
    for k, v in enumerate([38, -22, 56, -64, 30, 18]):
        x, y = (120, 14 + 12 * k) if v > 0 else (120 + v, 14 + 12 * k)
        m.poe(ret(x, y, abs(v), 8, ("r " if v > 0 else "l ") + m.surge(0.05 + 0.1 * k), 2))
    m.poe(linha(40, 92, 200, 92, "x"), ret(120, 97, 56, 12, "r " + m.surge(0.72), 2))


def mlp(m):
    camadas = [(28, 4, 0.04), (94, 5, 0.26), (160, 4, 0.48), (216, 1, 0.7)]
    ys = [[60 + 23 * (i - (n - 1) / 2) for i in range(n)] for _, n, _ in camadas]
    for (x1, _, t), (x2, _, _), a, b in zip(camadas, camadas[1:], ys, ys[1:]):
        fios = "".join(f"M{x1:g} {i:g}L{x2:g} {j:g}" for i in a for j in b)
        m.poe(f'<path d="{fios}" class="x" style="stroke-width:.8"/><path d="{fios}" class="xa {m.pisca(t + 0.06, t + 0.2)}" style="stroke-width:1"/>')
    for k, ((x, _, t), lista) in enumerate(zip(camadas, ys)):
        for i, y in enumerate(lista):
            r, cor = (11, "r") if k == 3 else (7, "a")
            m.poe(bola(x, y, r, "b"))
            if (i + k) % 3 != 1 or k == 3:
                m.poe(bola(x, y, r, f"{cor} {m.surge(t)}"))


def fundacao(m):
    for k in range(5):
        y, voto = 10 + 17 * k, "rllrl"[k]
        m.poe(grupo(m.surge(0.04 + 0.08 * k), *(ret(14 + 15 * i, y, 12, 11, "a", 2, f' opacity="{_tom(4 * k + i):.2f}"') for i in range(4)),
                    bola(84, y + 5.5, 5, voto)))
    m.poe(grupo(m.surge(0.5), *(ret(14 + 15 * i, 99, 12, 11, "t", 2, f' opacity="{_tom(i + 30):.2f}"') for i in range(4)),
                '<text x="84" y="109">?</text>'))
    m.poe('<path d="M100 60h24m-6 -5l6 5l-6 5" class="x"/>', ret(132, 30, 60, 60, "b", 8))
    for i in range(16):
        x, y = 144 + 12 * (i % 4), 42 + 12 * (i // 4)
        m.poe(bola(x, y, 3, "t" if i % 3 else "f"), bola(x, y, 3, "a " + m.pisca(0.6 + 0.04 * (i % 4), 0.66 + 0.04 * (i % 4))))
    m.poe('<path d="M196 60h14m-5 -5l6 5l-6 5" class="x"/>', bola(224, 60, 9, "b"), bola(224, 60, 9, "r " + m.surge(0.8)))


DESENHOS = {"rnn": (rnn, 8), "gru": (gru, 8), "transformer": (transformer, 8), "cnn": (cnn, 8), "cnn-recorrentes": (cnn_recorrentes, 8),
            "random-forest": (random_forest, 7), "boosting": (boosting, 7), "vizinhos": (vizinhos, 6),
            "regressao-logistica": (regressao_logistica, 6), "mlp": (mlp, 6), "fundacao": (fundacao, 7)}
MINIATURAS = {}
for _slug, (_desenho, _segundos) in DESENHOS.items():
    MINIATURAS[_slug] = Mini(_slug, _segundos)
    _desenho(MINIATURAS[_slug])


def css():
    regras = "\n".join(r for m in MINIATURAS.values() for r in m.regras)
    paradas = "\n".join(r for m in MINIATURAS.values() for r in m.paradas)
    return f"{ESTILO}{regras}\n@media (prefers-reduced-motion: reduce) {{\n{paradas}\n}}\n"
