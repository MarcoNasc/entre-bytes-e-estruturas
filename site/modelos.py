"""Páginas dos modelos (docs/modelos/): uma por modelo, com a leitura passo a passo, os resultados e os experimentos.

Os textos estão em site/conteudo/modelos/, os números vêm dos CSVs de experimento/results/analises/ (por modelos_dados.py) e o
comportamento está em site/modelos.js. Sem JavaScript, a página mostra os textos, as tabelas e os links. O passo a passo com dados
reais fica em modelos_leituras.py e as miniaturas animadas, em modelos_miniaturas.py.
"""
import csv
import html
import re
import shutil
from collections import defaultdict
from pathlib import Path

import idioma
import modelos_dados as dados
from idioma import t
from modelos_leituras import bloco_leitura, campos, grupo_de_botoes, json_seguro, lista
from modelos_miniaturas import MINIATURAS, css as css_miniaturas

SITE = Path(__file__).resolve().parent
ANALISES = SITE.parent / "experimento" / "results" / "analises"
# Na ordem da galeria; cada uma tem um .md em conteudo/modelos/ e uma miniatura
PAGINAS = ["rnn", "gru", "transformer", "cnn", "cnn-recorrentes", "random-forest", "boosting", "vizinhos", "regressao-logistica", "mlp",
           "fundacao"]
num = dados.num


def comum(g):
    meta, _ = g.ler(idioma.fonte("modelos/_comum.md"))
    c = {k: [campos(x, 3) for x in meta[k]] for k in ("testes", "entradas", "regioes", "ataques", "grupos")}
    assert [x[0] for x in c["testes"]] == [k for k, _ in dados.TESTES]
    # os CSVs trazem os nomes das regiões em português
    c["regioes_pt"] = [campos(x, 3)[0] for x in g.ler("modelos/_comum.md")[0]["regioes"]]
    return c


# --------------------------------------------------------------------------------------------------- 2. desempenho
def bloco_desempenho(meta, c, base):
    modelos = lista(meta["modelos"])
    entradas = [(k, n) for k, n, _ in c["entradas"] if any((m, k) in base for m in modelos)]
    linhas = "".join(
        f'<div class="teste" data-teste="{k}"><div class="teste-nome"><strong>{n}</strong><small>{d}</small></div>'
        '<div class="trilho" aria-hidden="true"></div><div class="teste-valor"></div></div>' for k, n, d in c["testes"])
    grupos = ""
    for k, n, _ in c["entradas"]:
        op = "".join(f'<option value="{m}|{k}">{dados.nome(m)}, {n.lower()}</option>' for m in dados.NOMES if (m, k) in base)
        grupos += f'<optgroup label="{n}">{op}</optgroup>'
    corpo = ""
    for m in modelos:
        for k, n, _ in c["entradas"]:
            if (m, k) not in base:
                continue
            cel = "".join(f'<td>{num(base[m, k][x]["media"])} ± {num(base[m, k][x]["dp"])}</td>' for x, _ in dados.TESTES)
            corpo += f"<tr><th scope=\"row\">{dados.nome(m)}, {n.lower()}</th>{cel}</tr>"
    cab = "".join(f"<th>{n}</th>" for _, n in dados.testes())
    analises = sorted({r["analise"] for m in modelos for (mm, _), ts in base.items() if mm == m for r in ts.values()},
                      key=lambda a: int(a[1:]))
    return f'''<div class="painel desempenho so-js" data-painel="desempenho" data-modelos="{",".join(modelos)}">
<div class="filtros">
<div class="filtro"><span class="filtro-nome">{t("Entrada")}</span>{grupo_de_botoes("entrada", t("Entrada do modelo"), entradas, entradas[0][0])}</div>
<label class="filtro"><span class="filtro-nome">{t("Comparar com")}</span><select data-d="comparar"><option value="">{t("Nenhum")}</option>{grupos}</select></label>
</div>
<p class="entrada-texto" data-d="entrada-texto"></p>
<div class="legenda" data-d="legenda"></div>
<div class="testes">{linhas}<div class="teste eixo" aria-hidden="true"><div></div><div class="escala">{"".join(f"<span>{num(v / 10, 1)}</span>" for v in range(5, 11))}</div><div></div></div></div>
</div>
<details class="numeros solta"><summary>{t("Ver a tabela com os números")}</summary><div class="rolagem"><table><thead><tr><th>{t("Modelo e entrada")}</th>{cab}</tr></thead><tbody>{corpo}</tbody></table></div>
<p class="nota">{t("Média ± desvio-padrão da acurácia balanceada: 25 rodadas em famílias nunca vistas e 20 nos outros testes. Fonte: análises {quais} do registro de decisões. Alguns modelos foram treinados em mais de uma análise, e por isso a versão curta traz médias ligeiramente diferentes na mesma coleta.", quais=", ".join(analises))}</p></details>'''


# --------------------------------------------------------------------------------------------------------- 3. foco
def bloco_foco(meta, c):
    modelo = meta["foco"]
    with open(ANALISES / "importancia_bytes" / "permutacao_por_bloco.csv", encoding="utf-8", newline="") as f:
        linhas = sorted((r for r in csv.DictReader(f) if r["model"] == modelo), key=lambda r: int(r["block"]))
    nomes = dict(zip(c["regioes_pt"], (n for n, _, _ in c["regioes"])))
    for r in linhas:
        r["most_common_region"] = nomes[r["most_common_region"]]
    if len(linhas) != 64:
        raise SystemExit(f"Importância por bloco de {modelo}: {len(linhas)} blocos.")
    quedas = [100 * float(r["auc_drop_mean"]) for r in linhas]
    teto = max(quedas)
    curto = {n: s for n, s, _ in c["regioes"]}
    barras = "".join(
        f'<span class="barra" style="--h:{max(q, 0) / teto:.3f}" data-dica="'
        + t("Bytes {a} a {b} · {regiao} · queda de {q} ponto de AUC", a=16 * i, b=16 * i + 15, regiao=r["most_common_region"], q=num(max(q, 0), 2))
        + '"></span>' for i, (q, r) in enumerate(zip(quedas, linhas)))
    regioes, i = "", 0
    while i < 64:
        j = i
        while j < 64 and linhas[j]["most_common_region"] == linhas[i]["most_common_region"]:
            j += 1
        regioes += regiao_html(linhas[i]["most_common_region"], curto, i / 64, j / 64)
        i = j
    soma = defaultdict(float)
    for q, r in zip(quedas, linhas):
        soma[r["most_common_region"]] += max(q, 0)
    maior = max(range(64), key=quedas.__getitem__)
    pontos = t("{n} pontos" if teto >= 2 else "{n} ponto", n=num(teto, 1))
    return f'''<figure class="painel foco" data-painel="foco">
<p class="foco-teto" aria-hidden="true">{pontos} {t("de AUC")}</p>
<div class="foco-barras" role="img" aria-label="{t("Queda da AUC por bloco de 16 bytes. Maior queda: {pontos}, nos bytes {a} a {b}, {regiao}.", pontos=pontos, a=16 * maior, b=16 * maior + 15, regiao=linhas[maior]["most_common_region"])}">{barras}</div>
<div class="regioes">{regioes}</div>
<div class="foco-eixo" aria-hidden="true"><span>byte 0</span><span>256</span><span>512</span><span>768</span><span>{t("1.023")}</span></div>
<figcaption>{t("Queda da AUC, em pontos, na média de 20 divisões. A faixa abaixo das barras mostra a região mais comum em cada bloco: ela muda de um arquivo para outro.")}</figcaption>
</figure>'''


def regiao_html(nome, curto, inicio, fim):
    largura = fim - inicio
    classe = " estreita" if largura < 0.07 else " larga" if largura > (5.6 * len(curto[nome]) + 6) / 292 else ""  # larga: cabe no celular
    return (f'<span class="regiao{classe}" style="left:{100 * inicio:.3f}%;width:{100 * largura:.3f}%" title="{nome}">'
            f'<b>{curto[nome]}</b></span>')


# ------------------------------------------------------------------------------------------------------- 4. ataque
# Nome de cada modelo atacado nos CSVs. A CNN do grupo só foi atacada numa análise à parte, com 3 divisões. Os modelos com
# bytes alinhados e as MLPs foram atacados depois do TCC (A54), com o mesmo ataque e as mesmas 20 divisões.
ALVOS = {"GRU": "GRU, bytes crus", "RNN": "RNN, bytes crus", "RANDOM_FOREST": "Random Forest, bytes crus",
         "CAMPOS": "Random Forest, 41 campos", "HIST_GB": "HistGradientBoosting, bytes crus", "XGBOOST": "XGBoost, bytes crus",
         "XGB_CAMPOS": "XGBoost, 41 campos", "XCEPTION": "CNN do grupo",
         "RF_ALINHADO": "Random Forest, bytes alinhados", "XGB_ALINHADO": "XGBoost, bytes alinhados",
         "RNN_ALINHADO": "RNN, bytes alinhados", "GRU_ALINHADO": "GRU, bytes alinhados",
         "MLP_CAMPOS": "MLP, 41 campos", "MLP_BYTES": "MLP, bytes crus", "MLP_ALINHADO": "MLP, bytes alinhados"}


def deteccoes(tres_divisoes=False):
    """{(modelo, ataque): detecção média} no teste da mesma coleta, com todos os grupos de campos editados."""
    soma = defaultdict(list)
    nomes = (["adulteracao_ampliado/metricas_por_seed.csv"] if tres_divisoes
             else ["boosting_robustez/adulteracao_por_seed.csv", "adulteracao_restantes/metricas_por_seed.csv"])
    for nome in nomes:
        with open(ANALISES / nome, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if tres_divisoes and r["set"] == "interno" and r["fase"] == "antes":
                    soma[r["model"], r["ataque"]].append(float(r["detectado"]))
                elif not tres_divisoes and r["set"] == "interno" and r["group"] in ("nenhum", "tudo"):
                    soma[r["model"], r["attack"]].append(float(r["recall"]))
    assert all(len(v) == (3 if tres_divisoes else 20) for v in soma.values())
    return {k: sum(v) / len(v) for k, v in soma.items()}


def bloco_ataque(meta, c):
    alvos = lista(meta["ataque"])
    tres = alvos == ["XCEPTION"]
    d = deteccoes(tres)
    modelos = sorted({m for m, _ in d}, key=lambda m: -d[m, "melhor_de_20"])
    ataques = [x for x in c["ataques"] if (alvos[0], x[0]) in d]
    pacote = {"alvos": alvos, "cenarios": [{"id": k, "texto": texto, "n": {a: round(100 * d[a, k]) for a in alvos}} for k, _, texto in ataques]}
    cab = "".join(f"<th>{n}</th>" for _, n, _ in ataques)
    corpo = "".join(f'<tr{" class=\"atual\"" if m in alvos else ""}><th scope="row">{t(ALVOS[m])}</th>'
                    + "".join(f"<td>{num(100 * d[m, k], 0)}%</td>" for k, _, _ in ataques) + "</tr>" for m in modelos)
    pontos = "<i></i>" * 100
    qual = (f'<div class="filtro"><span class="filtro-nome">{t("Modelo atacado")}</span>'
            f'{grupo_de_botoes("alvo", t("Modelo atacado"), [(a, t(ALVOS[a])) for a in alvos], alvos[0])}</div>' if len(alvos) > 1 else "")
    return f'''<div class="painel ataque so-js" data-painel="ataque">
{qual}
{grupo_de_botoes("ataque", t("Tipo de ataque"), [(k, n) for k, n, _ in ataques], "nenhum")}
<div class="ataque-corpo"><div class="cem" aria-hidden="true">{pontos}</div>
<div class="ataque-lado" aria-live="polite"><p class="ataque-valor"><strong data-a="n"></strong> {t("de 100")}</p><p class="ataque-legenda">{t("ransomwares detectados")}</p><p class="ataque-texto" data-a="texto"></p></div></div>
<script type="application/json" data-dados="ataque">{json_seguro(pacote)}</script>
</div>
<details class="numeros solta"><summary>{t("Ver a tabela com os modelos atacados")}</summary><div class="rolagem"><table><thead><tr><th>{t("Ransomware detectado")}</th>{cab}</tr></thead><tbody>{corpo}</tbody></table></div>
<p class="nota">{t("Teste na mesma coleta, média de {n} divisões.", n=3 if tres else 20)}</p></details>'''


# -------------------------------------------------------------------------------------------------- 5. experimentos
def bloco_experimentos(texto, modelos, ancoras):
    h = ""
    for parte in re.split(r"^### ", texto, flags=re.M)[1:]:
        titulo, *linhas = parte.strip().splitlines()
        itens = ""
        for linha in linhas:
            quais, pergunta, resposta, ancora = campos(linha.removeprefix("- "), 4)
            pergunta, resposta = (re.sub(r"\*([^*]+)\*", r"<em>\1</em>", x) for x in (pergunta, resposta))
            if ancora not in ancoras:
                raise SystemExit(f"Âncora que não existe na versão completa: {ancora}")
            if not set(lista(quais)) <= set(modelos):
                raise SystemExit(f"Modelo fora da página: {linha}")
            marcas = "".join(f'<span class="marca">{dados.nome(m)}</span>' for m in lista(quais)) if len(modelos) > 1 else ""
            itens += (f'<li data-modelos="{",".join(lista(quais))}"><a href="{"../" if idioma.atual == "pt" else "../../"}completo.html#{ancora}"><span class="exp-pergunta">{pergunta}</span>'
                      f'<span class="exp-resposta">{resposta}</span><span class="exp-pe">{marcas}<span class="exp-ver">{t("Ver os dados →")}</span></span></a></li>')
        numero, nome = re.match(r"(\d)\.\s*(.*)", titulo).groups()
        h += f'<div class="exp-grupo"><h3><span>{t("Pergunta {n}", n=numero)}</span>{nome}</h3><ul class="exps">{itens}</ul></div>'
    return h


# ---------------------------------------------------------------------------------------------------------- página
def cabeca(scripts=False):
    """Estilos e scripts da página. As duas línguas usam os mesmos arquivos; só dados.js é de cada uma."""
    p = "" if idioma.atual == "pt" else "../../modelos/"
    h = (f'<link rel="stylesheet" href="{p}modelos.css">\n<link rel="stylesheet" href="{p}miniaturas.css">\n'
         f'<script>document.documentElement.classList.add("js")</script>\n<script src="{p}miniaturas.js" defer></script>\n')
    return h + (f'{idioma.script_textos()}<script src="dados.js" defer></script>\n<script src="{p}modelos.js" defer></script>\n' if scripts else "")


def aviso_so(sid, meta, modelos):
    """Aviso de que a seção é de um só dos modelos da página. Some quando o modelo escolhido é esse."""
    so = meta.get(sid) if sid in ("foco", "ataque") else None
    if so not in modelos or len(modelos) == 1:
        return ""
    artigo = "o" if so in dados.MASCULINOS else "a"
    return (f'<p class="aviso-modelo" data-so="{so}"{" hidden" if so == modelos[0] else ""}>'
            + t(f"Esta análise foi feita só com {artigo} {{modelo}}.", modelo=dados.nome(so)) + "</p>")


def esquema(slug):
    return (f'<figure class="painel esquema"><div class="mini-quadro" style="view-transition-name:mini-{slug}">{MINIATURAS[slug].svg()}</div>'
            f'<figcaption>{t("Esquema de como o modelo trabalha, sem dados reais.")}</figcaption></figure>')


def vizinhas(g, slug):
    """Links para a página anterior e a próxima, na ordem da galeria."""
    i, h = PAGINAS.index(slug), ""
    for passo, classe, rotulo in [(-1, "antes", t("Anterior")), (1, "depois", t("Próximo"))]:
        if 0 <= i + passo < len(PAGINAS):
            outra = PAGINAS[i + passo]
            titulo = g.ler(idioma.fonte(f"modelos/{outra}.md"))[0]["titulo"]
            h += f'<a class="{classe}" href="{idioma.slug(outra)}.html"><small>{rotulo}</small>{titulo}</a>'
    return f'<nav class="vizinhas" aria-label="{t("Outros modelos")}">{h}</nav>'


def pagina_modelo(g, slug, base, ancoras):
    meta, texto = g.ler(idioma.fonte(f"modelos/{slug}.md"))
    c, modelos = comum(g), lista(meta["modelos"])
    conteudo, itens = "", []
    partes = re.split(r"^## (\w+): (.+)$", texto, flags=re.M)[1:]
    for n, (sid, titulo, corpo) in enumerate(zip(partes[::3], partes[1::3], partes[2::3]), 1):
        if sid == "experimentos":
            intro, resto = corpo.split("###", 1)
            h = g.markdown(intro) + bloco_experimentos("### " + resto.lstrip("# "), modelos, ancoras)
        else:
            h = g.markdown(corpo)
            fazer = {"leitura": lambda: bloco_leitura(meta, c), "funciona": lambda: esquema(slug), "desempenho": lambda: bloco_desempenho(meta, c, base),
                     "foco": lambda: bloco_foco(meta, c), "ataque": lambda: bloco_ataque(meta, c)}[sid]
            assert f"<p>{{{{{sid}}}}}</p>" in h, f"{slug}: falta {{{{{sid}}}}} na seção {sid}"
            h = h.replace(f"<p>{{{{{sid}}}}}</p>", fazer())
        conteudo += f'<section><h2 id="{sid}"><span class="numero">{n}</span>{titulo}</h2>{aviso_so(sid, meta, modelos)}{h}</section>'
        itens.append(("secao", sid, titulo))
    seletor = grupo_de_botoes("modelo", t("Modelo"), [(m, dados.nome(m)) for m in modelos], modelos[0]) if len(modelos) > 1 else ""
    miolo = f'''<div class="abertura modelo-abertura">
<p class="rotulo"><a href="index.html">{t("Modelos")}</a></p>
<div class="modelo-titulo"><h1 style="view-transition-name:titulo-{slug}">{meta["titulo"]}</h1><div class="so-js">{seletor}</div></div>
<p class="subtitulo">{meta["subtitulo"]}</p>
</div>
{conteudo}
{vizinhas(g, slug)}
<div class="dica" role="status" hidden></div>'''
    descricao = html.escape(f'{meta["titulo"]}: {meta["subtitulo"]} {t("Resultados e experimentos do TCC sobre detecção estática de ransomwares.")}')
    return g.documento(miolo, meta["titulo"], idioma.arquivo("modelos", slug), idioma.atual, descricao=descricao, itens=itens,
                       com_sumario=True, plotly=False, cabeca=cabeca(scripts=True))


def cartao(g, slug, base, nivel="h3", pasta=""):
    """Um modelo na galeria ou na faixa da versão curta. Sem números: o cartão explica, a página mede."""
    meta, _ = g.ler(idioma.fonte(f"modelos/{slug}.md"))
    entradas = [k for k in dados.ENTRADAS if any((m, k) in base for m in lista(meta["modelos"]))]
    marcas = "".join(f'<li style="--cor-entrada:var(--e-{k})">{dados.entrada(k)}</li>' for k in entradas)
    return (f'<a class="cartao" href="{pasta}{idioma.slug(slug)}.html"><span class="mini-quadro" style="view-transition-name:mini-{slug}">{MINIATURAS[slug].svg()}</span>'
            f'<{nivel} style="view-transition-name:titulo-{slug}">{meta["titulo"]}</{nivel}><p>{meta["subtitulo"]}</p><ul aria-label="{t("Entradas testadas")}">{marcas}</ul></a>')


def faixa(g):
    """Três modelos na versão curta, com o link para a galeria."""
    base = dados.carregar()
    cartoes = "".join(cartao(g, s, base, pasta=idioma.pasta("modelos") + "/") for s in ("gru", "cnn", "random-forest"))
    return f'''<div class="cartoes">{cartoes}</div>
<p class="mais"><a href="{idioma.pasta("modelos")}/index.html">{t("Ver todos os modelos →")}</a></p>'''


def galeria(g, base):
    meta, texto = g.ler(idioma.fonte("modelos/_galeria.md"))
    c, conteudo, usados = comum(g), "", []
    for nome, frase, slugs in c["grupos"]:
        usados += lista(slugs)
        cartoes = "".join(cartao(g, s, base) for s in lista(slugs))
        conteudo += f'<section><h2>{nome}</h2><p>{frase}</p><div class="cartoes">{cartoes}</div></section>'
    if usados != PAGINAS:
        raise SystemExit(f"Os grupos de _comum.md não batem com as páginas: {usados}")
    miolo = f'''<div class="abertura modelo-abertura">
<p class="rotulo">{t("Modelos")}</p>
<h1>{meta["titulo"]}</h1>
<p class="subtitulo">{meta["subtitulo"]}</p>
</div>
{conteudo}
<div class="galeria-nota">{g.markdown(texto)}</div>'''
    return g.documento(miolo, meta["titulo_aba"], idioma.arquivo("modelos", "index"), idioma.atual, descricao=html.escape(meta["descricao"]),
                       plotly=False, cabeca=cabeca())


def dados_js(c, base):
    """Os resultados de todos os modelos, num arquivo só para todas as páginas."""
    r = {}
    for (m, e), testes in base.items():
        r[f"{m}|{e}"] = {k: {"m": round(v["media"], 5), "v": [round(x, 3) for x in v["valores"]]} for k, v in testes.items()}
    return "window.MODELOS=" + json_seguro({"nomes": {m: dados.nome(m) for m in dados.NOMES}, "masculinos": dados.MASCULINOS, "entradas": {k: {"nome": n, "texto": x} for k, n, x in c["entradas"]},
                                            "resultados": r}) + ";\n"


def gerar_modelos(g):
    """g: o módulo gerar.py. Escreve docs/modelos/ ou docs/en/models/, conforme a língua."""
    base = dados.carregar()
    erros, conferidas = dados.conferir(base)
    if erros:
        raise SystemExit("Números que divergem da versão completa:\n  " + "\n  ".join(erros))
    ancoras = set(re.findall(r'id="([^"]+)"', (g.DOCS / "completo.html").read_text(encoding="utf-8")))
    saida = (g.DOCS / idioma.arquivo("modelos", "index")).parent
    saida.mkdir(exist_ok=True, parents=True)
    if idioma.atual == "pt":
        for arquivo in ("modelos.css", "modelos.js", "miniaturas.js"):
            shutil.copy(SITE / arquivo, saida / arquivo)
        (saida / "miniaturas.css").write_text(css_miniaturas(), encoding="utf-8")
    (saida / "dados.js").write_text(dados_js(comum(g), base), encoding="utf-8")
    (saida / "index.html").write_text(galeria(g, base), encoding="utf-8")
    for slug in PAGINAS:
        (saida / f"{idioma.slug(slug)}.html").write_text(pagina_modelo(g, slug, base, ancoras), encoding="utf-8")
    print(f"{saida.relative_to(g.RAIZ).as_posix()}/: galeria e {len(PAGINAS)} páginas; {conferidas} médias conferidas com a versão completa")
