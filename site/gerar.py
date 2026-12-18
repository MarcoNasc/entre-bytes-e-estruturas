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
import idioma
from traducao import traduzir, traduzir_figura  # noqa: E402

GRAFICOS = GRAFICOS | FIGURAS_NOTEBOOK

REPO = "https://github.com/MarcoNasc/entre-bytes-e-estruturas"
NOTEBOOK = f"{REPO}/blob/main/experimento/analises/resultados_TCC_ransomwares.ipynb"
PLOTLY = "https://cdn.plot.ly/plotly-cartesian-3.1.0.min.js"
# Escolhe o tema antes de desenhar a página, para não piscar: o que a pessoa escolheu no botão do topo (pagina.js) ou, sem
# escolha salva, o do sistema.
TEMA_INICIAL = ('(function(){var t;try{t=localStorage.getItem("tema")}catch(e){}'
                'if(t!=="claro"&&t!=="escuro")t=matchMedia("(prefers-color-scheme: light)").matches?"claro":"escuro";'
                'document.documentElement.dataset.tema=t})()')
SITE_URL = "https://marconasc.github.io/entre-bytes-e-estruturas/"
TITULO = "Entre bytes e estruturas"
SUBTITULO = "Uma investigação experimental sobre representações para detecção estática de ransomwares"
DESCRICAO = (f"{SUBTITULO}. Trabalho de Conclusão de Curso em Ciência da Computação, UFPA, 2026: "
             "resultados, gráficos interativos e código.")
# Textos fixos da página em cada língua.
TEXTOS = {
    "pt": dict(
        lang="pt-BR", og_locale="pt_BR", titulo=TITULO, subtitulo=SUBTITULO, descricao=DESCRICAO,
        rotulo="Trabalho de Conclusão de Curso · Ciência da Computação · UFPA · 2026",
        autoria="Marco Aurélio Lima do Nascimento Jr. · Orientador: Prof. Dr. Claudomiro de Souza de Sales Júnior",
        frase="Em uma frase:", mouse="Nos gráficos, passe o mouse ou toque num ponto para ver o número exato.",
        secoes="Seções", modelos="Modelos", topo="Voltar ao topo", tema=("Usar tema claro", "Usar tema escuro"), codigo=("Código no GitHub", "GitHub"), completa=("Versão completa", "Completa"),
        curta=("Versão curta", "Curta"),
        outra_lingua='<a class="lingua" href="{par}" hreflang="en" lang="en" title="English version">EN</a>',
        rodape=("Marco Aurélio Lima do Nascimento Júnior · Trabalho de Conclusão de Curso, Ciência da Computação, "
                "Universidade Federal do Pará, 2026 · <a href=\"{repo}\">código, configurações e resultados no GitHub</a> · "
                "registro: <a href=\"{notebook}\">notebook de resultados</a> e "
                "<a href=\"{repo}/blob/main/experimento/DECISOES.md\">decisões</a> · texto e figuras sob "
                "<a href=\"https://creativecommons.org/licenses/by/4.0/deed.pt-br\" rel=\"license\">CC BY 4.0</a>, "
                "código sob <a href=\"{repo}/blob/main/LICENSE\">MIT</a>"),
    ),
    "en": dict(
        lang="en", og_locale="en_US", titulo="Between bytes and structures",
        subtitulo="An experimental investigation of representations for static ransomware detection",
        descricao=("An experimental investigation of representations for static ransomware detection. Undergraduate "
                   "thesis in Computer Science, Federal University of Pará (UFPA), Brazil, 2026: results, interactive "
                   "charts and code."),
        rotulo="Undergraduate thesis · Computer Science · UFPA, Brazil · 2026",
        autoria="Marco Aurélio Lima do Nascimento Jr. · Advisor: Prof. Claudomiro de Souza de Sales Júnior",
        frase="In one sentence:", mouse="In the charts, hover over or tap a point to see the exact number.",
        secoes="Sections", modelos="Models", topo="Back to top", tema=("Switch to light theme", "Switch to dark theme"), codigo=("Code on GitHub", "GitHub"),
        completa=("Full version", "Full"), curta=("Short version", "Short"),
        outra_lingua='<a class="lingua" href="{par}" hreflang="pt-BR" lang="pt-BR" title="Versão em português">PT</a>',
        rodape=("Marco Aurélio Lima do Nascimento Júnior · Undergraduate thesis, Computer Science, Federal University "
                "of Pará, Brazil, 2026 · <a href=\"{repo}\">code, configurations and results on GitHub</a> · text and "
                "figures under <a href=\"https://creativecommons.org/licenses/by/4.0/\" rel=\"license\">CC BY 4.0</a>, "
                "code under <a href=\"{repo}/blob/main/LICENSE\">MIT</a>"),
    ),
}


def tr(texto):
    """Texto gerado em Python, na língua da página."""
    return traduzir(texto) if idioma.atual == "en" else texto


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
    if idioma.atual == "en":
        fig, descricao, tabela_html = traduzir_figura(fig), traduzir(descricao), traduzir(tabela_html)
    dados = json.dumps(fig, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    lay = fig["layout"]
    minimo = (lay.get("meta") or {}).get("largura_minima")
    estilo = f"height:{lay['height']}px" + (f";min-width:{minimo}px" if minimo else "")
    tabela = (f'<details class="numeros"><summary>{tr("Ver a tabela com os números")}</summary>'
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
        return (f'<details class="numeros solta"><summary>{tr("Ver a tabela com os números")}</summary>'
                f'<div class="rolagem">{tr(tabela_html(t))}</div></details>')
    return f'<div class="tabela rolagem">{tr(tabela_html(t))}</div>'


def bloco_figura(nome):
    return tr(ILUSTRACOES[nome]())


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
        rot, resto = re.match(r"(Part[e]? [IVX]+)\.\s*(.*)", titulo).groups()
        itens.append(("parte", pid, f"{rot}. {resto}"))
        return f'<h1 class="parte" id="{pid}"><span class="parte-rotulo">{rot}</span>{resto}</h1>'
    h = re.sub(r'<div id="(part[e]?-[ivx]+)"></div>\s*<h1>(.*?)</h1>', parte, h, flags=re.S)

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


def sumario(itens, rotulo):
    links = "".join(f'<a class="{"nivel-parte" if tipo == "parte" else "nivel-secao"}" href="#{i}">{t}</a>'
                    for tipo, i, t in itens)
    return f'<nav class="sumario" id="sumario" aria-label="{rotulo}"><p>{rotulo}</p>{links}</nav>'


def rotulo(par):
    """Rótulo de link com uma forma longa e uma curta (a curta aparece no celular)."""
    longo, curto = par
    return f'<span class="longo">{longo}</span><span class="curto">{curto}</span>'


def documento(miolo, titulo_aba, atual, lingua="pt", descricao=None, itens=(), com_sumario=False, plotly=True, cabeca=""):
    """Moldura comum: cabeça, barra do topo, sumário e rodapé em volta do miolo. atual: caminho dentro de docs/."""
    x = TEXTOS[lingua]
    raiz = "../" * atual.count("/")               # caminho de volta a docs/
    par = idioma.par(atual)                       # a mesma página na outra língua
    descricao = descricao or x["descricao"]
    completa = idioma.COMPLETA[lingua]
    if atual == completa:
        outra = f'<a href="index.html">{rotulo(x["curta"])}</a>'
    else:
        outra = f'<a href="{raiz if lingua == "pt" else raiz[3:]}{completa.split("/")[-1]}">{rotulo(x["completa"])}</a>'
    if lingua == "en":
        miolo = idioma.ligar_completa(miolo, atual)
    outra = (f'<a href="{raiz}{idioma.arquivo("modelos", "index", lingua)}">{x["modelos"]}</a>'
             f'<a href="{raiz}{idioma.arquivo("explore", "index", lingua)}">Explore</a>') + outra
    nav = sumario(itens, x["secoes"]) if com_sumario else ""
    botao = (f'<button class="botao-secoes" type="button" aria-controls="sumario" aria-expanded="false">{x["secoes"]}'
             '</button>' if nav else "")
    lingua_link = x["outra_lingua"].format(par=raiz + par)
    botao_tema = (f'<button class="botao-tema" type="button" data-claro="{x["tema"][0]}" data-escuro="{x["tema"][1]}" '
                  f'aria-label="{x["tema"][0]}" title="{x["tema"][0]}"></button>')
    url = SITE_URL + ("" if atual == "index.html" else atual.removesuffix("index.html"))
    em_pt, em_en = (atual, par) if lingua == "pt" else (par, atual)
    alternativas = "".join(
        f'<link rel="alternate" hreflang="{l}" href="{SITE_URL}{p.removesuffix("index.html")}">\n' for l, p in (("pt-BR", em_pt), ("en", em_en)))
    rodape = x["rodape"].format(repo=REPO, notebook=NOTEBOOK)
    inicio = f"{raiz}index.html" if lingua == "pt" else "./" if atual.count("/") == 1 else "../index.html"
    return f"""<!DOCTYPE html>
<html lang="{x["lang"]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{x["titulo"]}: {titulo_aba}</title>
<meta name="description" content="{descricao}">
{alternativas}<link rel="icon" href="{raiz}favicon.svg" type="image/svg+xml">
<meta property="og:type" content="website">
<meta property="og:locale" content="{x["og_locale"]}">
<meta property="og:site_name" content="{x["titulo"]}">
<meta property="og:title" content="{x["titulo"]}: {titulo_aba}">
<meta property="og:description" content="{descricao}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE_URL}imagens/{"compartilhar" if lingua == "pt" else "share"}.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{x["titulo"]}: {x["subtitulo"]}">
<meta name="twitter:card" content="summary_large_image">
<script>{TEMA_INICIAL}</script>
<link rel="stylesheet" href="{raiz}estilo.css">
{f'<script src="{PLOTLY}" defer></script>{chr(10)}' if plotly else ""}<script src="{raiz}pagina.js" defer></script>
{cabeca}</head>
<body>
<header class="topo"><div class="topo-dentro">
<a class="topo-nome" href="{inicio}">{x["titulo"]}</a>
<nav class="topo-links">{botao}{outra}<a class="so-tela-larga" href="{REPO}">{rotulo(x["codigo"])}</a>{lingua_link}{botao_tema}</nav>
</div></header>
{nav}
<main>
{miolo}
</main>
<footer class="rodape">{rodape}</footer>
<button class="voltar-topo" type="button" aria-label="{x["topo"]}" title="{x["topo"]}">↑</button>
</body>
</html>
"""


def pagina(meta, conteudo, itens, titulo_aba, atual, lingua="pt", cabeca=""):
    """As versões curta e completa: abertura com o título do trabalho e, abaixo, o texto."""
    x = TEXTOS[lingua]
    destaques = "".join(
        f'<div class="destaque"><span class="valor">{v.strip()}</span><span class="legenda">{l.strip()}</span></div>'
        for v, l in (d.split("|", 1) for d in meta.get("destaques", [])))
    destaques = f'<div class="destaques">{destaques}</div>' if destaques else ""
    from explore import previa as fazer_previa  # aqui porque explore usa as funções deste arquivo
    previa = fazer_previa(sys.modules[__name__], meta) if meta.get("previa") else ""
    frase = f'<p class="frase"><strong>{x["frase"]}</strong> {meta["frase"]}</p>' if meta.get("frase") else ""
    miolo = f"""<div class="abertura">
<p class="rotulo">{x["rotulo"]}</p>
<h1>{x["titulo"]}</h1>
<p class="subtitulo">{x["subtitulo"]}</p>
<p class="autoria">{x["autoria"]}</p>
{frase}
{previa}
{destaques}
<p class="aviso">{meta.get("aviso", "")} {x["mouse"]}</p>
</div>
{conteudo}"""
    return documento(miolo, titulo_aba, atual, lingua, itens=itens, com_sumario=bool(meta.get("sumario")), cabeca=cabeca)


def main():
    DOCS.mkdir(exist_ok=True)
    for arquivo in ("estilo.css", "pagina.js", "favicon.svg"):
        shutil.copy(SITE / arquivo, DOCS / arquivo)
    # as completas vêm antes: os links das outras páginas em inglês dependem das âncoras delas
    paginas = [("completo.md", "completo.html", False, "pt"), ("en/completo.md", "en/full.html", False, "en"),
               ("curta.md", "index.html", True, "pt"), ("en/curta.md", "en/index.html", True, "en")]
    idioma.ancoras.cache_clear()
    from modelos import faixa, gerar_modelos  # aqui porque estes módulos usam as funções deste arquivo
    from explore import convites, gerar_explore
    for fonte, saida, curta, lingua in paginas:
        idioma.atual = lingua
        meta, texto = ler(fonte)
        conteudo, itens = corpo(texto, secoes=curta)
        conteudo = convites(sys.modules[__name__], conteudo)
        cabeca = ""
        if "<p>{{modelos}}</p>" in conteudo:
            conteudo = conteudo.replace("<p>{{modelos}}</p>", faixa(sys.modules[__name__]))
            raiz = "../" * saida.count("/")
            cabeca = (f'<link rel="stylesheet" href="{raiz}modelos/miniaturas.css">\n'
                      f'<script src="{raiz}modelos/miniaturas.js" defer></script>\n')
        if meta.get("previa"):
            cabeca += (f'<script>document.documentElement.classList.add("js")</script>\n'
                       f'<script src="{"../" * saida.count("/")}explore/viagem.js" defer></script>\n')
        aba = meta.get("titulo_aba") or ("resultados em resumo" if curta else "resultados completos")
        (DOCS / saida).parent.mkdir(exist_ok=True)
        (DOCS / saida).write_text(pagina(meta, conteudo, itens, aba, saida, lingua, cabeca), encoding="utf-8")
    for idioma.atual in ("pt", "en"):
        gerar_modelos(sys.modules[__name__])
        gerar_explore(sys.modules[__name__])
    idioma.atual = "pt"
    (DOCS / "en" / "textos.js").write_text(idioma.textos_js(), encoding="utf-8")
    (DOCS / ".nojekyll").touch()
    for f in ("index.html", "completo.html", "en/index.html", "en/full.html", "estilo.css", "pagina.js"):
        print(f"docs/{f}: {(DOCS / f).stat().st_size / 1e3:.0f} KB")


if __name__ == "__main__":
    main()
