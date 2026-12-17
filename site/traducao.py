"""Tradução para o inglês dos textos gerados em Python (gráficos, tabelas e ilustrações da versão em inglês).

Os gráficos e as ilustrações são escritos em português; para a versão em inglês, cada texto passa por `traduzir`, que
troca as expressões de FRASES (das mais longas para as mais curtas) e o formato dos números (0,941 → 0.941;
1.024 → 1,024). Só o texto é alterado: o que está dentro de tags HTML (estilos, atributos) fica como está.
"""
import re

FRASES = {
    # nomes dos modelos
    "Random Forest (campos sem<br>origem)": "Random Forest (fields,<br>origin removed)",
    "Random Forest (campos sem origem)": "Random Forest (fields, origin removed)",
    "Random Forest (campos)": "Random Forest (fields)",
    "CNN do grupo (Xception)": "Group's CNN (Xception)",
    "Média da CNN e da RNN": "Mean of the CNN and RNN",
    "Média CNN e RNN": "Mean of CNN and RNN",
    "CNN pequena": "Small CNN",
    "Regressão logística": "Logistic regression",
    "Random Forest com os 41 campos": "Random Forest with the 41 fields",
    "Random Forest com os bytes": "Random Forest with the bytes",
    "GRU com os bytes": "GRU with the bytes",
    "RNN com os bytes": "RNN with the bytes",
    # testes e conjuntos
    "Outras fontes (fora do treino)": "Other sources (not in training)",
    "Conjunto de 2024 (fora do treino)": "2024 dataset (not in training)",
    "Famílias<br>nunca vistas": "Unseen<br>families",
    "Mesma<br>coleta": "Same<br>collection",
    "Conjunto<br>de 2024": "2024<br>dataset",
    "Famílias nunca vistas": "Unseen families",
    "Mesma coleta": "Same collection",
    "Conjunto de 2024": "2024 dataset",
    "Outras fontes": "Other sources",
    "Só o dataset original": "Original dataset only",
    "Com o RanDS também": "With RanDS as well",
    # ataques
    "Copiando os campos de 1 programa": "Copying the fields of 1 program",
    "Melhor de 20 tentativas": "Best of 20 attempts",
    "Sem ataque": "No attack",
    " dos ransomwares detectados": " of ransomware detected",
    # eixos, legendas e passagens do mouse
    "Acurácia balanceada (cada ponto claro é uma divisão; o maior é a média)":
        "Balanced accuracy (each light dot is one split; the large dot is the mean)",
    "Ransomwares detectados no teste da mesma coleta (média de 20 divisões)":
        "Ransomware detected in the same-collection test (mean of 20 splits)",
    "Ransomwares detectados no teste da mesma coleta": "Ransomware detected, same-collection test",
    "Acurácia balanceada (média de 20 rodadas)": "Balanced accuracy (mean of 20 runs)",
    "Modelos que tratam os bytes como tabela": "Models that treat the bytes as a table",
    "Redes recorrentes": "Recurrent networks",
    "Acurácia balanceada": "Balanced accuracy",
    "Arquivos no treino": "Files in training",
    " mil": "k",
    "média de ": "mean of ",
    " divisões": " splits",
    "divisão ": "split ",
    " rodadas": " runs",
    # tabelas
    "Modelo (mesmos bytes)": "Model (same bytes)",
    "Ransomwares detectados": "Ransomware detected",
    "Legítimos aceitos": "Legitimate accepted",
    "ransomware detectado": "ransomware detected",
    "legítimo acusado por engano": "legitimate wrongly flagged",
    "Modelo": "Model",
    # descrições para leitores de tela
    "Acurácia balanceada de cinco modelos sobre os mesmos bytes, em 20 divisões: as faixas se sobrepõem.":
        "Balanced accuracy of five models on the same bytes, over 20 splits: the ranges overlap.",
    "Do teste mais fácil ao mais difícil, o Random Forest com campos perde pouco; os modelos sobre bytes perdem mais.":
        "From the easiest to the hardest test, the Random Forest on fields loses little; the models on bytes lose more.",
    "Todos os modelos perdem desempenho no RanDS e nas outras fontes em relação à mesma coleta.":
        "All models lose performance on RanDS and on the other sources compared with the same collection.",
    "Copiar campos ignorados pelo Windows derruba a detecção; a GRU vai de 94% a 17% no pior ataque.":
        "Copying fields that Windows ignores brings detection down; the GRU goes from 94% to 17% in the worst attack.",
    # ilustração: caminho pela rede
    "Caminho de um arquivo pela rede recorrente, com o tamanho dos dados depois de cada etapa":
        "Path of a file through the recurrent network, with the size of the data after each step",
    "Embaixo de cada etapa (no celular, ao lado), o tamanho dos dados depois dela.":
        "Below each step (beside it on a phone), the size of the data after it.",
    "valores de 0 a 255": "values from 0 to 255",
    "Blocos de 16 bytes": "Blocks of 16 bytes",
    "Camada recorrente": "Recurrent layer",
    "RNN, LSTM ou GRU": "RNN, LSTM or GRU",
    "Média dos 64 passos": "Mean of the 64 steps",
    "Camada linear e sigmoide": "Linear layer and sigmoid",
    " passos ×": " steps ×",
    "probabilidade de ransomware": "ransomware probability",
    # ilustração: alinhamento
    "Dois arquivos com o cabeçalho PE em posições diferentes: nos bytes crus, o mesmo campo cai em posições diferentes; "
    "alinhados, na mesma.":
        "Two files with the PE header at different positions: in the raw bytes, the same field lands at different "
        "positions; aligned, at the same one.",
    "768 bytes a partir da assinatura PE": "768 bytes from the PE signature",
    "o mesmo campo (ponto de entrada)": "the same field (entry point)",
    "bytes que ficam fora da janela": "bytes that fall outside the window",
    "zeros acrescentados": "added zeros",
    "ponto de entrada na posição ": "entry point at position ",
    " nos dois arquivos": " in both files",
    "Bytes crus: ": "Raw bytes: ",
    "Bytes alinhados: ": "Aligned bytes: ",
    " posições": " positions",
    "descartados": "discarded",
    "Arquivo ": "File ",
    "PE em ": "PE at ",
    # blocos da página
    "Ver a tabela com os números": "Show the table with the numbers",
}
_ORDEM = sorted(FRASES, key=len, reverse=True)
_PADRAO = re.compile("|".join(re.escape(f) for f in _ORDEM))


def _texto(t):
    t = _PADRAO.sub(lambda m: FRASES[m.group(0)], t)
    # números: troca vírgula decimal e ponto de milhar
    return re.sub(r"(?<=\d)[.,](?=\d)", lambda m: "," if m.group(0) == "." else ".", t)


_COM_TAG = {f: v for f, v in FRASES.items() if "<" in f}


def _tag(tag):
    """Dentro de uma tag, só os atributos de texto (aria-label, title) são traduzidos."""
    return re.sub(r'((?:aria-label|title)=")([^"]*)(")', lambda m: m.group(1) + _texto(m.group(2)) + m.group(3), tag)


def traduzir(texto):
    """Traduz o texto, preservando o que está dentro de tags HTML (estilos, classes)."""
    for frase, traducao in _COM_TAG.items():     # expressões quebradas por <br>
        texto = texto.replace(frase, traducao)
    partes = re.split(r"(<[^>]*>)", texto)
    return "".join(_tag(p) if p.startswith("<") else _texto(p) for p in partes)


def traduzir_figura(obj, chave=None):
    """Percorre a figura do Plotly e traduz os textos; troca os separadores numéricos."""
    if chave == "separators":
        return ".,"
    if isinstance(obj, dict):
        return {k: traduzir_figura(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [traduzir_figura(v, chave) for v in obj]
    if isinstance(obj, str) and not obj.startswith(("#", "rgb")) and chave not in ("family", "tickformat", "type"):
        return traduzir(obj)
    return obj


def sobras(obj, caminho=""):
    """Textos que parecem ter ficado em português (para conferir a tradução)."""
    achados = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            achados += sobras(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            achados += sobras(v, f"{caminho}[{i}]")
    elif isinstance(obj, str) and re.search(r"[áàâãéêíóôõúç]|\b(de|do|da|dos|das|com|em|no|na|sem|e|ou)\b", obj):
        achados.append((caminho, obj))
    return achados
