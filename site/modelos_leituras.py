"""Os três passo a passo com dados reais: a rede recorrente, a CNN pequena e o Random Forest com campos.

Os números vêm de experimento/results/analises/site_modelos/ (leituras.json, leitura_cnn.json e leitura_floresta.json) e o
comportamento está em site/modelos.js.
"""
import html
import json
import re

import modelos_dados as dados
from idioma import t

num = dados.num


def campos(linha, n):
    partes = [p.strip() for p in linha.split("|")]
    if len(partes) != n:
        raise SystemExit(f"Esperava {n} campos separados por '|': {linha}")
    return partes


def lista(texto):
    return [x.strip() for x in texto.split(",")] if isinstance(texto, str) else []


def json_seguro(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def grupo_de_botoes(nome, rotulo, opcoes, atual):
    """Botões de escolha única. opcoes: [(valor, texto)]."""
    b = "".join(f'<button type="button" data-valor="{v}" aria-pressed="{"true" if v == atual else "false"}">{t}</button>'
                for v, t in opcoes)
    return f'<div class="escolha" role="group" aria-label="{rotulo}" data-escolha="{nome}">{b}</div>'


def segmentos(regiao):
    """Transforma a sequência de 1.024 regiões em [(região, início, fim)]."""
    return [(int(m.group(1)), m.start(), m.end()) for m in re.finditer(r"(\d)\1*", regiao)]


def topo():
    arquivo = grupo_de_botoes("arquivo", t("Arquivo lido"), [("ransomware", "Ransomware"), ("legitimo", t("Programa legítimo"))], "ransomware")
    return f'<div class="painel-topo">{arquivo}<p class="leitura-situacao" data-l="situacao"></p></div>'


def tocador(unidade, total, rotulo):
    """Botões e barra de posição. unidade: o que cada passo representa ("bloco", "etapa", "árvore")."""
    um = "Uma" if unidade.endswith(("a", "e")) else "Um"
    botoes = "".join(
        f'<button type="button" class="pl-botao{extra}" data-acao="{acao}" aria-label="{nome}" title="{nome}">'
        f'<svg viewBox="0 0 24 24" aria-hidden="true">{icone}</svg></button>' for acao, nome, icone, extra in [
            ("inicio", t("Voltar ao começo"), '<path d="M6 5h2.5v14H6zM19 5v14L9.5 12z"/>', ""),
            ("antes", t(f"{um} {unidade} para trás"), '<path d="M16 5v14L6 12z"/>', ""),
            ("tocar", t("Tocar"), '<path class="i-tocar" d="M7 4.5v15L20 12z"/><path class="i-pausar" d="M6.5 5h4v14h-4zM13.5 5h4v14h-4z"/>', " principal"),
            ("depois", t(f"{um} {unidade} para frente"), '<path d="M8 5v14l10-7z"/>', "")])
    return f'<div class="player">{botoes}<input type="range" min="0" max="{total}" value="0" step="1" aria-label="{t(rotulo)}"></div>'


def sem_js(frase):
    return f'<p class="sem-js">{t("A animação precisa de JavaScript. Ao fim, {frase}.", frase=frase)}</p>'


def pacote_json(pacote):
    return f'<script type="application/json">{json_seguro(pacote)}</script>'


def conferir_regioes(lidos, c):
    if lidos["regioes"] != c["regioes_pt"]:
        raise SystemExit("As regiões de _comum.md não são as de leituras.json.")
    return [{"nome": n, "curto": s, "texto": t} for n, s, t in c["regioes"]]


def recorrente(meta, c):
    lidos, modelos = dados.leituras(), lista(meta["leitura"])
    pacote = {"arquivos": {k: {"bytes": a["bytes"], "segmentos": segmentos(a["regiao"])} for k, a in lidos["arquivos"].items()},
              "modelos": {m: {k: v for k, v in lidos["modelos"][m].items() if k in lidos["arquivos"]} for m in modelos},
              "regioes": conferir_regioes(lidos, c), "nomes": {m: dados.nome(m) for m in modelos}}
    final = "; ".join(
        t("a {modelo} dá {r}% de probabilidade de ser ransomware ao ransomware e {l}% ao programa legítimo", modelo=dados.nome(m),
          **{k[0]: num(100 * lidos["modelos"][m][k]["probabilidade"][-1], 1) for k in ("ransomware", "legitimo")})
        for m in modelos)
    return f'''<div class="painel leitura so-js" data-painel="leitura">
{topo()}
<div class="passo">
<div class="passo-parte"><p class="passo-titulo" data-l="bloco"></p><div class="bytes" data-l="bytes" aria-hidden="true"></div></div>
<div class="passo-parte"><p class="passo-titulo">{t("Memória: 64 números")}</p><div class="memoria" data-l="memoria" aria-hidden="true"></div></div>
<div class="passo-parte"><p class="passo-titulo">{t("Voto do bloco")}</p><p class="voto" data-l="voto"></p><p class="voto-classe" data-l="voto-classe"></p></div>
</div>
<p class="passo-texto" data-l="texto"></p>
<div class="linha-tempo" data-l="tempo">
<div class="regioes" data-l="regioes" aria-hidden="true"></div>
<p class="eixo-nome">{t("Voto de cada bloco")}</p>
<div class="votos" data-l="votos" aria-hidden="true"></div>
<p class="eixo-nome">{t("Probabilidade de ransomware até aqui")}</p>
<div class="curva" data-l="curva" aria-hidden="true"><svg viewBox="0 0 64 100" preserveAspectRatio="none"><path class="curva-sombra"/><path class="curva-linha"/></svg>
<span class="curva-meio"></span><span class="curva-rotulo cima">ransomware</span><span class="curva-rotulo baixo">{t("legítimo")}</span><span class="curva-ponto" data-l="ponto"></span><span class="curva-valor" data-l="valor"></span></div>
<span class="cursor" data-l="cursor" aria-hidden="true"></span>
</div>
{tocador("bloco", 64, "Bloco da leitura")}
{pacote_json(pacote)}
</div>
{sem_js(final)}'''


def cnn(meta, c):
    lidos, rede = dados.leituras(), dados.leitura("cnn")
    etapas = [campos(e, 3) for e in meta["etapas"]]
    if len(etapas) != 6:
        raise SystemExit(f"cnn.md: esperava 6 etapas, há {len(etapas)}.")
    pacote = {"cores": rede["cores"], "regioes": [r[1] for r in c["regioes"]],
              "etapas": [{"nome": n, "titulo": t, "texto": x} for n, t, x in etapas],
              "arquivos": {k: {**rede["arquivos"][k], "bytes": a["bytes"], "segmentos": segmentos(a["regiao"])}
                           for k, a in lidos["arquivos"].items()}}
    r, l = (100 * rede["arquivos"][k]["probabilidade"] for k in ("ransomware", "legitimo"))
    return f'''<div class="painel leitura so-js" data-painel="cnn">
{topo()}
<div class="cnn">
<div><p class="passo-titulo">{t("O arquivo")}<span class="so-largo">{t(": 32 linhas de 32 bytes")}</span></p>
<div class="cnn-lado"><div class="cnn-regioes" data-l="regioes" aria-hidden="true"></div>
<div class="cnn-quadro" data-l="quadro"><canvas width="32" height="32" data-l="imagem" aria-hidden="true"></canvas><div class="cnn-votos" data-l="votos" aria-hidden="true"></div><span class="cnn-janela" data-l="janela" aria-hidden="true"></span></div></div></div>
<div><p class="passo-titulo" data-l="titulo"></p><div class="cnn-mapas" data-l="mapas" aria-hidden="true"></div></div>
</div>
<p class="passo-texto" data-l="texto"></p>
{tocador("etapa", 5, "Etapa da CNN")}
{pacote_json(pacote)}
</div>
{sem_js(t("a {modelo} dá {r}% de probabilidade de ser ransomware ao ransomware e {l}% ao programa legítimo", modelo=t("CNN pequena"), r=num(r, 1), l=num(l, 2)))}'''


def floresta(meta, c):
    floresta = dados.leitura("floresta")
    nomes = {i: (n, t) for i, n, t in (campos(x, 3) for x in meta["campos"])}
    if set(nomes) != set(floresta["campos"]):
        raise SystemExit(f"random-forest.md: campos que não batem: {set(nomes) ^ set(floresta['campos'])}")
    pacote = {"campos": [{"nome": nomes[i][0], "tipo": nomes[i][1]} for i in floresta["campos"]], "arquivos": floresta["arquivos"]}
    votos = {k: sum(a[0] >= 0.5 for a in v["arvores"]) for k, v in floresta["arquivos"].items()}
    return f'''<div class="painel leitura so-js" data-painel="floresta">
{topo()}
<div class="floresta">
<div class="perguntas"><p class="passo-titulo" data-l="titulo"></p><div data-l="perguntas"></div><button type="button" class="voltar-campos" data-l="voltar">{t("Ver os campos mais consultados")}</button></div>
<div><p class="passo-titulo">{t("Voto de cada árvore")}</p><div class="arvores" data-l="arvores" aria-hidden="true"></div>
<p class="contagem"><strong data-l="sim"></strong> <span>ransomware</span></p><p class="contagem legitimo"><strong data-l="nao"></strong> <span>{t("programa legítimo")}</span></p></div>
</div>
<p class="passo-texto" data-l="texto"></p>
{tocador("árvore", 500, "Número de árvores que já votaram")}
{pacote_json(pacote)}
</div>
{sem_js(t("{r} das 500 árvores votam ransomware para o ransomware, e {l} para o programa legítimo", r=votos["ransomware"], l=votos["legitimo"]))}'''


def bloco_leitura(meta, c):
    modelos = lista(meta["leitura"])
    if modelos == ["CNN_PEQUENA"]:
        return cnn(meta, c)
    if modelos == ["RANDOM_FOREST"]:
        return floresta(meta, c)
    return recorrente(meta, c)
