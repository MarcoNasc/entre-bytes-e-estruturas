"""Desenha o caminho de uma amostra pelos modelos recorrentes, com a dimensão dos dados após cada etapa.

É o mesmo esquema da figura da monografia (monografia/figuras/fontes/pipeline.tex, em TikZ), refeito em matplotlib para
o notebook de resultados e o README, que não dependem de LaTeX.

Uso (a partir de experimento/, ambiente `base`):
    python analises/figura_pipeline.py ../docs/figuras/pipeline.png
"""

import sys

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

# Aplicado só dentro de desenhar(), para não mudar o estilo de quem importa o módulo (o notebook de resultados).
ESTILO = {"font.family": ["Arial", "DejaVu Sans"], "font.size": 8, "pdf.fonttype": 42}
COR, BORDA, CINZA = "#191919", "#666666", "#f3f3f1"

ETAPAS = [("1.024 bytes\n(0 a 255)", "1.024"), ("Embedding\n256 → 8", "1.024 × 8"),
          ("Blocos de\n16 bytes", "64 passos × 128"), ("Camada\nrecorrente\n(RNN, LSTM\nou GRU)", "64 passos × 64"),
          ("Média dos\n64 passos", "64"), ("Camada linear\ne sigmoide", "probabilidade de\nransomware")]
L, G = 1.0, 0.2                 # largura de cada caixa e espaço entre elas
RECORRENTE = 3                  # a caixa destacada


def desenhar():
    with plt.rc_context(ESTILO):
        fig, ax = plt.subplots(figsize=(6.3, 1.3))
        for i, (texto, dimensao) in enumerate(ETAPAS):
            x = i * (L + G)
            ax.add_patch(FancyBboxPatch((x, 0), L, 1, boxstyle="round,pad=0,rounding_size=0.05",
                                        fc="#dcdcd8" if i == RECORRENTE else CINZA, ec=BORDA, lw=0.7))
            ax.text(x + L / 2, 0.5, texto, ha="center", va="center", fontsize=6.8, linespacing=1.15, color=COR)
            ax.text(x + L / 2, -0.1, dimensao, ha="center", va="top", fontsize=6.5, style="italic", color=BORDA)
            if i:
                ax.annotate("", xy=(x, 0.5), xytext=(x - G, 0.5),
                            arrowprops=dict(arrowstyle="-|>", color=BORDA, lw=0.9, shrinkA=0, shrinkB=0))
        ax.set_xlim(-0.02, len(ETAPAS) * L + (len(ETAPAS) - 1) * G + 0.02)
        ax.set_ylim(-0.5, 1.03)
        ax.axis("off")
    return fig


def main(path):
    with plt.rc_context(ESTILO):
        desenhar().savefig(path, bbox_inches="tight", pad_inches=0.03, dpi=200)


if __name__ == "__main__":
    matplotlib.use("Agg")
    main(sys.argv[1])
