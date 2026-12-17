"""Ilustrações da página, em HTML e CSS (tema escuro, texto selecionável, se adaptam à largura da tela).

- pipeline: o caminho de um arquivo pela rede recorrente, com o tamanho dos dados depois de cada etapa;
- alinhamento: dois arquivos hipotéticos, com o cabeçalho PE em 128 e em 240 (valores comuns no dataset), antes e
  depois do alinhamento pela assinatura PE. É um esquema, sem dados de arquivos reais.

São as mesmas figuras de experimento/analises/figura_pipeline.py e figura_alinhamento.py (feitas em matplotlib para o
notebook e o README), redesenhadas para a página.
"""

ETAPAS = [
    ("1.024 bytes", "valores de 0 a 255", "1.024"),
    ("Embedding", "256 → 8", "1.024 × 8"),
    ("Blocos de 16 bytes", "", "64 passos × 128"),
    ("Camada recorrente", "RNN, LSTM ou GRU", "64 passos × 64"),
    ("Média dos 64 passos", "", "64"),
    ("Camada linear e sigmoide", "", "probabilidade de ransomware"),
]
RECORRENTE = 3


def pipeline():
    itens = []
    for i, (titulo, detalhe, dimensao) in enumerate(ETAPAS):
        classe = "pl-etapa pl-realce" if i == RECORRENTE else "pl-etapa"
        detalhe = f'<span class="pl-detalhe">{detalhe}</span>' if detalhe else ""
        itens.append(f'<li class="{classe}"><div class="pl-caixa"><strong>{titulo}</strong>{detalhe}</div>'
                     f'<span class="pl-dim">{dimensao}</span></li>')
    return ('<figure class="ilus pipeline" aria-label="Caminho de um arquivo pela rede recorrente, com o tamanho dos '
            'dados depois de cada etapa"><ol class="pl">' + "".join(itens) + '</ol>'
            '<figcaption>Embaixo de cada etapa (no celular, ao lado), o tamanho dos dados depois dela.</figcaption>'
            '</figure>')


# ------------------------------------------------------------------------------------------------- alinhamento
JANELA, DOS, PE, CAMPO = 1024, 512, 768, 40      # CAMPO: ponto de entrada, 40 bytes depois da assinatura PE
ARQUIVOS = [("Arquivo A", 128), ("Arquivo B", 240)]
ESCALA = DOS + PE                                # as duas partes usam a mesma régua, de 0 a 1.280


def _p(v):
    return f"{100 * v / ESCALA:.4g}%"


def _seg(classe, inicio, largura, longo="", curto=""):
    texto = ""
    if longo:
        texto = (f'<span class="longo">{longo}</span><span class="curto">{curto or longo}</span>' if curto != longo
                 else longo)
    return f'<span class="al-seg {classe}" style="left:{_p(inicio)};width:{_p(largura)}">{texto}</span>'


def _f(v):
    return f"{v / ESCALA:.5g}"


def _campo(x):
    return f'<span class="al-campo" style="left:{_p(x)}"></span>'


def _regua(marcas):
    return '<div class="al-regua">' + "".join(
        f'<span style="left:{_p(m)}">{m:,}</span>'.replace(",", ".") for m in marcas) + "</div>"


def alinhamento():
    cru, alinhado = [], []
    for nome, pe in ARQUIVOS:
        perdidos = JANELA - pe - PE
        cabeca = f'<div class="al-nome">{nome}<small>PE em {pe}</small></div>'
        cru.append(
            f'<div class="al-linha">{cabeca}<div class="al-barra">'
            + _seg("dos", 0, pe, "DOS")
            + _seg("pe", pe, PE, "768 bytes a partir da assinatura PE", "PE + 768 bytes")
            + _seg("descartado", pe + PE, perdidos)
            + _campo(pe + CAMPO)
            + f'<span class="al-nota" style="left:{_p(JANELA)}">{perdidos} bytes<br>descartados</span>'
            + f'</div><div class="al-pos" style="--f:{_f(pe + CAMPO)}">ponto de entrada na posição {pe + CAMPO}</div>'
            + "</div>")
        alinhado.append(
            f'<div class="al-linha">{cabeca}<div class="al-barra">'
            + _seg("dos", 0, pe, "DOS")
            + _seg("zeros", pe, DOS - pe, f"{DOS - pe} zeros")
            + _seg("pe", DOS, PE, "768 bytes a partir da assinatura PE", "PE + 768 bytes")
            + _campo(DOS + CAMPO)
            + "</div></div>")
    return (
        '<figure class="ilus alinhamento" aria-label="Dois arquivos com o cabeçalho PE em posições diferentes: nos '
        'bytes crus, o mesmo campo cai em posições diferentes; alinhados, na mesma.">'
        '<div class="al-painel"><p class="al-titulo"><span>a</span> Bytes crus: 1.024 posições</p>'
        + _regua([0, JANELA]) + "".join(cru) + "</div>"
        '<div class="al-painel"><p class="al-titulo"><span>b</span> Bytes alinhados: 1.280 posições</p>'
        + _regua([0, DOS, ESCALA])
        + f'<div class="al-corpo">{"".join(alinhado)}<span class="al-guia" style="--f:{_f(DOS + CAMPO)}"></span></div>'
        + f'<div class="al-pos unica" style="--f:{_f(DOS + CAMPO)}">ponto de entrada na posição {DOS + CAMPO} nos dois '
          'arquivos</div></div>'
        '<figcaption><span class="al-chave campo"></span> o mesmo campo (ponto de entrada) · '
        '<span class="al-chave descartado"></span> bytes que ficam fora da janela · '
        '<span class="al-chave zeros"></span> zeros acrescentados</figcaption></figure>')


ILUSTRACOES = {"pipeline": pipeline, "alinhamento": alinhamento}
