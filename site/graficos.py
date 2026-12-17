"""Gráficos interativos (Plotly) da página, calculados direto dos resultados em experimento/results/analises.

Cada função devolve um dicionário com a figura ("figura": data e layout do Plotly), uma descrição curta ("descricao", para
leitores de tela) e, quando faz sentido, a tabela com os números exatos ("tabela": HTML).
"""
from pathlib import Path

import numpy as np
import pandas as pd

R = Path(__file__).resolve().parents[1] / "experimento" / "results" / "analises"

# Cores do tema escuro da página
FUNDO, TEXTO, FRACO, GRADE = "#161b22", "#d5dae1", "#8b949e", "#2a313c"
AZUL, VERDE, ROXO, CINZA = "#4493f8", "#3fb950", "#a371f7", "#8b949e"
# Do mais fácil ao mais difícil: o mesmo esquema nos gráficos de testes e de ataques
NIVEIS = [("#c9d1d9", "circle-open"), ("#f0883e", "square"), ("#f85149", "diamond")]

NOMES = {
    "RNN": "RNN", "LSTM": "LSTM", "GRU": "GRU", "LOGREG": "Regressão logística",
    "RANDOM_FOREST": "Random Forest (bytes)", "CAMPOS": "Random Forest (campos)",
    "CAMPOS_SEM_ORIGEM": "Random Forest (campos sem origem)", "XCEPTION": "CNN do grupo (Xception)",
    "CNN+RNN": "Média da CNN e da RNN", "CNN_PEQUENA": "CNN pequena",
}


def num(v, casas=3):
    return f"{v:.{casas}f}".replace(".", ",").replace("-", "−")


def pct(v, casas=1):
    return num(100 * v, casas) + "%"


def _layout(altura, **extra):
    base = dict(
        height=altura, autosize=True, paper_bgcolor=FUNDO, plot_bgcolor=FUNDO, separators=",.", dragmode=False,
        font=dict(family='system-ui, -apple-system, "Segoe UI", Roboto, sans-serif', size=13, color=TEXTO),
        margin=dict(l=10, r=20, t=50, b=50),
        hoverlabel=dict(bgcolor="#0e1116", bordercolor=GRADE, font=dict(color=TEXTO, size=13)),
        legend=dict(orientation="h", x=0, xanchor="left", y=1.02, yanchor="bottom", font=dict(size=12)),
    )
    base.update(extra)
    return base


def _eixo_x(titulo, **extra):
    return dict(title=dict(text=titulo, font=dict(size=12, color=FRACO)), gridcolor=GRADE, zeroline=False,
                fixedrange=True, tickfont=dict(color=FRACO), **extra)


def _eixo_y(rotulos):
    return dict(tickvals=list(range(len(rotulos))), ticktext=rotulos, range=[len(rotulos) - 0.5, -0.5],
                showgrid=False, zeroline=False, fixedrange=True, automargin=True, ticks="", ticklen=0)


def _tabela(df, melhor=(), menor=()):
    """Tabela HTML; nas colunas de `melhor` marca o maior valor (o menor nas de `menor`). Os valores comparados vêm da
    coluna oculta '<coluna>__v'."""
    colunas = [c for c in df.columns if not c.endswith("__v")]
    linhas = []
    for _, r in df.iterrows():
        celulas = []
        for c in colunas:
            classe = ""
            if c in melhor or c in menor:
                v = df[c + "__v"]
                alvo = v.min() if c in menor else v.max()
                classe = ' class="melhor"' if r[c + "__v"] == alvo else ""
            celulas.append(f"<td{classe}>{r[c]}</td>")
        linhas.append("<tr>" + "".join(celulas) + "</tr>")
    cab = "".join(f"<th>{c}</th>" for c in colunas)
    return f'<table><thead><tr>{cab}</tr></thead><tbody>{"".join(linhas)}</tbody></table>'


# --------------------------------------------------------------------------------------------- a RNN e os mesmos bytes
def modelos_bytes():
    rodadas = pd.read_csv(R / "campos_decodificados" / "metricas_por_rodada.csv")
    principal = rodadas[rodadas.protocol == "principal"]
    ordem = ["RNN", "LSTM", "GRU", "LOGREG", "RANDOM_FOREST"]
    rng = np.random.default_rng(0)
    data, anot = [], []
    for y, m in enumerate(ordem):
        g = principal[principal.model == m].sort_values("round")
        cor = AZUL if m in ("RNN", "LSTM", "GRU") else CINZA
        data.append(dict(type="scatter", mode="markers", x=g.balanced_accuracy.tolist(),
                         y=(y + rng.uniform(-0.2, 0.2, len(g))).tolist(), showlegend=False,
                         marker=dict(size=7, color=cor, opacity=0.35, line=dict(width=0)),
                         text=[f"{NOMES[m]}<br>divisão {i + 1}: {num(v)}" for i, v in enumerate(g.balanced_accuracy)],
                         hovertemplate="%{text}<extra></extra>"))
        media, dp = g.balanced_accuracy.mean(), g.balanced_accuracy.std()
        data.append(dict(type="scatter", mode="markers", x=[media], y=[y], showlegend=False,
                         marker=dict(size=15, color=cor, line=dict(width=2, color=FUNDO)),
                         text=[f"<b>{NOMES[m]}</b><br>média de {len(g)} divisões: {num(media)} ± {num(dp)}"],
                         hovertemplate="%{text}<extra></extra>"))
        anot.append(dict(x=1, xref="paper", xanchor="left", y=y, yref="y", text=f"<b>{num(media)}</b>",
                         showarrow=False, xshift=8, font=dict(size=13)))
    for nome, cor in [("Redes recorrentes", AZUL), ("Modelos que tratam os bytes como tabela", CINZA)]:
        data.append(dict(type="scatter", mode="markers", x=[None], y=[None], name=nome,
                         marker=dict(size=11, color=cor)))
    figura = dict(data=data, layout=_layout(
        340, margin=dict(l=10, r=60, t=40, b=50), annotations=anot,
        xaxis=_eixo_x("Acurácia balanceada (cada ponto claro é uma divisão; o maior é a média)", tickformat=".2f"),
        yaxis=_eixo_y([NOMES[m] for m in ordem]),
        meta=dict(rotulos=[NOMES[m] for m in ordem], titulo_curto="Acurácia balanceada")))
    linhas = []
    for m in ordem:
        g = principal[principal.model == m]
        linha = {"Modelo (mesmos bytes)": NOMES[m]}
        for rotulo, col in [("Acurácia balanceada", "balanced_accuracy"), ("AUC-ROC", "auc"),
                            ("Ransomwares detectados", "recall"), ("Legítimos aceitos", "specificity")]:
            linha[rotulo] = f"{num(g[col].mean())} ± {num(g[col].std())}"
            linha[rotulo + "__v"] = round(g[col].mean(), 3)
        linhas.append(linha)
    df = pd.DataFrame(linhas)
    return dict(figura=figura, tabela=_tabela(df, melhor=[c for c in df.columns[1:] if not c.endswith("__v")]),
                descricao="Acurácia balanceada de cinco modelos sobre os mesmos bytes, em 20 divisões: as faixas se sobrepõem.")


# ------------------------------------------------------------------------------------- representação: campos x bytes
def representacao():
    rodadas = pd.read_csv(R / "campos_decodificados" / "metricas_por_rodada.csv")
    testes = [("principal", "Mesma coleta"), ("familia", "Famílias nunca vistas"), ("externo", "Conjunto de 2024")]
    modelos = [("CAMPOS", "Random Forest com os 41 campos", VERDE), ("RANDOM_FOREST", "Random Forest com os bytes", CINZA),
               ("GRU", "GRU com os bytes", ROXO), ("RNN", "RNN com os bytes", AZUL)]
    media = rodadas.groupby(["model", "protocol"]).balanced_accuracy.agg(["mean", "std", "count"])
    data, anot, linhas = [], [], []
    for m, nome, cor in modelos:
        v = [media.loc[(m, p), "mean"] for p, _ in testes]
        data.append(dict(type="scatter", mode="lines+markers", x=[t.replace(" ", "<br>", 1) for _, t in testes], y=v, name=nome,
                         line=dict(color=cor, width=3), marker=dict(size=10, color=cor, line=dict(width=2, color=FUNDO)),
                         text=[f"<b>{nome}</b><br>{t}: {num(media.loc[(m, p), 'mean'])} ± {num(media.loc[(m, p), 'std'])}"
                               f" ({int(media.loc[(m, p), 'count'])} rodadas)" for p, t in testes],
                         hovertemplate="%{text}<extra></extra>"))
        anot.append(dict(x=testes[-1][1].replace(" ", "<br>", 1), y=v[-1], text=num(v[-1]), showarrow=False, xanchor="left", xshift=10,
                         font=dict(color=cor, size=13)))
        linha = {"Acurácia balanceada": nome}
        for p, t in testes:
            linha[t] = num(media.loc[(m, p), "mean"])
            linha[t + "__v"] = round(media.loc[(m, p), "mean"], 3)
        linhas.append(linha)
    figura = dict(data=data, layout=_layout(
        380, annotations=anot, margin=dict(l=10, r=60, t=90, b=40), hovermode="closest",
        legend=dict(orientation="h", x=0, xanchor="left", y=1.04, yanchor="bottom", font=dict(size=12)),
        xaxis=dict(fixedrange=True, showgrid=False, tickangle=0, automargin=True, tickfont=dict(color=TEXTO, size=13)),
        yaxis=dict(title=dict(text="Acurácia balanceada", font=dict(size=12, color=FRACO)), gridcolor=GRADE,
                   fixedrange=True, tickformat=".2f", range=[0.76, 1.0], tickfont=dict(color=FRACO), automargin=True)))
    df = pd.DataFrame(linhas)
    return dict(figura=figura, tabela=_tabela(df, melhor=[t for _, t in testes]),
                descricao="Do teste mais fácil ao mais difícil, o Random Forest com campos perde pouco; os modelos sobre bytes perdem mais.")


# ----------------------------------------------------------------- linhas de halteres com três níveis (testes, ataques)
def _niveis(linhas, niveis, titulo_x, formato, x_range, tickformat=None, ticksuffix=None, altura=None):
    """linhas: [(rótulo, [valor por nível], [texto do hover por nível])]; niveis: nomes da legenda."""
    data = []
    for y, (rotulo, valores, textos) in enumerate(linhas):
        data.append(dict(type="scatter", mode="lines", x=[min(valores), max(valores)], y=[y, y], showlegend=False,
                         hoverinfo="skip", line=dict(color="#3a4350", width=4)))
    for k, nivel in enumerate(niveis):
        cor, simbolo = NIVEIS[k]
        data.append(dict(type="scatter", mode="markers", name=nivel,
                         x=[valores[k] for _, valores, _ in linhas], y=list(range(len(linhas))),
                         marker=dict(size=13, color=cor, symbol=simbolo, line=dict(width=2.5 if k == 0 else 1.5,
                                                                                    color=cor if k == 0 else FUNDO)),
                         text=[f"<b>{rotulo}</b><br>{nivel}: {textos[k]}" for rotulo, _, textos in linhas],
                         hovertemplate="%{text}<extra></extra>"))
    x = _eixo_x(titulo_x, range=x_range)
    if tickformat:
        x["tickformat"] = tickformat
    if ticksuffix:
        x["ticksuffix"] = ticksuffix
    return dict(data=data, layout=_layout(altura or max(280, 90 + 46 * len(linhas)), margin=dict(l=10, r=20, t=50, b=55),
                                          xaxis=x, yaxis=_eixo_y([r for r, _, _ in linhas]),
                                          meta=dict(rotulos=[r for r, _, _ in linhas], titulo_curto=titulo_x.split(" (")[0])))


def externos():
    e = pd.read_csv(R / "testes_externos" / "tabelas" / "metricas_por_seed.csv")
    ordem = ["CAMPOS", "CAMPOS_SEM_ORIGEM", "XCEPTION", "CNN+RNN", "CNN_PEQUENA", "RANDOM_FOREST", "GRU", "LSTM", "RNN"]
    conjuntos = [("interno", "Mesma coleta"), ("rands", "RanDS"), ("outras_fontes", "Outras fontes")]
    g = e.groupby(["model", "set"]).balanced_accuracy.agg(["mean", "std"])
    linhas = [(NOMES[m], [g.loc[(m, c), "mean"] for c, _ in conjuntos],
               [f"{num(g.loc[(m, c), 'mean'])} ± {num(g.loc[(m, c), 'std'])} (20 rodadas)" for c, _ in conjuntos])
              for m in ordem]
    figura = _niveis(linhas, [t for _, t in conjuntos], "Acurácia balanceada (média de 20 rodadas)", num,
                     [0.6, 1.0], tickformat=".1f")
    r = e.groupby(["set", "model"])[["recall", "specificity"]].mean()
    tab = []
    for m in ordem:
        linha = {"Modelo": NOMES[m]}
        for c, nome in [("rands", "RanDS"), ("outras_fontes", "Outras fontes")]:
            linha[f"{nome}: ransomware detectado"] = pct(r.recall[(c, m)], 0)
            linha[f"{nome}: ransomware detectado__v"] = round(r.recall[(c, m)], 2)
            linha[f"{nome}: legítimo acusado por engano"] = pct(1 - r.specificity[(c, m)], 0)
            linha[f"{nome}: legítimo acusado por engano__v"] = round(1 - r.specificity[(c, m)], 2)
        tab.append(linha)
    df = pd.DataFrame(tab)
    cols = [c for c in df.columns[1:] if not c.endswith("__v")]
    return dict(figura=figura, tabela=_tabela(df, melhor=[c for c in cols if "detectado" in c],
                                              menor=[c for c in cols if "acusado" in c]),
                descricao="Todos os modelos perdem desempenho no RanDS e nas outras fontes em relação à mesma coleta.")


def adulteracao():
    a = pd.read_csv(R / "adulteracao_cabecalho" / "metricas_por_seed.csv")
    m = a[a.set == "interno"].groupby(["model", "group", "attack"]).recall.mean()
    ataques = [(("nenhum", "nenhum"), "Sem ataque"), (("tudo", "copiar"), "Copiando os campos de 1 programa"),
               (("tudo", "melhor_de_20"), "Melhor de 20 tentativas")]
    ordem = ["CAMPOS", "RANDOM_FOREST", "RNN", "GRU"]
    linhas = [(NOMES[mod], [m[(mod, gr, at)] for (gr, at), _ in ataques],
               [f"{pct(m[(mod, gr, at)])} dos ransomwares detectados" for (gr, at), _ in ataques]) for mod in ordem]
    figura = _niveis(linhas, [t for _, t in ataques], "Ransomwares detectados no teste da mesma coleta (média de 20 divisões)",
                     pct, [0, 1.04], tickformat=".0%")
    return dict(figura=figura, tabela=None,
                descricao="Copiar campos ignorados pelo Windows derruba a detecção; a GRU vai de 94% a 17% no pior ataque.")


GRAFICOS = {"modelos_bytes": modelos_bytes, "representacao": representacao, "externos": externos,
            "adulteracao": adulteracao}
