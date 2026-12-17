"""Páginas interativas (docs/explore/): a viagem do arquivo, a régua de dificuldade, o laboratório do ataque, o simulador de
antivírus e o jogo.

Os textos estão em site/conteudo/explore/ e o comportamento, em site/explore.js. Os números vêm das mesmas bases das páginas dos
modelos (modelos_dados.py), de experimento/results/analises/prevalencia/resumo.csv e de ataque.json, jogo.json e viagem.json,
gerados por experimento/analises/dados_site_explore.py. Sem JavaScript, cada página mostra os textos e uma tabela com os resultados.
"""
import csv
import html
import re
import shutil
from datetime import datetime, timezone

import idioma
import modelos
import modelos_dados as dados
from idioma import t
from modelos_leituras import campos, grupo_de_botoes, json_seguro, lista, pacote_json

num = dados.num
PAGINAS = ["viagem", "regua", "ataque", "antivirus", "jogo"]
PREVALENCIAS = [("0.5", "1 em cada 2"), ("0.1", "1 em 10"), ("0.01", "1 em 100"), ("0.001", "1 em 1.000")]
NOMES_ATAQUE = [("GRU", "GRU, bytes crus"), ("RNN", "RNN, bytes crus"), ("RANDOM_FOREST", "Random Forest, bytes crus"),
                ("CAMPOS", "Random Forest, 41 campos")]
NOMES_JOGO = NOMES_ATAQUE[:2] + [("CNN_PEQUENA", "CNN pequena, bytes crus")] + NOMES_ATAQUE[2:]


def ler_json(nome):
    return dados.json.loads((dados.FONTE / f"{nome}.json").read_text(encoding="utf-8"))


def medias(h, base):
    """Troca {{media:MODELO.entrada.teste}} pela média, com três casas."""
    return re.sub(r"\{\{media:(\w+)\.(\w+)\.(\w+)\}\}", lambda m: num(base[m[1], m[2]][m[3]]["media"]), h)


def tabela(colunas, linhas, resumo, aberta=False):
    cab = "".join(f"<th>{c}</th>" for c in colunas)
    corpo = "".join(f'<tr><th scope="row">{l[0]}</th>' + "".join(f"<td>{c}</td>" for c in l[1:]) + "</tr>" for l in linhas)
    return (f'<details class="numeros"{" open" if aberta else ""}><summary>{resumo}</summary><div class="rolagem"><table><thead><tr>{cab}</tr></thead>'
            f"<tbody>{corpo}</tbody></table></div></details>")


def filtro(nome, controle):
    return f'<div class="filtro"><span class="filtro-nome">{nome}</span>{controle}</div>'


def selecao(nome, rotulo, opcoes):
    op = "".join(f'<option value="{v}">{n}</option>' for v, n in opcoes)
    return f'<label class="filtro"><span class="filtro-nome">{rotulo}</span><select data-d="{nome}">{op}</select></label>'


# ------------------------------------------------------------------------------------------------------- valores dos campos
def milhar(v):
    s = f"{int(v):,}"
    return s if idioma.atual == "en" else s.replace(",", ".")


MESES = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def data(v):
    d = datetime.fromtimestamp(int(v), timezone.utc)
    s = f"{MESES[d.month - 1]} {d.day}, {d.year}" if idioma.atual == "en" else d.strftime("%d/%m/%Y")
    return s + (t(" (no futuro)") if d.year > 2026 else "")


def protecoes(v):
    nomes = [n for bit, n in [(0x40, "ASLR"), (0x100, "DEP"), (0x4000, "CFG")] if int(v) & bit]
    return ", ".join(nomes) or t("nenhuma")


FORMATOS = {"num": milhar, "data": data, "versao": lambda v: num(v, 2) if v % 1 else milhar(v), "protecoes": protecoes,
            "tamanho": lambda v: f"{milhar(round(v / 1024))} KB", "sim": lambda v: t("sim") if v else t("não")}


# ------------------------------------------------------------------------------------------------------- viagem do arquivo
VIAGEM = {"timestamp": ("timestamp", "data"), "linker": ("linker", "versao"), "n_secoes": ("n_secoes", "num"),
          "entry_point": ("entry_point", "num"), "os_major": ("versão do sistema", "num"), "size_of_image": ("size_of_image", "tamanho"),
          "checksum": ("checksum", "num"), "dll_characteristics": ("dll_characteristics", "protecoes")}   # campo: (nome em byte_map, formato)


def pacote_viagem(nomes):
    """Os dois arquivos da viagem e os campos pedidos, {campo: nome}: posição de cada campo e valor já formatado."""
    lidos, onde, floresta = dados.leituras()["arquivos"], ler_json("viagem"), dados.leitura("floresta")
    valores = {a: dict(zip(floresta["campos"], floresta["arquivos"][a]["valores"])) for a in lidos}
    linhas = [{"nome": n, **{a: {"em": onde[a]["campos"][VIAGEM[k][0]], "valor": FORMATOS[VIAGEM[k][1]](valores[a][k])} for a in lidos}}
              for k, n in nomes.items()]
    return {"cores": dados.leitura("cnn")["cores"], "campos": linhas,
            "arquivos": {a: {"bytes": lidos[a]["bytes"], "pe": onde[a]["pe"]} for a in lidos}}


def previa(g, meta):
    """Abertura da página inicial: a viagem do arquivo em quatro etapas, que passam sozinhas uma vez (viagem.js)."""
    viagem, _ = g.ler(idioma.fonte("explore/viagem.md"))
    nomes = dict(campos(x, 2) for x in viagem["campos"])
    pacote = pacote_viagem({k: nomes[k] for k in meta["previa_campos"].split()})
    etapas = [campos(x, 3) for x in meta["previa"]]
    valores = "; ".join(f'{l["nome"]}: {l["ransomware"]["valor"]} | {l["legitimo"]["valor"]}' for l in pacote["campos"])
    botoes = "".join(f'<button type="button" data-etapa="{sid}" data-descricao="{html.escape(legenda + (f" {valores}." if sid == "campos" else ""))}" '
                     f'aria-pressed="{"true" if i == 0 else "false"}">{nome}</button>' for i, (sid, nome, legenda) in enumerate(etapas))
    legendas = "".join(f'<p{" class=\"ativa\"" if i == 0 else ""}>{legenda}</p>' for i, (_, _, legenda) in enumerate(etapas))
    return f'''<div class="previa" role="group" aria-label="{viagem["titulo"]}">
<div class="previa-nomes" aria-hidden="true"><span class="ransomware">Ransomware</span><span class="legitimo">{t("Programa legítimo")}</span></div>
<canvas role="img"></canvas>
<div class="previa-controles">{botoes}<button type="button" class="previa-tocar" data-pausar="{t("Pausar")}" data-continuar="{t("Continuar")}" data-repetir="{t("Repetir")}"></button></div>
<div class="previa-pe"><div class="previa-legendas">{legendas}</div><a href="explore/{idioma.slug("viagem")}.html">{meta["previa_link"]}</a></div>
{pacote_json(pacote)}
</div>'''


def pagina_viagem(g, meta, texto, base):
    nomes = [campos(x, 2) for x in meta["campos"]]
    assert [k for k, _ in nomes] == list(VIAGEM)
    pacote = pacote_viagem(dict(nomes))
    linhas = pacote["campos"]
    passos = re.split(r"^## (\w+): (.+)$", texto, flags=re.M)[1:]
    h = "".join(f'<section class="viagem-passo" data-passo="{sid}"><h2 id="{sid}">{titulo}</h2>{g.markdown(corpo)}</section>'
                for sid, titulo, corpo in zip(passos[::3], passos[1::3], passos[2::3]) if sid != "fim")
    tab = tabela([t("Campo"), "Ransomware", t("Programa legítimo")],
               [[l["nome"]] + [f'{l[a]["valor"]} <small>(byte {l[a]["em"][0]})</small>' for a in ("ransomware", "legitimo")] for l in linhas],
               t("Ver os oito campos em tabela"))
    fim = f'<section class="viagem-fim"><h2 id="{passos[-3]}">{passos[-2]}</h2>{g.markdown(passos[-1])}{tab}</section>'
    return f'''<div class="viagem" data-painel="viagem">
<div class="viagem-figura so-js"><div class="viagem-nomes" aria-hidden="true"><span class="ransomware">Ransomware</span><span class="legitimo">{t("Programa legítimo")}</span></div>
<canvas data-l="quadro" role="img"></canvas><div class="viagem-pontos" data-l="pontos" aria-hidden="true"></div></div>
<div class="viagem-texto">{h}</div>
{pacote_json(pacote)}
</div>
{fim}'''


# ---------------------------------------------------------------------------------------------------- régua de dificuldade
def pagina_dos_modelos(g):
    """{modelo: página em docs/modelos/}"""
    return {m: s for s in modelos.PAGINAS for m in lista(g.ler(f"modelos/{s}.md")[0]["modelos"])}


def painel_regua(g, meta, base):
    testes = [campos(x, 3) for x in meta["testes"]]
    assert sorted(x[0] for x in testes) == sorted(k for k, _ in dados.TESTES)
    gerais = [sum(v[k]["media"] for v in base.values()) / len(base) for k, _, _ in testes]
    assert gerais == sorted(gerais, reverse=True), "a régua não está da maior para a menor média"
    principais = [tuple(x.split(".")) for x in lista(meta["principais"])]
    assert all(p in base for p in principais)
    paginas = pagina_dos_modelos(g)
    itens = [{"id": f"{m}.{e}", "nome": dados.nome(m), "entrada": e, "principal": (m, e) in principais, "pagina": idioma.slug(paginas[m]),
              "m": [round(v[x]["media"], 5) for x, _, _ in testes]} for (m, e), v in base.items()]
    ordem = sorted(base, key=lambda k: -base[k][testes[0][0]]["media"])
    linhas = []
    for e in dados.ENTRADAS:
        for m, k in ordem:
            if k == e:
                linhas.append([f'<a href="../{idioma.nome_pasta("modelos")}/{idioma.slug(paginas[m])}.html">{dados.nome(m)}</a>, {dados.entrada(e).lower()}'] +
                              [num(base[m, k][x]["media"]) for x, _, _ in testes])
    entradas = [("todas", t("Todas"))] + dados.entradas()
    marcas = "".join(f'<button type="button" data-ir="{i}"><b>{n}</b></button>' for i, (_, n, _) in enumerate(testes))
    pacote = {"testes": [{"nome": n, "texto": x} for _, n, x in testes], "entradas": dict(dados.entradas()), "itens": itens,
              "pasta": f"../{idioma.nome_pasta('modelos')}/"}
    return f'''<div class="painel so-js" data-painel="regua">
<div class="regua-topo"><div class="regua-pontas" aria-hidden="true"><span>{t("Mais fácil")}</span><span>{t("Mais difícil")}</span></div>
<input type="range" min="0" max="{len(testes) - 1}" step="1" value="0" aria-label="{t("Dificuldade do teste")}" data-l="barra">
<div class="regua-marcas">{marcas}</div></div>
<p class="regua-teste" aria-live="polite"><strong data-l="nome"></strong> <span data-l="texto"></span></p>
<div class="filtros">{filtro(t("Entrada"), grupo_de_botoes("entrada", t("Entrada do modelo"), entradas, "todas"))}
{filtro(t("Modelos"), grupo_de_botoes("quais", t("Modelos na lista"), [("principais", t("Principais")), ("todos", t("Todos"))], "principais"))}</div>
<div class="legenda">{"".join(f'<span style="--cor-entrada:var(--e-{k})">{n}</span>' for k, n in dados.entradas())}</div>
<ol class="regua-lista" data-l="lista"></ol>
<div class="regua-eixo" aria-hidden="true"><span>{num(0.5, 1)}<br>{t("sorteio")}</span><span>{num(0.75, 2)}</span><span>{num(1, 1)}<br>{t("acerta tudo")}</span></div>
<p class="passo-texto" data-l="escolhido" aria-live="polite"></p>
{pacote_json(pacote)}
</div>
{tabela([t("Modelo e entrada")] + [n for _, n, _ in testes], linhas, t("Ver o mapa completo: {n} combinações em 5 testes", n=len(base)))}'''


# ---------------------------------------------------------------------------------------------------- laboratório do ataque
def painel_ataque(g, meta, base):
    a, lido = ler_json("ataque"), dados.leituras()["arquivos"]["ransomware"]
    grupos = [campos(x, 3) for x in meta["grupos"]]
    assert [k for k, _, _ in grupos] == a["grupos"]
    botoes = "".join(f'<label class="campo-troca"><input type="checkbox" data-grupo="{i}"><span><b>{n}</b><small>{x}</small></span></label>'
                     for i, (_, n, x) in enumerate(grupos))
    linhas = "".join(f'<div class="doador" data-modelo="{m}"><strong>{t(n)}</strong><div class="doador-trilho" aria-hidden="true"></div><span class="doador-valor"></span></div>'
                     for m, n in NOMES_ATAQUE)
    barras = "".join(f'<div class="cai" data-modelo="{m}"><strong>{t(n)}</strong><div class="cai-trilho" aria-hidden="true"><i class="antes"></i><i class="media"></i><i class="melhor"></i></div>'
                     '<span class="cai-valor"></span></div>' for m, n in NOMES_ATAQUE)
    pacote = {"ransomwares": a["ransomwares"], "modelos": a["modelos"], "bytes": lido["bytes"],
              "grupos": [{"nome": n, "trechos": a["trechos"][k]} for k, n, _ in grupos]}
    combinacoes = [(t("Nenhum campo"), 0)] + [(t("Só {campo}", campo=n if idioma.atual == "en" else n[0].lower() + n[1:]), 1 << i)
                                              for i, (_, n, _) in enumerate(grupos)] + [(t("Todos os campos"), 63)]
    tab = tabela([t("Campos copiados")] + [t(n) for _, n in NOMES_ATAQUE],
               [[n] + [f'{num(a["modelos"][m]["media"][c], 1)}% | {num(a["modelos"][m]["melhor"][c], 1)}%' for m, _ in NOMES_ATAQUE] for n, c in combinacoes],
               t("Ver em tabela: detecção com um programa sorteado | com o melhor de 20"))
    return f'''<div class="painel so-js" data-painel="ataque-lab">
<p class="etapa-nome">{t("1. Escolha os campos que vai copiar")}</p>
<div class="campos-troca">{botoes}</div>
<div class="escolha"><button type="button" data-tudo="63">{t("Copiar todos")}</button><button type="button" data-tudo="0">{t("Desfazer")}</button></div>
<p class="etapa-nome">{t("2. O cabeçalho editado")}</p>
<canvas class="cabecalho" width="64" height="16" data-l="cabecalho" aria-hidden="true"></canvas>
<p class="nota" data-l="editados" aria-live="polite"></p>
<p class="etapa-nome">{t("3. O que cada modelo responde a este ransomware")}</p>
<p class="nota">{t("Cada ponto é o mesmo ransomware com os campos de um de 20 programas legítimos. À esquerda da linha, o modelo foi enganado.")}</p>
<div class="doadores">{linhas}<div class="doador-eixo" aria-hidden="true"><span>{t("0%: legítimo")}</span><span>50%</span><span>100%: ransomware</span></div></div>
<p class="etapa-nome">{t("4. E nos {n} ransomwares do teste", n=a["ransomwares"])}</p>
<div class="legenda cai-legenda"><span class="l-antes">{t("Sem ataque")}</span><span class="l-media">{t("Um programa sorteado")}</span><span class="l-melhor">{t("O melhor de 20 programas")}</span></div>
<div class="caem">{barras}<div class="doador-eixo" aria-hidden="true"><span>{t("0% detectados")}</span><span>50%</span><span>100%</span></div></div>
<p class="passo-texto" data-l="texto" aria-live="polite"></p>
{pacote_json(pacote)}
</div>
{tab}'''


# ------------------------------------------------------------------------------------------------------ simulador de antivírus
def taxas():
    """{base: {rigor: {modelo: [detecção, alarme falso]}}}"""
    onde = {("limiar_0.5", "rands"): ("rands", "comum"), ("limiar_0.5", "outras_fontes"): ("outras_fontes", "comum"),
            ("tfp_0.1%", "mesma_fonte"): ("rands", "rigido"), ("tfp_0.1%", "outra_fonte"): ("outras_fontes", "rigido")}
    r = {b: {"comum": {}, "rigido": {}} for b in ("rands", "outras_fontes")}
    with open(dados.FONTE.parent / "prevalencia" / "resumo.csv", encoding="utf-8", newline="") as f:
        for l in csv.DictReader(f):
            b, rigor = onde[l["parte"], l["conjunto"]]
            r[b][rigor][l["model"]] = [float(l["recall"]), float(l["fpr"])]
    return r


def alarmes(taxa, p):
    """Alarmes falsos para cada ransomware detectado, quando uma fração p dos programas é ransomware."""
    return taxa[1] * (1 - p) / (taxa[0] * p)


def painel_antivirus(g, meta, base):
    medidas, opcoes = taxas(), [campos(x, 2) for x in meta["modelos"]]
    assert all({m for m, _ in opcoes} == set(v) for b in medidas.values() for v in b.values())
    linhas = []
    for b, nome in [("rands", "RanDS"), ("outras_fontes", "MarauderMap + Goodware")]:
        for m, n in opcoes:
            d, f = medidas[b]["comum"][m]
            linhas.append([n, nome, f"{num(100 * d, 1)}%", f"{num(100 * f, 1)}%", num(alarmes((d, f), 0.01), 0), num(alarmes((d, f), 0.001), 0)])
    tab = tabela([t(x) for x in ("Modelo", "Base", "Ransomwares detectados", "Legítimos acusados", "Alarmes por detecção, 1 em 100",
                                 "Alarmes por detecção, 1 em 1.000")], linhas, t("Ver em tabela, com o limiar comum"))
    return f'''<div class="painel so-js" data-painel="antivirus">
{filtro(t("Quantos programas são ransomware?"), grupo_de_botoes("raro", t("Presença de ransomware"), [(v, t(n)) for v, n in PREVALENCIAS], "0.5"))}
<div class="filtros antivirus-filtros">{selecao("modelo", t("Modelo"), opcoes)}
{filtro(t("Arquivos de"), grupo_de_botoes("base", t("Base dos arquivos"), [("rands", "RanDS"), ("outras_fontes", "MarauderMap + Goodware")], "rands"))}
{filtro(t("Rigor"), grupo_de_botoes("rigor", t("Rigor do antivírus"), [("comum", t("Comum")), ("rigido", t("Rígido"))], "comum"))}</div>
<p class="antivirus-manchete" aria-live="polite"><strong data-l="razao"></strong> <span data-l="razao-texto"></span></p>
<canvas class="mil" data-l="mil" aria-hidden="true"></canvas>
<ul class="mil-legenda">
<li class="k-detectado">{t("Ransomware detectado:")} <b data-l="detectado"></b></li><li class="k-escapou">{t("Ransomware que escapou:")} <b data-l="escapou"></b></li>
<li class="k-falso">{t("Alarme falso:")} <b data-l="falso"></b></li><li class="k-livre">{t("Legítimo liberado:")} <b data-l="livre"></b></li></ul>
<p class="passo-texto" data-l="texto"></p>
{pacote_json({"taxas": medidas, "nomes": dict(opcoes)})}
</div>
{tab}'''


# ------------------------------------------------------------------------------------------------------------- você acerta?
def painel_jogo(g, meta, base):
    j, descritos = ler_json("jogo"), [campos(x, 4) for x in meta["campos"]]
    arquivos = [{"bytes": a["bytes"], "ransomware": a["ransomware"], "campos": [FORMATOS[f](a["campos"][k]) for k, _, f, _ in descritos],
                 "modelos": [a["modelos"][m] for m, _ in NOMES_JOGO]} for a in j["arquivos"]]
    pacote = {"cores": dados.leitura("cnn")["cores"], "arquivos": arquivos, "campos": [{"nome": n, "texto": x} for _, n, _, x in descritos],
              "modelos": [{"nome": t(n), "teste": j["acerto_no_teste"][m]} for m, n in NOMES_JOGO], "noTeste": j["no_teste"]}
    pontos = "".join("<i></i>" for _ in arquivos)
    linhas = [[t(n), t("{a} de {b}", a=sum((x["modelos"][i] >= 0.5) == bool(x["ransomware"]) for x in arquivos), b=len(arquivos)), f'{num(j["acerto_no_teste"][m], 1)}%']
              for i, (m, n) in enumerate(NOMES_JOGO)]
    return f'''<div class="painel jogo so-js" data-painel="jogo" tabindex="-1">
<div class="jogo-topo"><p class="etapa-nome" data-l="rodada" aria-live="polite"></p><div class="jogo-pontos" data-l="pontos" aria-hidden="true">{pontos}</div></div>
<div data-l="mesa">
<div class="jogo-corpo"><div><p class="passo-titulo">{t("Os 1.024 bytes, uma cor para cada valor")}</p><canvas class="jogo-imagem" width="32" height="32" data-l="imagem" aria-hidden="true"></canvas>
<p class="jogo-hex" data-l="hex"></p></div>
<div><p class="passo-titulo" data-l="campos-titulo"></p><dl class="jogo-campos" data-l="campos"></dl></div></div>
<p class="passo-texto" data-l="texto" aria-live="polite"></p>
<div class="jogo-acoes" data-l="palpites"><button type="button" data-palpite="1">Ransomware</button><button type="button" data-palpite="0">{t("Programa legítimo")}</button></div>
<div data-l="resposta" hidden><div class="jogo-modelos" data-l="modelos"></div><div class="jogo-acoes"><button type="button" data-l="proximo"></button></div></div>
</div>
<div data-l="fim" hidden></div>
{pacote_json(pacote)}
</div>
<div class="sem-js"><p>{t("O jogo precisa de JavaScript. Este é o placar dos modelos nos dez arquivos e no teste inteiro.")}</p>
{tabela([t("Modelo"), t("Nos dez arquivos"), t("Nos {n} do teste", n=j["no_teste"])], linhas, t("Placar dos modelos"), True)}</div>'''


# --------------------------------------------------------------------------------------------------------------- páginas
PAINEIS = {"regua": painel_regua, "ataque": painel_ataque, "antivirus": painel_antivirus, "jogo": painel_jogo}
def cabeca(indice=False):
    """Estilos e scripts da página, os mesmos arquivos nas duas línguas."""
    raiz = "../" if idioma.atual == "pt" else "../../"
    estilos = ["modelos/modelos.css"] + (["modelos/miniaturas.css"] if indice else []) + ["explore/explore.css"]
    h = "".join(f'<link rel="stylesheet" href="{raiz}{e}">\n' for e in estilos)
    return h if indice else (h + f'<script>document.documentElement.classList.add("js")</script>\n{idioma.script_textos()}'
                             f'<script src="{raiz}explore/viagem.js" defer></script>\n<script src="{raiz}explore/explore.js" defer></script>\n')


def abertura(meta, volta=True):
    rotulo = '<a href="index.html">Explore</a>' if volta else "Explore"
    return (f'<div class="abertura modelo-abertura"><p class="rotulo">{rotulo}</p><h1>{meta["titulo"]}</h1>'
            f'<p class="subtitulo">{meta["subtitulo"]}</p></div>')


def vizinhas(g, slug):
    i, h = PAGINAS.index(slug), ""
    for j, classe, rotulo in [(i - 1, "antes", t("Anterior")), (i + 1, "depois", t("Próxima"))]:
        if 0 <= j < len(PAGINAS):
            h += f'<a class="{classe}" href="{idioma.slug(PAGINAS[j])}.html"><small>{rotulo}</small>{g.ler(idioma.fonte(f"explore/{PAGINAS[j]}.md"))[0]["titulo"]}</a>'
    return f'<nav class="vizinhas" aria-label="{t("Outras páginas")}">{h}</nav>'


def pagina(g, slug, base):
    meta, texto = g.ler(idioma.fonte(f"explore/{slug}.md"))
    if slug == "viagem":
        corpo = medias(pagina_viagem(g, meta, texto, base), base)
    else:
        corpo = g.markdown(texto)
        assert "<p>{{painel}}</p>" in corpo, f"{slug}.md: falta {{{{painel}}}}"
        corpo = corpo.replace("<p>{{painel}}</p>", PAINEIS[slug](g, meta, base))
    assert "{{" not in corpo, f"{slug}: sobrou um marcador"
    return g.documento(f"{abertura(meta)}\n{corpo}\n{vizinhas(g, slug)}", meta["titulo"], idioma.arquivo("explore", slug), idioma.atual,
                       descricao=html.escape(f'{meta["subtitulo"]} {t("Parte interativa do TCC sobre detecção estática de ransomwares.")}'),
                       plotly=False, cabeca=cabeca())


# Desenhos dos cartões, no estilo das miniaturas dos modelos e sem dados reais
def _q(x, y, classe, w=9, h=9):
    return f'<rect class="{classe}" x="{x}" y="{y}" width="{w}" height="{h}" rx="1.5"/>'


def desenho(slug):
    if slug == "viagem":
        d = "".join(_q(16 + 11 * (i % 6), 28 + 11 * (i // 6), "a" if i in (9, 20, 27) else "b") for i in range(36))
        d += '<path class="xt" d="M98 60h36m-7-6 7 6-7 6"/>' + "".join(_q(152, 30 + 24 * i, "a") + _q(168, 32 + 24 * i, "f", 54, 5) for i in range(3))
    elif slug == "regua":
        d = '<path class="x" d="M20 22h200"/><circle class="t" cx="150" cy="22" r="7"/>'
        d += "".join(_q(20, 44 + 17 * i, c, w) for i, (c, w) in enumerate([("a", 168), ("f", 142), ("a", 118), ("f", 84)]))
    elif slug == "ataque":
        d = "".join(_q(20 + 13 * i, 40, "r" if i not in (4, 5, 9, 10) else "l", 11, 16) for i in range(15))
        d += '<path class="xt" d="M84 84v-18m-5 6 5-6 5 6M149 84v-18m-5 6 5-6 5 6"/>' + _q(66, 88, "l", 38, 10) + _q(130, 88, "l", 38, 10)
    elif slug == "antivirus":
        d = "".join(_q(38 + 11 * (i % 15), 16 + 11 * (i // 15), "r" if i == 52 else "t" if i in (7, 23, 31, 44, 68, 76, 85, 97, 109) else "b") for i in range(120))
    else:
        d = "".join(_q(20 + 11 * (i % 7), 22 + 11 * (i // 7), ("b", "f", "a")[(i * i + i // 3) % 3]) for i in range(49))
        d += ('<rect class="r" x="122" y="34" width="98" height="22" rx="11"/><rect class="l" x="122" y="66" width="98" height="22" rx="11"/>'
              '<path class="xt" d="M165 45h12M165 77h12"/>')
    return f'<svg class="mini" viewBox="0 0 240 120" aria-hidden="true" focusable="false">{d}</svg>'


def indice(g):
    meta, texto = g.ler(idioma.fonte("explore/_indice.md"))
    cartoes = ""
    for slug in PAGINAS:
        m, _ = g.ler(idioma.fonte(f"explore/{slug}.md"))
        cartoes += (f'<a class="cartao" href="{idioma.slug(slug)}.html"><span class="mini-quadro">{desenho(slug)}</span><h2>{m["titulo"]}</h2>'
                    f'<p>{m["chamada"]}</p></a>')
    miolo = f'{abertura(meta, False)}<div class="cartoes explore-cartoes">{cartoes}</div><div class="galeria-nota">{g.markdown(texto)}</div>'
    return g.documento(miolo, meta["titulo_aba"], idioma.arquivo("explore", "index"), idioma.atual, descricao=html.escape(meta["descricao"]),
                       plotly=False, cabeca=cabeca(indice=True))


def convites(g, h):
    """Na versão curta, troca {{explore:slug}} pelo link para a página, e {{explore}} pelo link para todas."""
    def um(m):
        meta, _ = g.ler(idioma.fonte(f"explore/{m[1]}.md"))
        return (f'<p class="convite"><a href="explore/{idioma.slug(m[1])}.html"><span><strong>{meta["titulo"]}</strong> {meta["convite"]}</span>'
                '<span class="seta" aria-hidden="true">→</span></a></p>')
    return re.sub(r"<p>\{\{explore:(\w+)\}\}</p>", um, h)


def gerar_explore(g):
    base = dados.carregar()
    saida = (g.DOCS / idioma.arquivo("explore", "index")).parent
    saida.mkdir(exist_ok=True, parents=True)
    if idioma.atual == "pt":
        for arquivo in ("explore.css", "viagem.js", "explore.js"):
            shutil.copy(g.SITE / arquivo, saida / arquivo)
    (saida / "index.html").write_text(indice(g), encoding="utf-8")
    for slug in PAGINAS:
        (saida / f"{idioma.slug(slug)}.html").write_text(pagina(g, slug, base), encoding="utf-8")
    print(f"{saida.relative_to(g.RAIZ).as_posix()}/: índice e {len(PAGINAS)} páginas")
