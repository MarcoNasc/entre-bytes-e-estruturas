"""Base de resultados das páginas dos modelos e conferência com as tabelas da versão completa.

Os números vêm de experimento/results/analises/site_modelos/rodadas.csv (uma linha por rodada), gerado por
experimento/analises/dados_site_modelos.py a partir das análises. Nada aqui é digitado à mão.
"""
import csv
import json
import statistics
from pathlib import Path

from idioma import num, t  # noqa: F401  (num é usado pelas páginas)

SITE = Path(__file__).resolve().parent
FONTE = SITE.parent / "experimento" / "results" / "analises" / "site_modelos"

TESTES = [("mesma_coleta", "Mesma coleta"), ("familias", "Famílias nunca vistas"), ("2024", "Conjunto de 2024"),
          ("rands", "RanDS"), ("outras_fontes", "MarauderMap + Goodware")]
ENTRADAS = {"bytes": "Bytes crus", "alinhados": "Bytes alinhados", "campos": "41 campos", "sequencia": "Campos em sequência"}
NOMES = {"RNN": "RNN", "LSTM": "LSTM", "GRU": "GRU", "BILSTM": "BiLSTM", "BIGRU": "BiGRU", "IRNN": "IRNN",
         "TRANSFORMER": "Transformer", "XCEPTION": "CNN do grupo", "CNN_PEQUENA": "CNN pequena", "CNN_1D": "CNN 1D",
         "CNN_2D": "CNN 2D", "CONV_RNN": "Convoluções + RNN", "CONV_LSTM": "Convoluções + LSTM",
         "CONV_GRU": "Convoluções + GRU", "CNN+RNN": "Média CNN e RNN", "CNN+LSTM": "Média CNN e LSTM",
         "CNN+GRU": "Média CNN e GRU", "RANDOM_FOREST": "Random Forest", "XGBOOST": "XGBoost",
         "HIST_GB": "HistGradientBoosting", "KNN_1": "1 vizinho", "KNN_5": "5 vizinhos", "LOGREG": "Regressão logística",
         "MLP": "MLP", "TABPFN": "TabPFN", "TABICL": "TabICL"}

MASCULINOS = ["TRANSFORMER", "RANDOM_FOREST", "XGBOOST", "HIST_GB", "KNN_1", "KNN_5", "TABPFN", "TABICL"]   # "o Random Forest", "a GRU"

# Tabelas da versão completa (índice em dados/tabelas.json): {rótulo da linha: (modelo, entrada)} e {coluna: teste}
_QUATRO = {"Mesma coleta": "mesma_coleta", "Conjunto de 2024": "2024", "RanDS": "rands",
           "MarauderMap + Goodware": "outras_fontes"}
_CNN = {"Mesma coleta: acurácia balanceada": "mesma_coleta", "Famílias nunca vistas: acurácia balanceada": "familias",
        "Conjunto de 2024: acurácia balanceada": "2024"}
CONFERIR = [
    (5, {"Famílias nunca vistas": "familias", "Conjunto de 2024": "2024"},
     {"Random Forest (campos)": ("RANDOM_FOREST", "campos"), "Random Forest (bytes)": ("RANDOM_FOREST", "bytes"),
      "GRU": ("GRU", "bytes"), "RNN": ("RNN", "bytes")}),
    (8, _QUATRO, {"Random Forest, bytes brutos": ("RANDOM_FOREST", "bytes"), "Random Forest, alinhado": ("RANDOM_FOREST", "alinhados"),
                  "Random Forest, campos": ("RANDOM_FOREST", "campos"), "XGBoost, bytes brutos": ("XGBOOST", "bytes"),
                  "XGBoost, alinhado": ("XGBOOST", "alinhados")}),
    (10, _QUATRO, {"RNN, alinhado": ("RNN", "alinhados"), "GRU, alinhado": ("GRU", "alinhados")}),
    (12, _QUATRO, {"MLP, campos": ("MLP", "campos"), "GRU, bytes": ("GRU", "bytes")}),
    (14, _CNN, {"CNN do grupo (Xception)": ("XCEPTION", "bytes"), "CNN pequena": ("CNN_PEQUENA", "bytes"),
                "GRU": ("GRU", "bytes"), "LSTM": ("LSTM", "bytes"), "RNN": ("RNN", "bytes"),
                "Random Forest (bytes)": ("RANDOM_FOREST", "bytes")}),
    (15, _QUATRO, {"CNN 2D, bytes crus": ("CNN_2D", "bytes"), "CNN 1D, bytes crus": ("CNN_1D", "bytes"),
                   "CNN 2D, alinhado": ("CNN_2D", "alinhados"), "CNN 1D, alinhado": ("CNN_1D", "alinhados")}),
    (28, _QUATRO, {"RNN, campos na ordem do cabeçalho": ("RNN", "sequencia"),
                   "GRU, campos na ordem do cabeçalho": ("GRU", "sequencia")}),
    (66, {"Acurácia balanceada": "familias"},
     {"XGBoost (bytes)": ("XGBOOST", "bytes"), "HistGB (campos)": ("HIST_GB", "campos"), "TabPFN (campos)": ("TABPFN", "campos"),
      "TabICL (bytes)": ("TABICL", "bytes"), "1 vizinho (campos)": ("KNN_1", "campos"), "5 vizinhos (campos)": ("KNN_5", "campos"),
      "Regressão logística (campos)": ("LOGREG", "campos"), "GRU (alinhado)": ("GRU", "alinhados"),
      "GRU (campos em sequência)": ("GRU", "sequencia")}),
]


def nome(modelo):
    return t(NOMES[modelo])


def entrada(chave):
    return t(ENTRADAS[chave])


def entradas():
    return [(k, t(n)) for k, n in ENTRADAS.items()]


def testes():
    return [(k, t(n)) for k, n in TESTES]


def carregar():
    """{(modelo, entrada): {teste: {media, dp, n, valores, analise}}}"""
    base = {}
    with open(FONTE / "rodadas.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            alvo = base.setdefault((r["modelo"], r["entrada"]), {}).setdefault(r["teste"], {"valores": [], "analise": r["analise"]})
            alvo["valores"].append(float(r["acuracia_balanceada"]))
    for testes in base.values():
        for t in testes.values():
            t.update(media=statistics.fmean(t["valores"]), dp=statistics.stdev(t["valores"]), n=len(t["valores"]))
    return base


def leituras():
    return json.loads((FONTE / "leituras.json").read_text(encoding="utf-8"))


def leitura(nome):
    """A leitura da "cnn" ou da "floresta"."""
    return json.loads((FONTE / f"leitura_{nome}.json").read_text(encoding="utf-8"))


def conferir(base, tabelas=None):
    """Compara as médias com as tabelas publicadas. Devolve (divergências, número de células conferidas)."""
    tabelas = tabelas or json.loads((SITE / "dados" / "tabelas.json").read_text(encoding="utf-8"))
    erros, conferidas = [], 0
    for n, colunas, linhas in CONFERIR:
        t = tabelas[n]
        por_rotulo = {c: r for r in t["linhas"] for c in r[:2]}
        for rotulo, chave in linhas.items():
            if rotulo not in por_rotulo:
                erros.append(f"tabela {n}: linha '{rotulo}' não encontrada")
                continue
            for coluna, teste in colunas.items():
                publicado = por_rotulo[rotulo][t["colunas"].index(coluna)].split("±")[0].strip()
                calculado = base[chave][teste]["media"]
                conferidas += 1
                # meia unidade da terceira casa, mais uma folga mínima para o arredondamento
                if abs(float(publicado.replace(",", ".")) - calculado) > 0.000501:
                    erros.append(f"tabela {n}, {rotulo}, {coluna}: publicado {publicado}, calculado {calculado:.5f}")
    return erros, conferidas
