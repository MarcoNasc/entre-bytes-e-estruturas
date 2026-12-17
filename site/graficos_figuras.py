"""Gráficos interativos (Plotly) das figuras da versão completa que não vêm de uma tabela.

Os números estão em site/dados/figuras.json, extraídos uma vez do notebook de resultados, já agregados (médias por
divisão, mediana das curvas de treino, curvas ROC médias etc.). A matriz de confusão e as curvas ROC dependem das
previsões de cada arquivo, que não estão neste repositório; por isso todas as figuras partem desse arquivo, e não dos CSVs.
"""
import json
from pathlib import Path

import numpy as np
from plotly.subplots import make_subplots

from graficos import CINZA, FRACO, FUNDO, GRADE, TEXTO, num
from graficos_tabelas import LARANJA, _figura, _y, quebra

DADOS = json.loads((Path(__file__).resolve().parent / "dados" / "figuras.json").read_text(encoding="utf-8"))

# Uma cor por modelo, a mesma em todas as figuras; o nome de cada linha fica sempre escrito no eixo.
CORES = {
    "CAMPOS": "#3fb950", "CAMPOS_SEM_ORIGEM": "#7ee787", "RANDOM_FOREST": "#4493f8", "GRU": "#f0883e",
    "LSTM": "#d2a8ff", "RNN": "#ff7b72", "LOGREG": "#8b949e", "XCEPTION": "#a371f7", "CNN_PEQUENA": "#e3b341",
    "CONV_GRU": "#56d4dd", "CONV_LSTM": "#db61a2", "CONV_RNN": "#ffa198", "CNN+RNN": "#79c0ff",
    "escalar_pequeno": "#f0883e", "escalar_grande": "#f0883e", "embedding_pequeno": "#4493f8",
    "embedding_grande": "#4493f8",
}
REGIOES = ["#3d5a80", "#5b8cc6", "#98c1d9", "#3fb950", "#e3b341", "#f0883e", "#6e7681"]
AZUL_T, LARANJA_T = "#4493f8", "#f0883e"


def _grade_y(d):
    """_figura apaga a grade horizontal (pensada para gráficos de linhas nomeadas); aqui ela volta."""
    for k, v in d["layout"].items():
        if k.startswith("yaxis"):
            v.update(showgrid=True, gridcolor=GRADE, tickfont=dict(color=FRACO, size=12), automargin=True)
    return d


def _rgba(cor, alfa):
    cor = cor.lstrip("#")
    return f"rgba({int(cor[:2], 16)},{int(cor[2:4], 16)},{int(cor[4:], 16)},{alfa})"


# ------------------------------------------------------------------------------- pontos por divisão + média e desvio
def _pontos(paineis, titulo_x, unidade="divisão", separador=None, largura_rotulo=26):
    """Uma linha por modelo: cada divisão (ou rodada) é um ponto claro; o ponto cheio e a barra, a média e o desvio."""
    titulos = list(paineis)
    ordem = paineis[titulos[0]]
    rotulos = [m["nome"] for m in ordem]
    k = len(titulos)
    fig = make_subplots(rows=1, cols=k, shared_yaxes=True, shared_xaxes=True, horizontal_spacing=0.03,
                        subplot_titles=titulos if k > 1 else None)
    rng = np.random.default_rng(7)
    todos = []
    for j, t in enumerate(titulos, 1):
        for y, m in enumerate(paineis[t]):
            cor = CORES.get(m["chave"], CINZA)
            v = [x for x in m["valores"] if x is not None]
            todos += v
            fig.add_scatter(row=1, col=j, x=v, y=(y + rng.uniform(-0.17, 0.17, len(v))).tolist(), mode="markers",
                            showlegend=False, marker=dict(size=5, color=_rgba(cor, 0.4), line=dict(width=0)),
                            hovertemplate=f"{m['nome']}<br>uma {unidade}: %{{x:.3f}}<extra></extra>")
            fig.add_scatter(row=1, col=j, x=[m["media"]], y=[y], mode="markers+text", showlegend=False,
                            marker=dict(size=9, color=cor, line=dict(width=1.5, color=FUNDO)),
                            error_x=dict(type="constant", value=m["dp"], color=cor, thickness=2, width=0),
                            text=[num(m["media"])], textposition="top center", textfont=dict(size=11, color=TEXTO),
                            hovertemplate=(f"<b>{m['nome']}</b>" + (f"<br>{t}" if k > 1 else "")
                                           + f"<br>média de {len(v)}: {num(m['media'])} ± {num(m['dp'])}<extra></extra>"))
    lo, hi = min(todos), max(todos)
    folga = (hi - lo) * 0.06
    fig.update_xaxes(range=[lo - folga, hi + folga], nticks=5)
    _y(fig, rotulos, largura_rotulo, k)
    d = _figura(fig, int(44 * len(rotulos) + 120), rotulos, titulo_x, largura_minima=(170 + 140 * k) if k > 1 else None,
                margin=dict(l=10, r=15, t=40 if k > 1 else 20, b=60))
    if separador is not None:
        d["layout"]["shapes"] = [dict(type="line", xref="paper", x0=0, x1=1, yref="y", y0=separador + 0.5,
                                      y1=separador + 0.5, line=dict(color="#4a5361", width=1, dash="dot"))]
    return d


def comparacao_protocolos():
    f = _pontos(DADOS["comparacao_protocolos"], "Acurácia balanceada", "rodada")
    return dict(figura=f, descricao="Acurácia balanceada de seis modelos nos três testes: cada ponto claro é uma rodada; "
                                    "o ponto cheio e a barra são a média e o desvio-padrão.")


def comparacao_cnn():
    c = DADOS["comparacao_cnn"]
    f = _pontos(c["paineis"], "Acurácia balanceada", "rodada", separador=c["separador"])
    return dict(figura=f, descricao="Acurácia balanceada das CNNs, das combinações com redes recorrentes e dos modelos "
                                    "de referência, nos três testes.")


def embedding_capacidade():
    f = _pontos({"": DADOS["embedding_capacidade"]}, "Acurácia balanceada da RNN", separador=1, largura_rotulo=22)
    return dict(figura=f, descricao="Acurácia balanceada da RNN com byte escalar e com embedding, em duas redes de "
                                    "tamanhos parecidos.")


# ------------------------------------------------------------------------------------------------ matriz de confusão
def matriz_confusao():
    modelos = DADOS["matriz_confusao"]
    classes = ["Goodware", "Ransomware"]
    fig = make_subplots(rows=2, cols=3, subplot_titles=[m["nome"] for m in modelos], horizontal_spacing=0.06,
                        vertical_spacing=0.16)
    anot = []
    for i, m in enumerate(modelos):
        r, c = divmod(i, 3)
        taxas, cont = m["taxas"], m["contagens"]
        fig.add_heatmap(row=r + 1, col=c + 1, z=taxas, x=[0, 1], y=[0, 1], zmin=0, zmax=100, showscale=False,
                        colorscale=[[0, "#1c2533"], [0.5, "#1f5fae"], [1, "#8cc8ff"]], xgap=3, ygap=3,
                        customdata=[[[classes[a], classes[b], num(cont[a][b], 1)] for b in range(2)] for a in range(2)],
                        hovertemplate=(f"<b>{m['nome']}</b><br>real: %{{customdata[0]}}<br>prevista: %{{customdata[1]}}"
                                       "<br>%{z:.1f}% (%{customdata[2]} arquivos por divisão)<extra></extra>"))
        eixo = "" if i == 0 else str(i + 1)
        for a in range(2):
            for b in range(2):
                anot.append(dict(x=b, y=a, xref=f"x{eixo}", yref=f"y{eixo}", showarrow=False,
                                 text=f"<b>{num(taxas[a][b], 1)}%</b><br>({num(cont[a][b], 1)})",
                                 font=dict(size=11, color="#0e1116" if taxas[a][b] > 70 else TEXTO)))
    fig.update_xaxes(tickvals=[0, 1], ticktext=classes, showgrid=False, tickfont=dict(size=11))
    fig.update_yaxes(tickvals=[0, 1], ticktext=["Good-<br>ware", "Ransom-<br>ware"], autorange="reversed",
                     showgrid=False)
    for j in (2, 3, 5, 6):
        fig.update_yaxes(showticklabels=False, row=(j - 1) // 3 + 1, col=(j - 1) % 3 + 1)
    for j in (1, 2, 3):
        fig.update_xaxes(showticklabels=False, row=1, col=j)
    d = _figura(fig, 470, None, "Classe prevista", largura_minima=520, margin=dict(l=10, r=10, t=40, b=60))
    for a in d["layout"]["annotations"]:  # títulos dos seis quadros (os da segunda linha também)
        if a.get("text") in {m["nome"] for m in modelos}:
            a["font"] = dict(size=12, color=TEXTO)
    d["layout"]["annotations"] += anot + [dict(text="Classe real", xref="paper", yref="paper", x=0, y=0.5, xshift=-58,
                                               textangle=-90, showarrow=False, font=dict(size=12, color=FRACO))]
    d["layout"]["margin"]["l"] = 70
    for k, v in d["layout"].items():
        if k.startswith("yaxis"):
            v["autorange"] = "reversed"
    return dict(figura=d, descricao="Matriz de confusão de seis modelos no teste na mesma coleta.")


# ------------------------------------------------------------------------------------------------- curvas de treino
def curvas_loss():
    dados = DADOS["curvas_loss"]
    fig = make_subplots(rows=1, cols=3, shared_yaxes=True, subplot_titles=list(dados), horizontal_spacing=0.04)
    for j, (modelo, curvas) in enumerate(dados.items(), 1):
        for nome, cor, traco in [("Treino", AZUL_T, "solid"), ("Validação", LARANJA_T, "dash")]:
            c = curvas[nome]
            fig.add_scatter(row=1, col=j, x=c["epoca"] + c["epoca"][::-1], y=c["p90"] + c["p10"][::-1], fill="toself",
                            fillcolor=_rgba(cor, 0.18), line=dict(width=0), hoverinfo="skip", showlegend=False)
            fig.add_scatter(row=1, col=j, x=c["epoca"], y=c["mediana"], mode="lines", name=nome, legendgroup=nome,
                            showlegend=j == 1, line=dict(color=cor, width=2, dash=traco),
                            customdata=list(zip(c["p10"], c["p90"])),
                            hovertemplate=(f"<b>{modelo}, {nome.lower()}</b><br>época %{{x}}<br>mediana %{{y:.3f}}"
                                           "<br>percentis 10 a 90: %{customdata[0]:.3f} a %{customdata[1]:.3f}<extra></extra>"))
        fig.add_hline(y=float(np.log(2)), line=dict(color=FRACO, width=1, dash="dot"), row=1, col=j)
    fig.update_yaxes(range=[0, 0.8])
    fig.update_xaxes(nticks=6)
    d = _grade_y(_figura(fig, 330, None, "Época", margin=dict(l=10, r=15, t=80, b=60)))
    d["layout"]["yaxis"]["title"] = dict(text="Loss (entropia cruzada)", font=dict(size=12, color=FRACO))
    d["layout"]["annotations"].append(dict(text="acaso", xref="x", yref="y", x=0, y=float(np.log(2)), xanchor="left",
                                           yanchor="bottom", showarrow=False, font=dict(size=11, color=FRACO)))
    return dict(figura=d, descricao="Loss de treino e de validação por época, para RNN, LSTM e GRU: mediana das 20 "
                                    "divisões, com faixa do percentil 10 ao 90.")


# ---------------------------------------------------------------------------------------------------- curvas ROC
def curva_roc():
    dados = DADOS["curva_roc"]
    titulos = list(dados)
    fig = make_subplots(rows=1, cols=2, subplot_titles=titulos, horizontal_spacing=0.1)
    for j, t in enumerate(titulos, 1):
        fig.add_scatter(row=1, col=j, x=[0, 1], y=[0, 1], mode="lines", line=dict(color=GRADE, width=1),
                        hoverinfo="skip", showlegend=False)
        for m in dados[t]:
            fig.add_scatter(row=1, col=j, x=m["fpr"], y=m["tpr"], mode="lines", name=f"{m['nome']}: {num(m['auc'])}",
                            legend="legend" if j == 1 else "legend2", line=dict(color=CORES[m["chave"]], width=2),
                            hovertemplate=(f"<b>{m['nome']}</b> (AUC média {num(m['auc'])})<br>falsos positivos "
                                           "%{x:.2f}<br>verdadeiros positivos %{y:.3f}<extra></extra>"))
    fig.update_xaxes(range=[-0.01, 1], dtick=0.2)
    fig.update_yaxes(range=[0, 1.01], dtick=0.2)
    d = _grade_y(_figura(fig, 400, None, "Taxa de falsos positivos", largura_minima=600,
                         margin=dict(l=10, r=15, t=40, b=60)))
    d["layout"]["yaxis"]["title"] = dict(text="Verdadeiros positivos (recall)", font=dict(size=12, color=FRACO))
    dominios = [d["layout"]["xaxis"]["domain"], d["layout"]["xaxis2"]["domain"]]
    for nome, dom in zip(("legend", "legend2"), dominios):
        d["layout"][nome] = dict(x=dom[1], xanchor="right", y=0.02, yanchor="bottom", bgcolor=_rgba("#161b22", 0.85),
                                 bordercolor=GRADE, borderwidth=1, font=dict(size=11), title=dict(text="AUC média"))
    return dict(figura=d, descricao="Curvas ROC médias de seis modelos, no teste na mesma coleta e no conjunto de 2024.")


# ------------------------------------------------------------------------------------------ importância dos bytes
def importancia_bytes():
    dados = DADOS["importancia_bytes"]
    blocos = dados["blocos"]
    titulos = ["(a) Região do formato PE em cada posição", "(b) Random Forest: peso de cada byte"] + [
        f"({l}) {nome}: queda da AUC por bloco" for l, nome in zip("cde", blocos)]
    fig = make_subplots(rows=5, cols=1, shared_xaxes=True, vertical_spacing=0.055, subplot_titles=titulos,
                        row_heights=[1.25, 1, 1, 1, 1])
    pos = dados["posicao"]
    for r, cor in zip(dados["regioes"], REGIOES):
        fig.add_scatter(row=1, col=1, x=pos, y=r["valores"], mode="lines", stackgroup="regiao", name=r["nome"],
                        line=dict(width=0, color=cor), fillcolor=cor,
                        hovertemplate=f"{r['nome']}<br>posição %{{x}}: %{{y:.0f}}% dos arquivos<extra></extra>")
    fig.add_scatter(row=2, col=1, x=pos, y=dados["importancia"], mode="lines", line=dict(width=0, shape="hvh",
                    color=CORES["RANDOM_FOREST"]), fill="tozeroy", fillcolor=_rgba(CORES["RANDOM_FOREST"], 0.8),
                    showlegend=False, hovertemplate="posição %{x}: %{y:.2f}% da importância<extra></extra>")
    chaves = {"Random Forest": "RANDOM_FOREST", "RNN": "RNN", "GRU": "GRU"}
    todas = [v for b in blocos.values() for v in b["queda"]]
    for i, (nome, b) in enumerate(blocos.items(), 3):
        fig.add_bar(row=i, col=1, x=[s + 8 for s in b["inicio"]], y=b["queda"], width=13, showlegend=False,
                    marker=dict(color=CORES[chaves.get(nome, "RNN")], line=dict(width=0)),
                    customdata=[[s, s + 15] for s in b["inicio"]],
                    hovertemplate=(f"<b>{nome}</b><br>bytes %{{customdata[0]}} a %{{customdata[1]}}"
                                   "<br>queda da AUC: %{y:.2f} ponto<extra></extra>"))
        fig.update_yaxes(range=[min(0, min(todas) * 1.1), max(todas) * 1.1], row=i, col=1)
    fig.update_yaxes(range=[0, 100], row=1, col=1)
    fig.update_xaxes(range=[0, 1024], tickvals=list(range(0, 1025, 128)))
    fig.update_layout(barmode="overlay")
    d = _grade_y(_figura(fig, 920, None, "Posição do byte no arquivo", margin=dict(l=10, r=15, t=90, b=60)))
    d["layout"]["barmode"] = "overlay"
    for a in d["layout"]["annotations"]:
        if a.get("name") != "titulo_x":
            a.update(x=0, xanchor="left", font=dict(size=12, color=TEXTO))
    for chave, texto in [("yaxis", "Arquivos (%)"), ("yaxis2", "Importância (%)"), ("yaxis3", "Queda (pontos)"),
                         ("yaxis4", "Queda (pontos)"), ("yaxis5", "Queda (pontos)")]:
        d["layout"][chave]["title"] = dict(text=texto, font=dict(size=11, color=FRACO))
    d["layout"]["legend"] = dict(orientation="h", x=0, xanchor="left", yref="container", y=1, yanchor="top",
                                 font=dict(size=11), traceorder="normal")
    return dict(figura=d, descricao="Região do formato PE em cada posição dos 1.024 bytes, importância de cada byte no "
                                    "Random Forest e queda da AUC ao embaralhar cada bloco de 16 bytes.")


# --------------------------------------------------------------------------------------------- treino ampliado
def treino_ampliado():
    dados = DADOS["treino_ampliado"]
    rotulos = [m["nome"].replace("\n", " ") for m in dados["ordem"]]
    titulos = list(dados["paineis"])
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, shared_xaxes=True, subplot_titles=titulos,
                        horizontal_spacing=0.04)
    anot = []
    for j, t in enumerate(titulos, 1):
        linhas = dados["paineis"][t]
        eixo = "" if j == 1 else str(j)
        for y, m in enumerate(linhas):
            anot.append(dict(x=m["depois"], y=y, ax=m["antes"], ay=y, xref=f"x{eixo}", yref=f"y{eixo}",
                             axref=f"x{eixo}", ayref=f"y{eixo}", showarrow=True, arrowhead=2, arrowsize=1.1,
                             arrowwidth=2, arrowcolor="#4a5361", standoff=7, startstandoff=6, text=""))
        textos = [f"<b>{rotulos[y]}</b><br>{t}<br>antes → depois: {num(m['antes'])} → {num(m['depois'])}"
                  for y, m in enumerate(linhas)]
        fig.add_scatter(row=1, col=j, x=[m["antes"] for m in linhas], y=list(range(len(linhas))), mode="markers",
                        name="Só o dataset original", legendgroup="a", showlegend=j == 1, text=textos,
                        marker=dict(size=10, color=CINZA, line=dict(width=1.5, color=FUNDO)),
                        hovertemplate="%{text}<extra></extra>")
        fig.add_scatter(row=1, col=j, x=[m["depois"] for m in linhas], y=list(range(len(linhas))),
                        mode="markers+text", name="Com o RanDS também", legendgroup="d", showlegend=j == 1,
                        text=[num(m["depois"], 2) for m in linhas], customdata=textos,
                        textposition=["middle left" if m["depois"] < m["antes"] else "middle right" for m in linhas],
                        textfont=dict(size=11, color=TEXTO), hovertemplate="%{customdata}<extra></extra>",
                        marker=dict(size=11, color=LARANJA, line=dict(width=1.5, color=FUNDO)))
    fig.update_xaxes(range=[0.58, 1.04], dtick=0.1)
    _y(fig, rotulos, 26, 2)
    d = _figura(fig, int(40 * len(rotulos) + 130), rotulos, "Acurácia balanceada", largura_minima=500,
                margin=dict(l=10, r=15, t=72, b=60))
    d["layout"]["annotations"] += anot
    return dict(figura=d, descricao="Acurácia balanceada de nove modelos antes e depois de acrescentar o RanDS ao "
                                    "treino, em dados fora do treino.")


# ------------------------------------------------------------------------------------------ curva de aprendizado
def curva_aprendizado():
    dados = DADOS["curva_aprendizado"]
    titulos = list(dados["paineis"])
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, subplot_titles=titulos, horizontal_spacing=0.05)
    simbolos = ["circle", "square", "triangle-up", "diamond", "triangle-down"]
    for j, t in enumerate(titulos, 1):
        for m, s in zip(dados["paineis"][t], simbolos):
            fig.add_scatter(row=1, col=j, x=dados["tamanhos"], y=m["valores"], mode="lines+markers", name=m["nome"],
                            legendgroup=m["chave"], showlegend=j == 1, customdata=dados["rotulos"],
                            line=dict(color=CORES[m["chave"]], width=2), marker=dict(size=7, symbol=s),
                            hovertemplate=f"<b>{m['nome']}</b><br>{t}<br>%{{customdata}} arquivos: %{{y:.3f}}<extra></extra>")
    fig.update_xaxes(type="log", tickvals=dados["tamanhos"], ticktext=dados["rotulos"])
    d = _grade_y(_figura(fig, 380, None, "Arquivos no treino", margin=dict(l=10, r=15, t=72, b=60)))
    d["layout"]["yaxis"]["title"] = dict(text="Acurácia balanceada", font=dict(size=12, color=FRACO))
    return dict(figura=d, descricao="Acurácia balanceada de cinco modelos conforme o tamanho do treino, em dados fora "
                                    "do treino.")


FIGURAS_NOTEBOOK = {
    "matriz_confusao": matriz_confusao, "curvas_loss": curvas_loss, "embedding_capacidade": embedding_capacidade,
    "comparacao_cnn": comparacao_cnn, "importancia_bytes": importancia_bytes,
    "comparacao_protocolos": comparacao_protocolos, "curva_roc": curva_roc, "treino_ampliado": treino_ampliado,
    "curva_aprendizado": curva_aprendizado,
}
