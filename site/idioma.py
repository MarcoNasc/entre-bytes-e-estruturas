"""As duas línguas das páginas dos modelos e das interativas: textos curtos, formato dos números e caminhos.

`atual` é a língua da página sendo montada (gerar.py troca). Os textos longos ficam em conteudo/ e conteudo/en/; os curtos, escritos
em português no Python e nos scripts, passam por `t(...)` e `T(...)` e têm a tradução em TEXTOS. Uma frase sem tradução interrompe a
geração. Os gráficos e as tabelas das versões curta e completa usam outro caminho, o de traducao.py.
"""
import functools
import json
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent
atual = "pt"

# Pastas e nomes dos arquivos em inglês. Quem não está aqui tem o mesmo nome nas duas línguas.
COMPLETA = {"pt": "completo.html", "en": "en/full.html"}
PASTAS = {"modelos": "models", "explore": "explore"}
NOMES_EN = {"cnn-recorrentes": "cnn-recurrent", "vizinhos": "nearest-neighbors", "regressao-logistica": "logistic-regression",
            "fundacao": "foundation-models", "viagem": "journey", "regua": "difficulty", "ataque": "attack", "jogo": "quiz"}

IGUAIS = {"RNN", "LSTM", "GRU", "BiLSTM", "BiGRU", "IRNN", "Transformer", "Random Forest", "XGBoost", "HistGradientBoosting", "MLP",
          "TabPFN", "TabICL", "RanDS", "MarauderMap + Goodware"}

TEXTOS = {
    # modelos, entradas e testes
    "CNN do grupo": "Group's CNN",
    "CNN pequena": "Small CNN",
    "CNN pequena 1D": "Small 1D CNN",
    "Convoluções + RNN": "Convolutions + RNN",
    "Convoluções + LSTM": "Convolutions + LSTM",
    "Convoluções + GRU": "Convolutions + GRU",
    "Média CNN e RNN": "Mean of CNN and RNN",
    "Média CNN e LSTM": "Mean of CNN and LSTM",
    "Média CNN e GRU": "Mean of CNN and GRU",
    "1 vizinho": "1 neighbor",
    "5 vizinhos": "5 neighbors",
    "Regressão logística": "Logistic regression",
    "Bytes crus": "Raw bytes",
    "Bytes alinhados": "Aligned bytes",
    "41 campos": "41 fields",
    "Campos em sequência": "Fields as a sequence",
    "Mesma coleta": "Same collection",
    "Famílias nunca vistas": "Unseen families",
    "Conjunto de 2024": "2024 dataset",
    "GRU, bytes crus": "GRU, raw bytes",
    "RNN, bytes crus": "RNN, raw bytes",
    "Random Forest, bytes crus": "Random Forest, raw bytes",
    "Random Forest, 41 campos": "Random Forest, 41 fields",
    "CNN pequena, bytes crus": "Small CNN, raw bytes",
    "HistGradientBoosting, bytes crus": "HistGradientBoosting, raw bytes",
    "XGBoost, bytes crus": "XGBoost, raw bytes",
    "XGBoost, 41 campos": "XGBoost, 41 fields",
    "Random Forest, bytes alinhados": "Random Forest, aligned bytes",
    "XGBoost, bytes alinhados": "XGBoost, aligned bytes",
    "RNN, bytes alinhados": "RNN, aligned bytes",
    "GRU, bytes alinhados": "GRU, aligned bytes",
    "MLP, 41 campos": "MLP, 41 fields",
    "MLP, bytes crus": "MLP, raw bytes",
    "MLP, bytes alinhados": "MLP, aligned bytes",
    # palavras comuns
    "Programa legítimo": "Legitimate program",
    "programa legítimo": "legitimate program",
    "legítimo": "legitimate",
    "sim": "yes",
    "não": "no",
    "Modelo": "Model",
    "Modelos": "Models",
    "Entrada": "Input",
    "Entrada do modelo": "Model input",
    "Modelo e entrada": "Model and input",
    "Anterior": "Previous",
    "Próximo": "Next",
    "Próxima": "Next",
    "Outros modelos": "Other models",
    "Outras páginas": "Other pages",
    "1.023": "1,023",
    # leitura passo a passo
    "Arquivo lido": "File being read",
    "Voltar ao começo": "Back to the start",
    "Tocar": "Play",
    "Pausar": "Pause", "Continuar": "Continue", "Repetir": "Replay",
    "Tocar de novo": "Play again",
    "Um bloco para trás": "One block back",
    "Um bloco para frente": "One block forward",
    "Uma etapa para trás": "One step back",
    "Uma etapa para frente": "One step forward",
    "Uma árvore para trás": "One tree back",
    "Uma árvore para frente": "One tree forward",
    "Bloco da leitura": "Block being read",
    "Etapa da CNN": "CNN step",
    "Número de árvores que já votaram": "Number of trees that have voted",
    "A animação precisa de JavaScript. Ao fim, {frase}.": "The animation needs JavaScript. At the end, {frase}.",
    "a {modelo} dá {r}% de probabilidade de ser ransomware ao ransomware e {l}% ao programa legítimo":
        "the {modelo} gives the ransomware a {r}% probability of being ransomware, and the legitimate program {l}%",
    "{r} das 500 árvores votam ransomware para o ransomware, e {l} para o programa legítimo":
        "{r} of the 500 trees vote ransomware for the ransomware, and {l} for the legitimate program",
    "Memória: 64 números": "Memory: 64 numbers",
    "Voto do bloco": "Vote of the block",
    "Voto de cada bloco": "Vote of each block",
    "Probabilidade de ransomware até aqui": "Ransomware probability so far",
    "O arquivo": "The file",
    ": 32 linhas de 32 bytes": ": 32 rows of 32 bytes",
    "Ver os campos mais consultados": "Show the most used fields",
    "Voto de cada árvore": "Vote of each tree",
    "Decisão: ransomware.": "Decision: ransomware.",
    "Decisão: programa legítimo.": "Decision: legitimate program.",
    "{0} termina com {1}% de probabilidade de ser ransomware{2}.": "{0} ends at a {1}% probability of ransomware{2}.",
    "A {0}": "The {0}",
    " e mudou de lado pela última vez no bloco {0}": " and last switched sides at block {0}",
    "Acertou.": "Correct.",
    "Errou.": "Wrong.",
    "Nada lido ainda": "Nothing read yet",
    "Leitura completa": "Reading complete",
    "Lendo o bloco {0} de 64": "Reading block {0} of 64",
    "Bytes {0} a {1}": "Bytes {0} to {1}",
    "Bloco de 16 bytes": "Block of 16 bytes",
    "sem voto": "no vote",
    "A rede ainda não leu nada. Toque para ver a leitura, bloco a bloco.": "The network has not read anything yet. Press play to watch it read, block by block.",
    "Bloco {0} de 64, {1}, voto {2}, probabilidade de ransomware {3}": "Block {0} of 64, {1}, vote {2}, ransomware probability {3}",
    "Média dos 64 votos": "Mean of the 64 votes",
    "Probabilidade de ransomware": "Ransomware probability",
    "Etapa {0} de {1}: {2}": "Step {0} of {1}: {2}",
    "A CNN pequena": "The small CNN",
    "Linhas {0} a {1}, colunas {2} a {3} · voto {4}": "Rows {0} to {1}, columns {2} to {3} · vote {4}",
    "As perguntas da árvore {0}": "The questions of tree {0}",
    "Tem {0}?": "Has {0}?",
    "{0} até {1}?": "{0} up to {1}?",
    "Voto: ransomware": "Vote: ransomware",
    "Voto: programa legítimo": "Vote: legitimate program",
    "Campos mais consultados: em quantas árvores": "Most used fields: in how many trees",
    "Nenhuma árvore votou": "No tree has voted",
    "Votação completa": "Voting complete",
    "Árvore {0} de 500": "Tree {0} of 500",
    "As perguntas de cada árvore": "The questions of each tree",
    "O Random Forest": "The Random Forest",
    "Toque num quadrado para ver as perguntas daquela árvore.": "Tap a square to see that tree's questions.",
    "Nenhuma árvore votou ainda. Toque para ver as perguntas e os votos.": "No tree has voted yet. Press play to see the questions and the votes.",
    "Cada árvore foi treinada com uma amostra diferente dos arquivos, e por isso faz outras perguntas. Pause para ver as de uma delas.":
        "Each tree was trained on a different sample of the files, so it asks different questions. Pause to see those of one tree.",
    "Cada resposta escolhe a próxima pergunta, até o voto. À direita de cada pergunta, o valor deste arquivo.":
        "Each answer picks the next question, until the vote. To the right of each question is this file's value.",
    "{0} árvores votaram: {1} ransomware, {2} programa legítimo": "{0} trees have voted: {1} ransomware, {2} legitimate program",
    # desempenho
    "Comparar com": "Compare with",
    "Nenhum": "None",
    "Ver a tabela com os números": "Show the table with the numbers",
    "Média ± desvio-padrão da acurácia balanceada: 25 rodadas em famílias nunca vistas e 20 nos outros testes. Fonte: análises {quais} do registro de decisões. Alguns modelos foram treinados em mais de uma análise, e por isso a versão curta traz médias ligeiramente diferentes na mesma coleta.":
        "Mean ± standard deviation of balanced accuracy: 25 runs for unseen families and 20 for the other tests. Source: analyses {quais} of the decision log. Some models were trained in more than one analysis, so the short version shows slightly different means for the same collection.",
    ", média de {0} rodadas": ", mean of {0} runs",
    " em uma rodada": " in one run",
    "A {0} só foi testada com esta entrada.": "This model was only tested with this input.",
    "O {0} só foi testado com esta entrada.": "This model was only tested with this input.",
    # foco
    "Bytes {a} a {b} · {regiao} · queda de {q} ponto de AUC": "Bytes {a} to {b} · {regiao} · AUC drop of {q} points",
    "de AUC": "of AUC",
    "{n} ponto": "{n} points",
    "{n} pontos": "{n} points",
    "Queda da AUC por bloco de 16 bytes. Maior queda: {pontos}, nos bytes {a} a {b}, {regiao}.":
        "AUC drop per block of 16 bytes. Largest drop: {pontos}, at bytes {a} to {b}, {regiao}.",
    "Queda da AUC, em pontos, na média de 20 divisões. A faixa abaixo das barras mostra a região mais comum em cada bloco: ela muda de um arquivo para outro.":
        "AUC drop, in points, averaged over 20 splits. The strip below the bars shows the most common region in each block; it varies from file to file.",
    # ataque
    "Modelo atacado": "Model under attack",
    "Tipo de ataque": "Type of attack",
    "de 100": "out of 100",
    "ransomwares detectados": "ransomware samples detected",
    "Ver a tabela com os modelos atacados": "Show the table with the attacked models",
    "Ransomware detectado": "Ransomware detected",
    "Teste na mesma coleta, média de {n} divisões.": "Same-collection test, mean of {n} splits.",
    # experimentos e páginas
    "Ver os dados →": "See the data →",
    "Pergunta {n}": "Question {n}",
    "Esta análise foi feita só com a {modelo}.": "This analysis covers one model only: {modelo}.",
    "Esta análise foi feita só com o {modelo}.": "This analysis covers one model only: {modelo}.",
    "Esquema de como o modelo trabalha, sem dados reais.": "Sketch of how the model works, without real data.",
    "Resultados e experimentos do TCC sobre detecção estática de ransomwares.": "Results and experiments from an undergraduate thesis on static ransomware detection.",
    "Entradas testadas": "Inputs tested",
    "Ver todos os modelos →": "See all models →",
    "Parte interativa do TCC sobre detecção estática de ransomwares.": "Interactive part of an undergraduate thesis on static ransomware detection.",
    # viagem
    "Campo": "Field",
    "nenhuma": "none",
    " (no futuro)": " (in the future)",
    "Ver os oito campos em tabela": "Show the eight fields in a table",
    "Os bytes dos dois arquivos na etapa: {0}": "The bytes of the two files at the step: {0}",
    # régua
    "Todas": "All",
    "Todos": "All",
    "Mais fácil": "Easier",
    "Mais difícil": "Harder",
    "Dificuldade do teste": "Difficulty of the test",
    "Modelos na lista": "Models in the list",
    "Principais": "Main ones",
    "sorteio": "chance",
    "acerta tudo": "all correct",
    "Ver o mapa completo: {n} combinações em 5 testes": "Show the full map: {n} combinations in 5 tests",
    "Clique num modelo para acompanhá-lo de um teste a outro.": "Click a model to follow it from one test to another.",
    "{0} de {1} no teste mais fácil.": "{0} of {1} in the easiest test.",
    "{0} de {1} no teste mais fácil e {2} em {3}.": "{0} of {1} in the easiest test and {2} in {3}.",
    "Da mesma coleta para cá, perde {0} pontos.": "It loses {0} points from the same-collection test to this one.",
    "Da mesma coleta para cá, ganha {0} pontos.": "It gains {0} points from the same-collection test to this one.",
    "Ver a página do modelo": "See the model's page",
    # laboratório do ataque
    "1. Escolha os campos que vai copiar": "1. Choose the fields to copy",
    "Copiar todos": "Copy all",
    "Desfazer": "Undo",
    "2. O cabeçalho editado": "2. The edited header",
    "3. O que cada modelo responde a este ransomware": "3. What each model says about this ransomware",
    "Cada ponto é o mesmo ransomware com os campos de um de 20 programas legítimos. À esquerda da linha, o modelo foi enganado.":
        "Each dot is the same ransomware with the fields of one of 20 legitimate programs. Left of the line, the model was fooled.",
    "0%: legítimo": "0%: legitimate",
    "4. E nos {n} ransomwares do teste": "4. And on the {n} ransomware samples in the test",
    "Sem ataque": "No attack",
    "Um programa sorteado": "One random program",
    "O melhor de 20 programas": "The best of 20 programs",
    "0% detectados": "0% detected",
    "Nenhum campo": "No field",
    "Só {campo}": "Only: {campo}",
    "Todos os campos": "All fields",
    "Campos copiados": "Fields copied",
    "Ver em tabela: detecção com um programa sorteado | com o melhor de 20": "Show in a table: detection with one random program | with the best of 20",
    "{0} dos 1.024 bytes vêm de um programa legítimo (em verde).": "{0} of the 1,024 bytes come from a legitimate program (in green).",
    "Nenhum byte editado ainda. Cada ponto da figura é um byte do cabeçalho.": "No byte edited yet. Each dot in the figure is one byte of the header.",
    "enganado por {0} de 20": "fooled by {0} of 20",
    "Sem ataque, os quatro modelos reconhecem este ransomware. Ligue um campo para começar.":
        "With no attack, all four models recognize this ransomware. Turn on a field to start.",
    "Quem tenta os 20 programas e fica com o melhor derruba mais {0}: {1} dos {2} ransomwares ainda são detectados. Quem mais resiste: {3}, com {4}.":
        "Trying all 20 programs and keeping the best one hurts {0} the most: {1} of the {2} ransomware samples are still detected. The most resistant: {3}, at {4}.",
    "a {0}": "{0}",
    "o {0}": "{0}",
    # simulador
    "1 em cada 2": "1 in 2",
    "1 em 10": "1 in 10",
    "1 em 100": "1 in 100",
    "1 em 1.000": "1 in 1,000",
    "Quantos programas são ransomware?": "How many programs are ransomware?",
    "Presença de ransomware": "Share of ransomware",
    "Arquivos de": "Files from",
    "Base dos arquivos": "Source of the files",
    "Rigor": "Strictness",
    "Rigor do antivírus": "Strictness of the antivirus",
    "Comum": "Default",
    "Rígido": "Strict",
    "Ransomware detectado:": "Ransomware detected:",
    "Ransomware que escapou:": "Ransomware missed:",
    "Alarme falso:": "False alarm:",
    "Legítimo liberado:": "Legitimate cleared:",
    "Base": "Dataset",
    "Ransomwares detectados": "Ransomware detected",
    "Legítimos acusados": "Legitimate flagged",
    "Alarmes por detecção, 1 em 100": "Alarms per detection, 1 in 100",
    "Alarmes por detecção, 1 em 1.000": "Alarms per detection, 1 in 1,000",
    "Ver em tabela, com o limiar comum": "Show in a table, at the default threshold",
    "alarme falso para cada ransomware detectado": "false alarms for each ransomware detected",
    "alarmes falsos para cada ransomware detectado": "false alarms for each ransomware detected",
    "detecta {0}% dos ransomwares e acusa {1}% dos programas legítimos. Essas duas taxas não mudam com a raridade; o que muda é o que há para detectar.":
        "detects {0}% of the ransomware and flags {1}% of the legitimate programs. These two rates do not change with rarity; what changes is how much there is to detect.",
    # jogo
    "Os 1.024 bytes, uma cor para cada valor": "The 1,024 bytes, one color per value",
    "{a} de {b}": "{a} of {b}",
    "{0} de {1}": "{0} of {1}",
    "O jogo precisa de JavaScript. Este é o placar dos modelos nos dez arquivos e no teste inteiro.":
        "The quiz needs JavaScript. Here is the models' score on the ten files and on the whole test.",
    "Nos dez arquivos": "On the ten files",
    "Nos {n} do teste": "On the {n} in the test",
    "Placar dos modelos": "The models' score",
    "Arquivo {0} de {1}": "File {0} of {1}",
    "Alguns dos campos": "Some of the fields",
    "Os campos aparecem depois do primeiro palpite": "The fields appear after your first guess",
    "<strong>Primeiro palpite, só com os bytes:</strong> ransomware ou programa legítimo?": "<strong>First guess, bytes only:</strong> ransomware or legitimate program?",
    "<strong>Agora com os campos.</strong> Você disse {0}. Mantém ou muda?": "<strong>Now with the fields.</strong> You said {0}. Keep it or change it?",
    "É um ransomware.": "It is ransomware.",
    "É um programa legítimo.": "It is a legitimate program.",
    "Você manteve o palpite.": "You kept your guess.",
    "Os campos ajudaram: só com os bytes, você teria errado.": "The fields helped: with the bytes alone, you would have been wrong.",
    "Os campos atrapalharam: só com os bytes, você teria acertado.": "The fields misled you: with the bytes alone, you would have been right.",
    "acertou": "correct",
    "errou": "wrong",
    "Próximo arquivo": "Next file",
    "Ver o placar": "See the score",
    "Placar final": "Final score",
    "Você, só com os bytes": "You, bytes only",
    "Você, com os campos": "You, with the fields",
    "Com os campos, você acertou {0} a mais.": "With the fields, you got {0} more right.",
    "Com os campos, você acertou {0} a menos. Acontece: dez arquivos são poucos.": "With the fields, you got {0} fewer right. It happens: ten files are very few.",
    "Os campos não mudaram o seu placar.": "The fields did not change your score.",
    "No teste inteiro, com {0} arquivos, os modelos acertam de {1}% a {2}%.": "On the whole test, with {0} files, the models get {1}% to {2}% right.",
    "Jogar de novo": "Play again",
}


def t(texto, **valores):
    """O texto na língua atual, com {nome} trocado pelos valores."""
    if atual == "en" and texto not in IGUAIS:
        if texto not in TEXTOS:
            raise SystemExit(f"Falta a tradução em idioma.py: {texto!r}")
        texto = TEXTOS[texto]
    return texto.format(**valores) if valores else texto


def num(v, casas=3):
    s = f"{v:.{casas}f}"
    return s if atual == "en" else s.replace(".", ",")


# ------------------------------------------------------------------------------------------------------------- caminhos
def fonte(nome):
    """O arquivo de texto da página, dentro de conteudo/."""
    return nome if atual == "pt" else f"en/{nome}"


def slug(nome, lingua=None):
    return NOMES_EN.get(nome, nome) if (lingua or atual) == "en" else nome


def nome_pasta(secao):
    """Como a pasta da seção se chama nesta língua. Vale para links entre seções e a partir da versão curta da mesma língua."""
    return secao if atual == "pt" else PASTAS[secao]


pasta = nome_pasta


def arquivo(secao, nome, lingua=None):
    """Caminho da página dentro de docs/."""
    if (lingua or atual) == "pt":
        return f"{secao}/{nome}.html"
    return f"en/{PASTAS[secao]}/{slug(nome, 'en')}.html"


def par(caminho):
    """A mesma página na outra língua."""
    for a, b in (("index.html", "en/index.html"), (COMPLETA["pt"], COMPLETA["en"])):
        if caminho in (a, b):
            return b if caminho == a else a
    partes = caminho.removesuffix(".html").split("/")
    if partes[0] == "en":
        volta = {v: k for k, v in NOMES_EN.items()}
        secao = {v: k for k, v in PASTAS.items()}[partes[1]]
        return arquivo(secao, volta.get(partes[2], partes[2]), "pt")
    return arquivo(partes[0], partes[1], "en")


@functools.lru_cache(maxsize=1)
def ancoras():
    """Âncoras da versão completa, {português: inglês}: as duas têm os mesmos títulos, na mesma ordem."""
    listas = []
    for p in COMPLETA.values():
        h = (SITE.parent / "docs" / p).read_text(encoding="utf-8")
        listas.append(re.findall(r'<(h[1-3]|details)\b[^>]* id="([^"]+)"', h))
    pt, en = listas
    if [t for t, _ in pt] != [t for t, _ in en]:
        raise SystemExit("As versões completas em português e em inglês não têm os mesmos títulos, na mesma ordem.")
    return {a: b for (_, a), (_, b) in zip(pt, en)}


def ligar_completa(h, caminho):
    """Nos textos, os links para a versão completa usam sempre as âncoras em português; aqui viram links para a página em inglês."""
    volta = "../" * (caminho.count("/") - 1)

    def link(m):
        if m[1] and m[1] not in ancoras():
            raise SystemExit(f"{caminho}: a versão completa não tem a âncora {m[1]!r}")
        return f'href="{volta}full.html{"#" + ancoras()[m[1]] if m[1] else ""}"'
    return re.sub(r'href="(?:\.\./)+completo\.html(?:#([^"]+))?"', link, h)


# ------------------------------------------------------------------------------------------------------ textos dos scripts
def frases_dos_scripts():
    """As chaves de T("...") em modelos.js e explore.js."""
    achadas = []
    for nome in ("modelos.js", "explore.js"):
        codigo = (SITE / nome).read_text(encoding="utf-8")
        achadas += [json.loads(f'"{m}"') for m in re.findall(r'\bT\("((?:[^"\\]|\\.)*)"', codigo)]
    return sorted(set(achadas))


def textos_js():
    faltam = [f for f in frases_dos_scripts() if f not in TEXTOS]
    if faltam:
        raise SystemExit(f"Falta a tradução em idioma.py: {faltam}")
    return "window.TEXTOS=" + json.dumps({f: TEXTOS[f] for f in frases_dos_scripts()}, ensure_ascii=False, separators=(",", ":")) + ";\n"


def script_textos():
    return "" if atual == "pt" else '<script src="../textos.js" defer></script>\n'
