"""Desenha a figura que explica o alinhamento pela assinatura PE (A39) na monografia.

Dois arquivos hipotéticos, com valores de e_lfanew comuns no conjunto original (128 e 240): nos bytes crus, o
mesmo campo cai em colunas diferentes; depois do alinhamento, na mesma. Esquema, sem dados de arquivos reais.

Uso (a partir de experimento/, ambiente `base`):
    python analises/figura_alinhamento.py ../docs/figuras/alinhamento_pe.pdf
"""

import sys

import matplotlib
import matplotlib.pyplot as plt

# Aplicado só dentro de desenhar(), para não mudar o estilo de quem importa o módulo (o notebook de resultados).
ESTILO = {"font.family": ["Arial", "DejaVu Sans"], "font.size": 8, "pdf.fonttype": 42, "hatch.linewidth": 0.6}

WINDOW, DOS, PE = 1024, 512, 768
FIELD = 40                       # AddressOfEntryPoint: 4 (assinatura) + 20 (COFF) + 16
FILES = [("Arquivo A", 128), ("Arquivo B", 240)]
C_DOS, C_PE, C_FIELD = "#9DB4CE", "#DCE6C8", "#C0392B"
H, Y = 0.62, [1, 0]              # altura das barras e posição de cada arquivo


def number(n):
    return f"{n:,}".replace(",", ".")


def block(ax, y, start, width, label="", **style):
    ax.barh(y, width, left=start, height=H, edgecolor="#333333", linewidth=0.7, **style)
    if label:
        ax.text(start + width / 2, y, label, ha="center", va="center")


def field(ax, y, x):
    ax.barh(y, 10, left=x, height=H, color=C_FIELD, linewidth=0, zorder=3)


def desenhar():
    with plt.rc_context(ESTILO):
        return _desenhar()


def _desenhar():
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(6.3, 3.5), sharex=True)
    for (name, pe), y in zip(FILES, Y):
        lost = WINDOW - pe - PE
        block(top, y, 0, pe, "área DOS", color=C_DOS)
        block(top, y, pe, PE, "768 bytes a partir da assinatura PE", color=C_PE)
        block(top, y, pe + PE, lost, facecolor="white", hatch="/////")
        top.text(WINDOW + 10, y, f"{lost} bytes\ndescartados", va="center", fontsize=7.5)
        field(top, y, pe + FIELD)

        block(bottom, y, 0, pe, "área DOS", color=C_DOS)
        block(bottom, y, pe, DOS - pe, f"{DOS - pe} zeros", facecolor="white")
        block(bottom, y, DOS, PE, "768 bytes a partir da assinatura PE", color=C_PE)
        field(bottom, y, DOS + FIELD)

    for (_, pe), y in zip(FILES, Y):                      # nos bytes crus, uma coluna por arquivo
        top.text(pe + FIELD + 5, y - H / 2 - 0.03, f"ponto de entrada na posição {pe + FIELD}", color=C_FIELD,
                 ha="left", va="top", fontsize=7.5)
    x = DOS + FIELD + 5
    bottom.plot([x, x], [1 - H / 2, H / 2], color=C_FIELD, lw=0.9, ls="--", zorder=4)
    bottom.text(x - 5, -H / 2 - 0.03, f"ponto de entrada na posição {DOS + FIELD} nos dois arquivos", color=C_FIELD,
                ha="left", va="top", fontsize=7.5)

    for ax, title, ticks in ((top, "(a) Bytes crus: 1.024 posições", [0, WINDOW]),
                             (bottom, "(b) Bytes alinhados: 1.280 posições", [0, DOS, DOS + PE])):
        ax.set_title(title, loc="left", fontsize=8.5, pad=13)
        ax.set_yticks(Y, [name + f"\n(PE em {pe})" for name, pe in FILES])
        ax.set_ylim(-0.75, 1.35)
        ax.set_xlim(-3, DOS + PE + 3)
        ax.set_xticks([])
        for t in ticks:
            ax.text(t, 1.36, number(t), ha="center", va="bottom", fontsize=7, color="#444444")
        ax.tick_params(length=0)
        for side in ax.spines.values():
            side.set_visible(False)
    fig.tight_layout(h_pad=1.2)
    return fig


def main(path):
    with plt.rc_context(ESTILO):
        desenhar().savefig(path, bbox_inches="tight", pad_inches=0.03, dpi=200)


if __name__ == "__main__":
    matplotlib.use("Agg")
    main(sys.argv[1])
