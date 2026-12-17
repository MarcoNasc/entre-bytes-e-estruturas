"""Gera as imagens do README (docs/imagens/*.png) a partir das ilustrações e dos gráficos da página.

O README não roda JavaScript, então cada figura é desenhada como na página (mesmo CSS, mesmo Plotly) e fotografada num
navegador sem janela. Precisa do Playwright (`pip install playwright`) e do Microsoft Edge instalado.

Uso (da raiz do repositório):  python site/imagens_readme.py
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parent
sys.path.insert(0, str(SITE))
from gerar import GRAFICOS, PLOTLY  # noqa: E402
from ilustracoes import ILUSTRACOES  # noqa: E402

DESTINO = SITE.parent / "docs" / "imagens"
LARGURA = 780          # a largura da coluna de texto da página

# nome do arquivo → ("ilustracao" ou "grafico", nome na página)
IMAGENS = {
    "pipeline": ("ilustracao", "pipeline"),
    "alinhamento": ("ilustracao", "alinhamento"),
    "comparacao_protocolos": ("grafico", "comparacao_protocolos"),
    "testes_externos": ("grafico", "externos"),
    "treino_ampliado": ("grafico", "treino_ampliado"),
    "curva_aprendizado": ("grafico", "curva_aprendizado"),
    "adulteracao": ("grafico", "adulteracao"),
}


def pagina():
    blocos, figuras = [], {}
    for arquivo, (tipo, nome) in IMAGENS.items():
        if tipo == "ilustracao":
            blocos.append(f'<div class="foto" id="{arquivo}">{ILUSTRACOES[nome]()}</div>')
        else:
            fig = GRAFICOS[nome]()["figura"]
            figuras[arquivo] = fig
            blocos.append(f'<div class="foto" id="{arquivo}"><figure class="grafico">'
                          f'<div class="grafico-plotly" style="height:{fig["layout"]["height"]}px"></div></figure></div>')
    css = (SITE / "estilo.css").read_text(encoding="utf-8")
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<style>{css}
html, body {{ background: transparent !important; }}
main {{ width: {LARGURA}px; max-width: none; padding: 0; }}
.foto {{ padding: 2px; }}
.foto > figure {{ margin: 0; }}
#pipeline figcaption {{ display: none; }}  /* o README já traz a legenda */
</style><script src="{PLOTLY}"></script></head><body><main>{"".join(blocos)}</main>
<script>
const FIGURAS = {json.dumps(figuras, ensure_ascii=False)};
window.prontas = Promise.all(Object.entries(FIGURAS).map(([id, f]) =>
  Plotly.newPlot(document.querySelector('#' + id + ' .grafico-plotly'), f.data, f.layout,
                 {{displayModeBar: false, staticPlot: true}})));
</script></body></html>"""


def main():
    DESTINO.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        navegador = p.chromium.launch(channel="msedge")
        aba = navegador.new_page(viewport={"width": LARGURA + 40, "height": 900}, device_scale_factor=2)
        aba.set_content(pagina(), wait_until="networkidle")
        aba.evaluate("window.prontas")
        for arquivo in IMAGENS:
            aba.locator(f"#{arquivo}").screenshot(path=DESTINO / f"{arquivo}.png", omit_background=True)
            print(f"docs/imagens/{arquivo}.png: {(DESTINO / f'{arquivo}.png').stat().st_size / 1e3:.0f} KB")
        navegador.close()


if __name__ == "__main__":
    main()
