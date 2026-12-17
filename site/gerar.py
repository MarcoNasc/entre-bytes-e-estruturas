"""Monta a página do GitHub Pages (docs/) a partir dos textos em site/conteudo/ e dos resultados em experimento/results/.

A página é própria, sem passar pelo notebook: os textos vieram do notebook de resultados e da versão curta, e os gráficos
interativos (Plotly) são calculados direto dos CSVs por site/graficos.py.

Uso (da raiz do repositório):  python site/gerar.py
"""
import html
import json
import re
import shutil
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import mistune

SITE = Path(__file__).resolve().parent
RAIZ = SITE.parent
DOCS = RAIZ / "docs"
sys.path.insert(0, str(SITE))
sys.path.insert(0, str(RAIZ / "experimento" / "analises"))
from graficos import GRAFICOS  # noqa: E402

REPO = "https://github.com/MarcoNasc/entre-bytes-e-estruturas"
NOTEBOOK = f"{REPO}/blob/main/experimento/analises/resultados_TCC_ransomwares.ipynb"
PLOTLY = "https://cdn.plot.ly/plotly-cartesian-3.1.0.min.js"
TITULO = "Entre bytes e estruturas"
SUBTITULO = "Uma investigação experimental sobre representações para detecção estática de ransomwares"

FIGURAS = {
    "pipeline": ("figura_pipeline", "Caminho dos 1.024 bytes pela rede recorrente: embedding, blocos de 16 bytes, "
                 "camada recorrente, média dos 64 passos e camada linear."),
    "alinhamento": ("figura_alinhamento", "Nos bytes crus, a assinatura PE começa em posições diferentes; alinhados, "
                    "cada campo fica sempre na mesma posição."),
}

markdown = mistune.create_markdown(plugins=["table", "strikethrough"])


def ler(nome):
    """Separa o cabeçalho (entre ---) do texto: `frase: ...` e uma lista `destaques:` com `- número | legenda`."""
    texto = (SITE / "conteudo" / nome).read_text(encoding="utf-8")
    meta = {}
    if texto.startswith("---"):
        _, topo, texto = texto.split("---", 2)
        chave = None
        for linha in topo.strip().splitlines():
            if re.match(r"^\w+:", linha):
                chave, valor = linha.split(":", 1)
                meta[chave] = valor.strip() or []
            elif linha.strip().startswith("- ") and chave:
                meta[chave].append(linha.strip()[2:])
    return meta, texto


def id_de(titulo):
    t = re.sub(r"<[^>]+>", "", titulo).lower()
    t = t.translate(str.maketrans("áàâãéêíóôõúüç", "aaaaeeiooouuc"))
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def bloco_grafico(nome):
    g = GRAFICOS[nome]()
    dados = json.dumps(g["figura"], ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    altura = g["figura"]["layout"]["height"]
    tabela = ""
    if g.get("tabela"):
        tabela = ('<details class="numeros"><summary>Ver a tabela com os números</summary>'
                  f'<div class="rolagem">{g["tabela"]}</div></details>')
    return (f'<figure class="grafico"><div class="grafico-plotly" role="img" aria-label="{html.escape(g["descricao"])}" '
            f'style="height:{altura}px"></div><script type="application/json">{dados}</script>{tabela}</figure>')


def bloco_figura(nome):
    modulo, alt = FIGURAS[nome]
    (DOCS / "figuras").mkdir(parents=True, exist_ok=True)
    fig = __import__(modulo).desenhar()
    fig.savefig(DOCS / "figuras" / f"{nome}.svg", bbox_inches="tight", pad_inches=0.08, facecolor="white")
    matplotlib.pyplot.close(fig)
    return f'<figure class="ilustracao"><img src="figuras/{nome}.svg" alt="{html.escape(alt)}" loading="lazy"></figure>'


def corpo(texto):
    h = markdown(texto)
    h = re.sub(r"<p>\{\{grafico:(\w+)\}\}</p>", lambda m: bloco_grafico(m.group(1)), h)
    h = re.sub(r"<p>\{\{figura:(\w+)\}\}</p>", lambda m: bloco_figura(m.group(1)), h)
    # parágrafo que é só um link terminado em → vira o atalho para a versão completa
    h = re.sub(r'<p>(<a href="[^"]+">[^<]*→</a>)</p>', r'<p class="mais">\1</p>', h)
    # cada h2 abre uma seção; "1. Título" ganha o número em destaque
    partes = re.split(r"(<h2>.*?</h2>)", h)
    saida = partes[0]
    for i in range(1, len(partes), 2):
        titulo = partes[i][4:-5]
        m = re.match(r"(\d+)\.\s*(.*)", titulo)
        cab = (f'<h2 id="{id_de(m.group(2))}"><span class="numero">{m.group(1)}</span>{m.group(2)}</h2>' if m
               else f'<h2 id="{id_de(titulo)}">{titulo}</h2>')
        saida += f'<section>{cab}{partes[i + 1]}</section>'
    return saida


def pagina(meta, conteudo, titulo_aba):
    destaques = "".join(
        f'<div class="destaque"><span class="valor">{v.strip()}</span><span class="legenda">{l.strip()}</span></div>'
        for v, l in (d.split("|", 1) for d in meta.get("destaques", [])))
    frase = f'<p class="frase"><strong>Em uma frase:</strong> {meta["frase"]}</p>' if meta.get("frase") else ""
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo_aba}</title>
<meta name="description" content="{SUBTITULO}. Trabalho de Conclusão de Curso, Ciência da Computação, UFPA, 2026.">
<link rel="stylesheet" href="estilo.css">
<script src="{PLOTLY}" defer></script>
<script src="pagina.js" defer></script>
</head>
<body>
<header class="topo"><div class="topo-dentro">
<a class="topo-nome" href="index.html">{TITULO}</a>
<nav class="topo-links"><a href="completo.html">Versão completa</a><a href="{REPO}/blob/main/experimento/DECISOES.md">Decisões</a><a href="{REPO}">Código no GitHub</a></nav>
</div></header>
<main>
<div class="abertura">
<p class="rotulo">Trabalho de Conclusão de Curso · Ciência da Computação · UFPA · 2026</p>
<h1>{TITULO}</h1>
<p class="subtitulo">{SUBTITULO}</p>
<p class="autoria">Marco Aurélio Lima do Nascimento Jr. · Orientador: Prof. Dr. Claudomiro de Souza de Sales Júnior</p>
{frase}
<div class="destaques">{destaques}</div>
<p class="aviso">Esta é a versão curta: as quatro perguntas, as respostas e os números principais. A <a href="completo.html">versão completa</a> traz as 50 análises, os testes estatísticos e os cuidados de cada resultado. Nos gráficos, passe o mouse ou toque num ponto para ver o número exato.</p>
</div>
{conteudo}
</main>
<footer class="rodape">Marco Aurélio Lima do Nascimento Júnior · Trabalho de Conclusão de Curso, Ciência da Computação, Universidade Federal do Pará, 2026 · <a href="{REPO}">código, configurações e resultados no GitHub</a> · <a href="{NOTEBOOK}">notebook</a></footer>
</body>
</html>
"""


def main():
    DOCS.mkdir(exist_ok=True)
    for arquivo in ("estilo.css", "pagina.js"):
        shutil.copy(SITE / arquivo, DOCS / arquivo)
    meta, texto = ler("curta.md")
    (DOCS / "index.html").write_text(pagina(meta, corpo(texto), f"{TITULO}: resultados em resumo"), encoding="utf-8")
    (DOCS / ".nojekyll").touch()
    for f in ("index.html", "estilo.css", "pagina.js"):
        print(f"docs/{f}: {(DOCS / f).stat().st_size / 1e3:.0f} KB")


if __name__ == "__main__":
    main()
