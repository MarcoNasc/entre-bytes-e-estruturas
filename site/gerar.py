"""Monta a página do GitHub Pages (docs/) a partir dos textos em site/conteudo/ e dos dados em site/dados/.

As duas páginas são próprias, sem passar pelo notebook: os textos e as tabelas foram extraídos uma vez do notebook de
resultados (site/dados/tabelas.json traz as células de cada tabela, como texto), e os gráficos interativos (Plotly) são
desenhados por site/graficos.py (a partir dos CSVs de resultados), site/graficos_tabelas.py (a partir das
tabelas) e site/graficos_figuras.py (a partir de site/dados/figuras.json). As ilustrações estão em site/ilustracoes.py.

Uso (da raiz do repositório):  python site/gerar.py
"""
import html
import json
import re
import shutil
import sys
from pathlib import Path

import mistune

SITE = Path(__file__).resolve().parent
RAIZ = SITE.parent
DOCS = RAIZ / "docs"
sys.path.insert(0, str(SITE))
from graficos import GRAFICOS  # noqa: E402
from graficos_figuras import FIGURAS_NOTEBOOK  # noqa: E402
from graficos_tabelas import GRAFICOS_TABELA  # noqa: E402
from ilustracoes import ILUSTRACOES  # noqa: E402

GRAFICOS = GRAFICOS | FIGURAS_NOTEBOOK

REPO = "https://github.com/MarcoNasc/entre-bytes-e-estruturas"
NOTEBOOK = f"{REPO}/blob/main/experimento/analises/resultados_TCC_ransomwares.ipynb"
PLOTLY = "https://cdn.plot.ly/plotly-cartesian-3.1.0.min.js"
SITE_URL = "https://marconasc.github.io/entre-bytes-e-estruturas/"
TITULO = "Entre bytes e estruturas"
SUBTITULO = "Uma investigação experimental sobre representações para detecção estática de ransomwares"
DESCRICAO = (f"{SUBTITULO}. Trabalho de Conclusão de Curso em Ciência da Computação, UFPA, 2026: "
             "resultados, gráficos interativos e código.")
TABELAS = json.loads((SITE / "dados" / "tabelas.json").read_text(encoding="utf-8"))


markdown = mistune.create_markdown(escape=False, plugins=["table", "strikethrough"])


def ler(nome):
    """Separa o cabeçalho (entre ---) do texto: `chave: valor` e listas `chave:` seguidas de `- item`."""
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
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:80]


# ----------------------------------------------------------------------------------------------------- blocos de saída
def _plotly(fig, descricao, tabela_html=""):
    dados = json.dumps(fig, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    lay = fig["layout"]
    minimo = (lay.get("meta") or {}).get("largura_minima")
    estilo = f"height:{lay['height']}px" + (f";min-width:{minimo}px" if minimo else "")
    tabela = (f'<details class="numeros"><summary>Ver a tabela com os números</summary>'
              f'<div class="rolagem">{tabela_html}</div></details>') if tabela_html else ""
    cabecalho = (lay.get("meta") or {}).get("cabecalho")
    topo = f'<p class="grafico-cabecalho">{html.escape(cabecalho)}</p>' if cabecalho else ""
    return (f'<figure class="grafico">{topo}<div class="rolagem-grafico"><div class="grafico-plotly" role="img" '
            f'aria-label="{html.escape(descricao)}" style="{estilo}"></div><script type="application/json">{dados}'
            f'</script></div>{tabela}</figure>')


def bloco_grafico(nome):
    g = GRAFICOS[nome]()
    return _plotly(g["figura"], g["descricao"], g.get("tabela") or "")


def tabela_html(t):
    cab = "".join(f"<th>{c}</th>" for c in t["colunas"])
    linhas = []
    for i, r in enumerate(t["linhas"]):
        cel = []
        for c, v in zip(t["colunas"], r):
            marca = t["melhor"].get(c)
            cel.append(f'<td{" class=\"melhor\"" if marca and marca[i] else ""}>{v if v is not None else ""}</td>')
        linhas.append("<tr>" + "".join(cel) + "</tr>")
    return f'<table><thead><tr>{cab}</tr></thead><tbody>{"".join(linhas)}</tbody></table>'


def bloco_tabela(n):
    t = TABELAS[int(n)]
    if t["grafico"]:
        fig = GRAFICOS_TABELA[t["grafico"]](t)
        descricao = {"intervalos": "Gráfico de intervalos das diferenças", "calor": "Mapa de calor dos resultados",
                     "halteres": "Gráfico de halteres, antes e depois"}[t["grafico"]]
        return _plotly(fig, descricao, tabela_html(t))
    if t["recolher"]:
        return (f'<details class="numeros solta"><summary>Ver a tabela com os números</summary>'
                f'<div class="rolagem">{tabela_html(t)}</div></details>')
    return f'<div class="tabela rolagem">{tabela_html(t)}</div>'


def bloco_figura(nome):
    return ILUSTRACOES[nome]()


def saidas(h):
    h = re.sub(r"<p>\{\{grafico:(\w+)\}\}</p>", lambda m: bloco_grafico(m.group(1)), h)
    h = re.sub(r"<p>\{\{tabela:(\d+)\}\}</p>", lambda m: bloco_tabela(m.group(1)), h)
    return re.sub(r"<p>\{\{figura:([^}]+)\}\}</p>", lambda m: bloco_figura(m.group(1)), h)


# ------------------------------------------------------------------------------------------------------------- texto
def titulos(h, secoes):
    """Partes (h1 "Parte ..."), seções numeradas (h2 "2. Título") e ids; devolve o HTML e os itens do sumário."""
    itens = []

    def parte(m):
        pid, titulo = m.group(1), m.group(2)
        rot, resto = re.match(r"(Parte [IVX]+)\.\s*(.*)", titulo).groups()
        itens.append(("parte", pid, f"{rot}. {resto}"))
        return f'<h1 class="parte" id="{pid}"><span class="parte-rotulo">{rot}</span>{resto}</h1>'
    h = re.sub(r'<div id="(parte-[ivx]+)"></div>\s*<h1>(.*?)</h1>', parte, h, flags=re.S)

    def h2(m):
        titulo = m.group(1)
        n = re.match(r"(\d+)\.\s*(.*)", titulo)
        texto = n.group(2) if n else titulo
        sid = id_de(texto)
        itens.append(("secao", sid, re.sub(r"\s*\((?:A\d+[^)]*)\)\s*$", "", re.sub(r"<[^>]+>", "", texto))))
        num = f'<span class="numero">{n.group(1)}</span>' if n else ""
        return f'<h2 id="{sid}">{num}{texto}</h2>'
    h = re.sub(r"<h2>(.*?)</h2>", h2, h, flags=re.S)
    h = re.sub(r"<h3>(.*?)</h3>", lambda m: f'<h3 id="{id_de(m.group(1))}">{m.group(1)}</h3>', h, flags=re.S)
    h = re.sub(r'<p>(<a href="[^"]+">[^<]*→</a>)</p>', r'<p class="mais">\1</p>', h)
    ordem = {i: h.find(f'id="{i}"') for _, i, _ in itens}
    itens.sort(key=lambda item: ordem[item[1]])
    if secoes:  # versão curta: cada h2 abre uma seção
        partes = re.split(r"(<h2 [^>]*>.*?</h2>)", h, flags=re.S)
        h = partes[0] + "".join(f"<section>{partes[i]}{partes[i + 1]}</section>" for i in range(1, len(partes), 2))
    return h, itens


def corpo(texto, secoes=False):
    """Markdown com blocos `:::detalhe ... :::`, que viram blocos recolhíveis titulados pelo primeiro h3."""
    pedacos = re.split(r"^:::(detalhe)?\s*$", texto, flags=re.M)
    h, dentro = "", False
    for p in pedacos:
        if p == "detalhe":
            dentro = True
            continue
        if p is None:
            continue
        r = saidas(markdown(p))
        if dentro:
            m = re.search(r"<h3>(.*?)</h3>", r, flags=re.S)
            titulo = m.group(1) if m else "Ver detalhes"
            if m:
                r = r.replace(m.group(0), "", 1)
            h += (f'<details class="detalhe" id="{id_de(titulo)}"><summary><span>{titulo}</span></summary>'
                  f'<div class="detalhe-corpo">{r}</div></details>')
            dentro = False
        else:
            h += r
    return titulos(h, secoes)


def sumario(itens):
    links = "".join(f'<a class="{"nivel-parte" if tipo == "parte" else "nivel-secao"}" href="#{i}">{t}</a>'
                    for tipo, i, t in itens)
    return f'<nav class="sumario" id="sumario" aria-label="Seções"><p>Seções</p>{links}</nav>'


def pagina(meta, conteudo, itens, titulo_aba, atual):
    destaques = "".join(
        f'<div class="destaque"><span class="valor">{v.strip()}</span><span class="legenda">{l.strip()}</span></div>'
        for v, l in (d.split("|", 1) for d in meta.get("destaques", [])))
    destaques = f'<div class="destaques">{destaques}</div>' if destaques else ""
    frase = f'<p class="frase"><strong>Em uma frase:</strong> {meta["frase"]}</p>' if meta.get("frase") else ""
    outra = ('<a href="completo.html">Versão completa</a>' if atual == "index.html"
             else '<a href="index.html">Versão curta</a>')
    nav = sumario(itens) if meta.get("sumario") else ""
    botao = ('<button class="botao-secoes" type="button" aria-controls="sumario" aria-expanded="false">Seções</button>'
             if nav else "")
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{TITULO}: {titulo_aba}</title>
<meta name="description" content="{DESCRICAO}">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<meta property="og:type" content="website">
<meta property="og:locale" content="pt_BR">
<meta property="og:site_name" content="{TITULO}">
<meta property="og:title" content="{TITULO}: {titulo_aba}">
<meta property="og:description" content="{DESCRICAO}">
<meta property="og:url" content="{SITE_URL}{"" if atual == "index.html" else atual}">
<meta property="og:image" content="{SITE_URL}imagens/compartilhar.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{TITULO}: {SUBTITULO}">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="estilo.css">
<script src="{PLOTLY}" defer></script>
<script src="pagina.js" defer></script>
</head>
<body>
<header class="topo"><div class="topo-dentro">
<a class="topo-nome" href="index.html">{TITULO}</a>
<nav class="topo-links">{botao}{outra}<a href="{REPO}">Código no GitHub</a></nav>
</div></header>
{nav}
<main>
<div class="abertura">
<p class="rotulo">Trabalho de Conclusão de Curso · Ciência da Computação · UFPA · 2026</p>
<h1>{TITULO}</h1>
<p class="subtitulo">{SUBTITULO}</p>
<p class="autoria">Marco Aurélio Lima do Nascimento Jr. · Orientador: Prof. Dr. Claudomiro de Souza de Sales Júnior</p>
{frase}
{destaques}
<p class="aviso">{meta.get("aviso", "")} Nos gráficos, passe o mouse ou toque num ponto para ver o número exato.</p>
</div>
{conteudo}
</main>
<footer class="rodape">Marco Aurélio Lima do Nascimento Júnior · Trabalho de Conclusão de Curso, Ciência da Computação, Universidade Federal do Pará, 2026 · <a href="{REPO}">código, configurações e resultados no GitHub</a> · registro: <a href="{NOTEBOOK}">notebook de resultados</a> e <a href="{REPO}/blob/main/experimento/DECISOES.md">decisões</a> · texto e figuras sob <a href="https://creativecommons.org/licenses/by/4.0/deed.pt-br" rel="license">CC BY 4.0</a>, código sob <a href="{REPO}/blob/main/LICENSE">MIT</a></footer>
<button class="voltar-topo" type="button" aria-label="Voltar ao topo" title="Voltar ao topo">↑</button>
</body>
</html>
"""


def main():
    DOCS.mkdir(exist_ok=True)
    for arquivo in ("estilo.css", "pagina.js", "favicon.svg"):
        shutil.copy(SITE / arquivo, DOCS / arquivo)
    for fonte, saida, curta in [("curta.md", "index.html", True), ("completo.md", "completo.html", False)]:
        meta, texto = ler(fonte)
        conteudo, itens = corpo(texto, secoes=curta)
        aba = "resultados em resumo" if curta else meta.get("titulo_aba", "resultados completos")
        (DOCS / saida).write_text(pagina(meta, conteudo, itens, aba, saida), encoding="utf-8")
    (DOCS / ".nojekyll").touch()
    for f in ("index.html", "completo.html", "estilo.css", "pagina.js"):
        print(f"docs/{f}: {(DOCS / f).stat().st_size / 1e3:.0f} KB")


if __name__ == "__main__":
    main()
