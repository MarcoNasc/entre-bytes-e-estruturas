"""Gera as imagens do README (docs/imagens/*.png) a partir das ilustrações e dos gráficos da página, e a imagem de
prévia que aparece quando o link da página é compartilhado (docs/imagens/compartilhar.png, 1200 × 630). As versões em
inglês, para o README.en.md e a página em inglês, vão para docs/imagens/en/ e docs/imagens/share.png.

O README não roda JavaScript, então cada figura é desenhada como na página (mesmo CSS, mesmo Plotly) e fotografada num
navegador sem janela. Precisa do Playwright (`pip install playwright`) e do Microsoft Edge instalado.

Uso (da raiz do repositório):  python site/imagens_readme.py [pt] [en]     (sem argumento, as duas línguas)
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parent
sys.path.insert(0, str(SITE))
from gerar import GRAFICOS, PLOTLY  # noqa: E402
from ilustracoes import ILUSTRACOES  # noqa: E402
from traducao import traduzir, traduzir_figura  # noqa: E402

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


def pagina(lingua):
    tr = traduzir if lingua == "en" else (lambda x: x)
    blocos, figuras = [], {}
    for arquivo, (tipo, nome) in IMAGENS.items():
        if tipo == "ilustracao":
            blocos.append(f'<div class="foto" id="{arquivo}">{tr(ILUSTRACOES[nome]())}</div>')
        else:
            fig = GRAFICOS[nome]()["figura"]
            fig = traduzir_figura(fig) if lingua == "en" else fig
            figuras[arquivo] = fig
            blocos.append(f'<div class="foto" id="{arquivo}"><figure class="grafico">'
                          f'<div class="grafico-plotly" style="height:{fig["layout"]["height"]}px"></div></figure></div>')
    css = (SITE / "estilo.css").read_text(encoding="utf-8")
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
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


CARTAO = {
    "pt": dict(rotulo="TCC · Ciência da Computação · UFPA · 2026", titulo="Entre bytes e estruturas",
               subtitulo="Representações para detecção estática de ransomwares pelos primeiros 1.024 bytes do arquivo",
               numeros=[("0,941", "a RNN, depois de mudar só a forma de entregar os bytes"),
                        ("0,986", "o Random Forest com 41 campos lidos do cabeçalho"),
                        ("0,641", "o mesmo modelo quando a origem dos programas legítimos é nova")]),
    "en": dict(rotulo="Undergraduate thesis · Computer Science · UFPA, Brazil · 2026",
               titulo="Between bytes and structures",
               subtitulo="Representations for static ransomware detection from the first 1,024 bytes of a file",
               numeros=[("0.941", "the RNN, after changing only how the bytes are fed to it"),
                        ("0.986", "a Random Forest on 41 fields parsed from the header"),
                        ("0.641", "the same model when the origin of the legitimate programs is new")]),
}


def cartao(lingua):
    """A imagem de prévia do link: título, subtítulo e três números do trabalho, no tema da página."""
    css = (SITE / "estilo.css").read_text(encoding="utf-8")
    c = CARTAO[lingua]
    numeros = c["numeros"]
    caixas = "".join(f'<div class="n"><b>{v}</b><span>{t}</span></div>' for v, t in numeros)
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><style>{css}
body {{ margin: 0; width: 1200px; height: 630px; overflow: hidden; background: #0e1116; }}
.c {{ box-sizing: border-box; height: 630px; padding: 64px 72px; display: flex; flex-direction: column;
      background: radial-gradient(circle at 85% 0%, rgba(124,196,250,0.16), transparent 55%), #0e1116; }}
.r {{ color: #8b949e; font: 600 22px/1.3 var(--fonte); letter-spacing: 0.02em; }}
h1 {{ margin: 22px 0 10px; color: #f0f3f6; font: 700 76px/1.05 var(--fonte); letter-spacing: -0.01em; }}
.s {{ margin: 0; color: #c9d1d9; font: 400 30px/1.3 var(--fonte); max-width: 960px; }}
.ns {{ margin-top: auto; display: grid; grid-template-columns: repeat(3, 1fr); gap: 22px; }}
.n {{ padding: 18px 22px; background: #161b22; border: 1px solid #2a313c; border-radius: 12px; }}
.n b {{ display: block; color: #7cc4fa; font: 700 44px/1.1 var(--fonte); }}
.n span {{ display: block; margin-top: 6px; color: #8b949e; font: 400 18px/1.35 var(--fonte); }}
</style></head><body><div class="c">
<div class="r">{c["rotulo"]}</div>
<h1>{c["titulo"]}</h1>
<p class="s">{c["subtitulo"]}</p>
<div class="ns">{caixas}</div></div></body></html>"""


def main(linguas):
    with sync_playwright() as p:
        navegador = p.chromium.launch(channel="msedge")
        for lingua in linguas:
            destino = DESTINO / "en" if lingua == "en" else DESTINO
            destino.mkdir(parents=True, exist_ok=True)
            aba = navegador.new_page(viewport={"width": LARGURA + 40, "height": 900}, device_scale_factor=2)
            aba.set_content(pagina(lingua), wait_until="networkidle")
            aba.evaluate("window.prontas")
            for arquivo in IMAGENS:
                caminho = destino / f"{arquivo}.png"
                aba.locator(f"#{arquivo}").screenshot(path=caminho, omit_background=True)
                print(f"{caminho.relative_to(SITE.parent).as_posix()}: {caminho.stat().st_size / 1e3:.0f} KB")
            aba = navegador.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
            aba.set_content(cartao(lingua))
            caminho = DESTINO / ("share.png" if lingua == "en" else "compartilhar.png")
            aba.screenshot(path=caminho)
            print(f"{caminho.relative_to(SITE.parent).as_posix()}: {caminho.stat().st_size / 1e3:.0f} KB")
        navegador.close()


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a in ("pt", "en")] or ["pt", "en"])
