"""Gráficos interativos (Plotly) desenhados a partir das tabelas da versão completa.

Cada tabela de site/dados/tabelas.json traz as células como texto, do jeito que aparecem na página, e o tipo de gráfico:
  - "intervalos": comparações (diferença e IC de 95%); ponto cheio = significativa, vazado = não significativa;
  - "calor": acurácia com modelos nas linhas e conjuntos nas colunas; quanto mais forte o azul, maior;
  - "halteres": células "antes → depois", com a seta do antes (cinza) ao depois (laranja).
Os números são lidos das próprias células, então o gráfico e a tabela sempre mostram os mesmos valores.
"""
import json
import re
import textwrap

import numpy as np
from plotly.subplots import make_subplots

import idioma
from graficos import AZUL, CINZA, FRACO, FUNDO, GRADE, TEXTO, _layout
from traducao import so_frases

LARANJA = "#f0883e"
CALOR = [[0, "#1c2533"], [0.45, "#1f5fae"], [1, "#8cc8ff"]]
NAO_DESTACAR = re.compile(r"Diferença|IC 95|p \(|Significativa|Parâmetros|Perda|pontos", re.I)
MENOR_MELHOR = re.compile(r"(legítimo|outro malware) acusad|alarme falso|falsos? positivos?|menos de 50%", re.I)
NUM = r"[−-]?\d+(?:,\d+)?"
IC_CELULA = re.compile(rf"({NUM}) \(({NUM}) a ({NUM}); p (< ?0,001|{NUM})\)")


def limpa(v):
    return re.sub(r"<[^>]+>", "", str(v if v is not None else "")).replace("`", "").strip()


def _num(s):
    return float(s.replace("−", "-").replace(",", "."))


def valor(celula):
    """O número de uma célula ("0,951 ± 0,01", "94%", "a → b" conta o b); nan quando a célula não é um número."""
    s = limpa(celula).split("→")[-1].strip()
    m = re.fullmatch(r"([−-]?\d+(?:\.\d{3})*(?:,\d+)?)%?\s*(?:±.*|\(.*\))?", s)
    return float(m.group(1).replace(".", "").replace(",", ".").replace("−", "-")) if m else np.nan


def quebra(texto, largura):
    if idioma.atual == "en":      # traduz antes de quebrar a linha: depois, a expressão estaria partida
        texto = so_frases(str(texto))
    return "<br>".join(textwrap.wrap(str(texto), largura, break_long_words=False)) or str(texto)


def _figura(fig, altura, rotulos, titulo_x=None, titulo_curto=None, largura_minima=None, **extra):
    """Aplica o tema e devolve o dicionário (data, layout) pronto para o Plotly no navegador."""
    d = json.loads(fig.to_json())
    lay = _layout(altura, **extra)
    for chave, v in d["layout"].items():
        if chave.startswith(("xaxis", "yaxis")) or chave in ("annotations", "shapes"):
            lay[chave] = v
    for chave in [k for k in lay if k.startswith("xaxis")]:
        lay[chave].update(gridcolor=GRADE, zeroline=lay[chave].get("zeroline", False), fixedrange=True,
                          tickfont=dict(color=FRACO, size=12))
    for chave in [k for k in lay if k.startswith("yaxis")]:
        lay[chave].update(showgrid=False, zeroline=False, fixedrange=True, ticks="")
    for a in lay.get("annotations", []):  # títulos dos painéis
        if a.get("yref") == "paper" and a.get("y", 0) >= 1:
            a["font"] = dict(size=12, color=TEXTO)
    if titulo_x:
        lay.setdefault("annotations", []).append(dict(
            name="titulo_x", text=titulo_x, xref="paper", yref="paper", x=0.5, y=0, yshift=-38, xanchor="center",
            yanchor="top", showarrow=False, font=dict(size=12, color=FRACO)))
    if any(k.startswith("xaxis2") for k in lay) or extra.get("legenda_topo"):
        lay["legend"] = dict(orientation="h", x=0, xanchor="left", yref="container", y=1, yanchor="top",
                             font=dict(size=12))
    lay.pop("legenda_topo", None)
    lay["meta"] = dict(rotulos=rotulos, titulo_curto=titulo_curto, largura_minima=largura_minima)
    return dict(data=d["data"], layout=lay)


def _y(fig, rotulos, largura, k):
    for j in range(1, k + 1):
        fig.update_yaxes(tickvals=list(range(len(rotulos))), ticktext=[quebra(r, largura) for r in rotulos],
                         range=[len(rotulos) - 0.5, -0.5], showticklabels=j == 1, automargin=True, row=1, col=j)


def _altura(n, extra=0):
    return int((34 if n <= 12 else 28) * n + 130 + extra)


# ------------------------------------------------------------------------------------------------------------ intervalos
def intervalos(t):
    cols, linhas = t["colunas"], t["linhas"]
    rotulos = [limpa(r[0]) for r in linhas]
    col = {c: [r[i] for r in linhas] for i, c in enumerate(cols)}
    paineis = []
    if "IC 95%" in cols:  # formato longo: uma comparação por linha
        dif = next(c for c in cols if c.startswith("Diferença"))
        pcol = next((c for c in cols if c.startswith("p (")), None)
        itens = []
        for i in range(len(linhas)):
            lo, hi = [_num(x) for x in re.findall(NUM, limpa(col["IC 95%"][i]))[:2]]
            p = limpa(col[pcol][i]) if pcol else ""
            sig = (col["Significativa?"][i] == "sim") if "Significativa?" in col else (p.startswith("<") or _num(p) < 0.05)
            itens.append(dict(d=_num(limpa(col[dif][i])), lo=lo, hi=hi, sig=sig, p=p))
        paineis.append(("", itens))
    else:  # formato largo: uma coluna por conjunto de teste, cada uma num painel
        for c in cols[1:]:
            ms = [IC_CELULA.fullmatch(limpa(v)) for v in col[c]]
            if not any(ms):
                continue
            paineis.append((c, [dict(d=_num(m[1]), lo=_num(m[2]), hi=_num(m[3]), p=m[4],
                                     sig=m[4].startswith("<") or _num(m[4]) < 0.05) if m else None for m in ms]))
    k, n = len(paineis), len(rotulos)
    fig = make_subplots(rows=1, cols=k, shared_yaxes=True, horizontal_spacing=0.03 if k > 1 else 0,
                        subplot_titles=[quebra(p, 18) for p, _ in paineis] if k > 1 else None)
    for j, (titulo, itens) in enumerate(paineis, 1):
        for sig in (True, False):
            sel = [(y, it) for y, it in enumerate(itens) if it and it["sig"] == sig]
            if not sel:
                continue
            cor = AZUL if sig else CINZA
            fig.add_scatter(
                row=1, col=j, x=[it["d"] for _, it in sel], y=[y for y, _ in sel], mode="markers", showlegend=False,
                marker=dict(size=10, color=cor if sig else FUNDO, line=dict(width=2, color=cor)),
                error_x=dict(type="data", symmetric=False, array=[it["hi"] - it["d"] for _, it in sel],
                             arrayminus=[it["d"] - it["lo"] for _, it in sel], color=cor, thickness=2.5, width=0),
                hovertemplate="%{text}<extra></extra>",
                text=[f"<b>{rotulos[y]}</b>" + (f"<br>{titulo}" if titulo else "")
                      + f"<br>Diferença: {it['d']:+.1f} pontos".replace(".", ",").replace("-", "−")
                      + f"<br>IC 95%: {it['lo']:.1f} a {it['hi']:.1f}".replace(".", ",").replace("-", "−")
                      + (f"<br>p (Holm): {it['p']}" if it["p"] else "")
                      + ("<br>significativa" if sig else "<br>não significativa") for y, it in sel])
        vals = [abs(v) for it in itens if it for v in (it["lo"], it["hi"])]
        lim = max(max(vals) * 1.12, 0.5)
        fig.update_xaxes(range=[-lim, lim], zeroline=True, zerolinecolor=FRACO, zerolinewidth=1.2, nticks=5,
                         row=1, col=j)
    for nome, cor, cheio in [("Significativa (p de Holm < 0,05)", AZUL, True), ("Não significativa", CINZA, False)]:
        fig.add_scatter(x=[None], y=[None], mode="markers", name=nome, row=1, col=1,
                        marker=dict(size=10, color=cor if cheio else FUNDO, line=dict(width=2, color=cor)))
    _y(fig, rotulos, 34 if k > 1 else 52, k)
    return _figura(fig, _altura(n, 30 if k > 1 else 0), rotulos,
                   "Diferença em pontos (positiva: o primeiro termo da comparação é maior)", "Diferença em pontos",
                   largura_minima=(170 + 120 * k) if k > 1 else None,
                   margin=dict(l=10, r=20, t=95 if k > 1 else 60, b=70))


# --------------------------------------------------------------------------------------------------------------- calor
def calor(t):
    cols, linhas = t["colunas"], t["linhas"]
    rotulos = [limpa(r[0]) for r in linhas]
    ign = set(t.get("ignorar", []))
    usar = [i for i, c in enumerate(cols) if i > 0 and c not in ign and not NAO_DESTACAR.search(c)
            and any(not np.isnan(valor(r[i])) for r in linhas)]
    V = np.array([[valor(r[i]) for i in usar] for r in linhas], dtype=float)
    lo, hi = np.nanmin(V), np.nanmax(V)
    norma = (V - lo) / (hi - lo) if hi > lo else np.full_like(V, 0.5)
    n, k = V.shape
    nomes = [cols[i] for i in usar]
    xs = [quebra(c, 14 if k <= 5 else 11) for c in nomes]
    fig = make_subplots(rows=1, cols=1)
    fig.add_heatmap(z=[[None if np.isnan(v) else float(v) for v in linha] for linha in norma], x=list(range(k)),
                    y=list(range(n)), colorscale=CALOR, zmin=-0.08, zmax=1, showscale=False, xgap=2, ygap=2,
                    customdata=[[f"{nomes[j]}: {limpa(linhas[i][usar[j]]) or '—'}" for j in range(k)] for i in range(n)],
                    hovertemplate="<b>%{text}</b><br>%{customdata}<extra></extra>",
                    text=[[rotulos[i]] * k for i in range(n)])
    anot = []
    for j, c in enumerate(nomes):
        col = V[:, j]
        alvo = np.nanmin(col) if MENOR_MELHOR.search(c) else np.nanmax(col)
        for i in range(n):
            if np.isnan(col[i]):
                anot.append(dict(x=j, y=i, text="—", showarrow=False, font=dict(color=FRACO, size=12)))
                continue
            txt = limpa(linhas[i][usar[j]]).split(" ±")[0].split(" (")[0]
            if t.get("destacar") and col[i] == alvo and np.sum(col == alvo) < n:
                txt = f"<b>{txt}</b>"
            anot.append(dict(x=j, y=i, text=txt, showarrow=False,
                             font=dict(size=12, color="#0e1116" if norma[i, j] > 0.72 else TEXTO)))
    fig.update_layout(annotations=anot)
    fig.update_xaxes(tickvals=list(range(k)), ticktext=xs, side="top", showgrid=False, tickfont=dict(size=12), tickangle=0,
                     range=[-0.5, k - 0.5])
    fig.update_yaxes(tickvals=list(range(n)), ticktext=rotulos, range=[n - 0.5, -0.5], automargin=True)
    linhas_cab = max(x.count("<br>") + 1 for x in xs)
    d = _figura(fig, int(30 * n + 40 + 18 * linhas_cab), rotulos, largura_minima=int(30 + 7 * max(len(r) for r in rotulos) + 85 * k),
                margin=dict(l=10, r=10, t=20 + 18 * linhas_cab, b=10))
    d["layout"]["xaxis"]["tickfont"] = dict(color=TEXTO, size=12)
    d["layout"]["xaxis"]["showgrid"] = False
    d["layout"]["meta"]["rotulos"] = None  # os nomes ficam no eixo: o mapa rola de lado na tela estreita
    d["layout"]["meta"]["cabecalho"] = limpa(cols[0])
    return d


# ------------------------------------------------------------------------------------------------------------ halteres
def halteres(t):
    cols, linhas = t["colunas"], t["linhas"]
    rotulos = [limpa(r[0]) for r in linhas]
    leg = t.get("legenda") or ["Antes", "Depois"]
    paineis = [(c, [r[i] for r in linhas]) for i, c in enumerate(cols) if i > 0 and all("→" in str(r[i]) for r in linhas)]
    k, n = len(paineis), len(rotulos)
    fig = make_subplots(rows=1, cols=k, shared_yaxes=True, horizontal_spacing=0.04,
                        subplot_titles=[quebra(c, 18) for c, _ in paineis])
    anot = []
    for j, (titulo, celulas) in enumerate(paineis, 1):
        antes = np.array([valor(limpa(v).split("→")[0]) for v in celulas])
        depois = np.array([valor(v) for v in celulas])
        pct = any("%" in str(v) for v in celulas)
        a0, a1 = np.nanmin([antes, depois]), np.nanmax([antes, depois])
        folga = max(a1 - a0, 8 if pct else 0.04)
        rotular = k <= 3
        fig.update_xaxes(range=[a0 - folga * (0.3 if rotular else 0.12), a1 + folga * (0.3 if rotular else 0.12)],
                         nticks=5, ticksuffix="%" if pct else None, row=1, col=j)
        sufixo = "" if j == 1 else str(j)
        for y in range(n):
            if abs(depois[y] - antes[y]) > folga * 0.04:
                anot.append(dict(x=depois[y], y=y, ax=antes[y], ay=y, xref=f"x{sufixo}", yref=f"y{sufixo}",
                                 axref=f"x{sufixo}", ayref=f"y{sufixo}", showarrow=True, arrowhead=2, arrowsize=1.1,
                                 arrowwidth=2, arrowcolor="#4a5361", standoff=7, startstandoff=6, text=""))
        textos = [f"<b>{rotulos[y]}</b>" + (f"<br>{titulo}" if k > 1 else "") + f"<br>{leg[0]} → {leg[1]}: "
                  + limpa(celulas[y]) for y in range(n)]
        fig.add_scatter(row=1, col=j, x=antes.tolist(), y=list(range(n)), mode="markers", showlegend=False,
                        marker=dict(size=10, color=CINZA, line=dict(width=1.5, color=FUNDO)), text=textos,
                        hovertemplate="%{text}<extra></extra>")
        fig.add_scatter(row=1, col=j, x=depois.tolist(), y=list(range(n)), showlegend=False,
                        mode="markers+text" if rotular else "markers",
                        text=[limpa(v).split("→")[-1].split(" (")[0].strip() for v in celulas] if rotular else None,
                        textposition=["middle left" if depois[y] < antes[y] else "middle right" for y in range(n)],
                        textfont=dict(size=11, color=TEXTO), customdata=textos,
                        marker=dict(size=11, color=LARANJA, line=dict(width=1.5, color=FUNDO)),
                        hovertemplate="%{customdata}<extra></extra>")
    for nome, cor in [(leg[0], CINZA), (leg[1], LARANJA)]:
        fig.add_scatter(x=[None], y=[None], mode="markers", name=nome, row=1, col=1, marker=dict(size=10, color=cor))
    _y(fig, rotulos, 34, k)
    d = _figura(fig, _altura(n, 30), rotulos, largura_minima=(170 + 115 * k) if k > 2 else None,
                margin=dict(l=10, r=20, t=95, b=40), legenda_topo=True)
    d["layout"]["annotations"] = d["layout"].get("annotations", []) + anot
    return d


GRAFICOS_TABELA = {"intervalos": intervalos, "calor": calor, "halteres": halteres}
