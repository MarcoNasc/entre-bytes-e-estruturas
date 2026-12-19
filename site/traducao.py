"""Tradução para o inglês dos textos gerados em Python (gráficos, tabelas e ilustrações das versões em inglês).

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
    # ---- versão completa: tabelas
    "Goodwares aceitos (especificidade)": "Goodware accepted (specificity)",
    "acurácia balanceada": "balanced accuracy",
    "Antes → depois": "Before → after", "antes → depois": "before → after", "Antes": "Before", "Depois": "After",
    "Comparação (A × B)": "Comparison (A × B)", "Comparação": "Comparison",
    "Diferença A − B (pontos)": "Difference A − B (points)", "Diferença (pontos)": "Difference (points)",
    "Diferença para os bytes crus (pontos)": "Difference from the raw bytes (points)",
    "IC 95%": "95% CI", "IC 90%": "90% CI", "(pontos)": "(points)",
    "Significativa?": "Significant?", "sim": "yes", "não": "no",
    "Configuração da RNN": "RNN configuration", "Perda (pontos)": "Drop (points)", "Proposta": "Proposed",
    "Byte como número, sem embedding": "Byte as a number, no embedding",
    "1 byte por passo, sem blocos": "1 byte per step, no blocks",
    "Último estado em vez da média dos passos": "Last state instead of the mean of the steps",
    "Sem clipping do gradiente": "No gradient clipping",
    "Byte escalar": "Scalar byte", ", rede maior": ", larger network", ", rede menor": ", smaller network",
    "Modelo (sem ajuste)": "Model (not tuned)", "Goodwares de outra origem": "Goodware from another origin",
    "bytes brutos": "raw bytes", "bytes crus": "raw bytes", "Bytes crus": "Raw bytes", "Bytes alinhados": "Aligned bytes",
    "GRU alinhada": "Aligned GRU", "alinhado": "aligned", "só PE": "PE only",
    "Bytes crus → alinhados": "Raw bytes → aligned", "bytes alinhados": "aligned bytes", "(alinhados)": "(aligned)",
    "Alinhados": "Aligned", "CNN pequena 1D": "Small 1D CNN", "Média CNN e LSTM": "Mean of CNN and LSTM",
    "Média CNN e GRU": "Mean of CNN and GRU", "Controle → por origem": "Control → by origin",
    "Controle": "Control", "Por origem": "By origin",
    "(campos sem origem)": "(fields, origin removed)", "campos sem origem": "fields, origin removed",
    "campos em sequência": "fields as a sequence", "campos na ordem do cabeçalho": "fields in header order",
    "campos embaralhados": "shuffled fields", "ordem real × embaralhada": "real × shuffled order",
    "campos": "fields", "Campos": "Fields", "Entrada": "Input",
    "Parâmetros": "Parameters", "parâmetros": "parameters", "Convoluções": "Convolutions",
    "CNN 2D": "2D CNN", "CNN 1D": "1D CNN",
    ", posições permutadas": ", permuted positions", "posições permutadas": "permuted positions", "Posições permutadas": "Permuted positions",
    "ganho do alinhamento na CNN 2D": "alignment gain in the 2D CNN", "ganho do alinhamento na CNN 1D": "alignment gain in the 1D CNN",
    "ganho na CNN 2D − ganho no Random Forest": "gain in the 2D CNN − gain in the Random Forest",
    "ganho na CNN 1D − ganho no Random Forest": "gain in the 1D CNN − gain in the Random Forest",
    "efeito da permutação na CNN 2D": "effect of the permutation on the 2D CNN",
    "efeito da permutação na CNN 1D": "effect of the permutation on the 1D CNN",
    "efeito da permutação na GRU": "effect of the permutation on the GRU",
    "efeito da permutação no Random Forest": "effect of the permutation on the Random Forest",
    "efeito na CNN 2D − efeito no Random Forest": "effect on the 2D CNN − effect on the Random Forest",
    "efeito na GRU − efeito no Random Forest": "effect on the GRU − effect on the Random Forest",
    "Artigo: acurácia / F1 (%)": "Paper: accuracy / F1 (%)", "Com cópias": "With copies", "Sem cópias": "Without copies",
    "Queda da acurácia balanceada (pontos)": "Drop in balanced accuracy (points)",
    "O que é preciso ler": "What has to be read", "Campos do cabeçalho (autores, 84)": "Header fields (authors, 84)",
    "Cabeçalho": "Header", "Entropia geral": "Overall entropy", "Entropia": "Entropy",
    "Arquivo inteiro, desmontado": "Whole file, disassembled",
    "Arquivo inteiro sem nomes de seção": "Whole file without section names",
    "Arquivo inteiro (tudo)": "Whole file (everything)", "Arquivo inteiro": "Whole file",
    "Opcodes (n-gramas)": "Opcodes (n-grams)", "DLLs importadas": "Imported DLLs", "Tabela de importação": "Import table",
    "só zerar o que o alinhamento descarta": "only zeroing what alignment discards", "alinhar": "aligning",
    "1 vizinho": "1 neighbor", "5 vizinhos": "5 neighbors", "Algoritmo": "Algorithm",
    "Fração da importância nos campos de origem": "Share of the importance in the origin fields",
    "acima do RF em": "above RF in",
    "Pontos (Holm sobre 3 por conjunto)": "Points (Holm over 3 per dataset)",
    "Ganho do XGBoost sem origem − ganho do RF sem origem": "Gain of XGBoost with origin removed − same gain for RF",
    "Ganho do HistGB sem origem − ganho do RF sem origem": "Gain of HistGB with origin removed − same gain for RF",
    "XGBoost sem origem − RF sem origem": "XGBoost − RF, both with origin removed",
    "ajustado × padrão": "tuned × default", ", ajustados (campos)": ", tuned (fields)", ", padrão": ", default",
    ", ajustado": ", tuned", ": ajustado": ": adjusted",
    "Média dos dois": "Mean of the two", "Treino só no original": "Trained on the original only",
    "Treino com o RanDS": "Trained with RanDS", "outras fontes": "other sources",
    "Teste original": "Original test", "RanDS (teste)": "RanDS (test)",
    "Detecção": "Detection", "Especificidade": "Specificity", "Sorteio comum": "Ordinary split", "Sorteio por origem": "Split by origin",
    "por origem − controle": "by origin − control", "Campo sozinho": "Single field", "Alarme falso": "False alarm",
    "Legítimos no treino": "Legitimate programs in training", "1 versão": "1 version", "versões": "versions",
    "variedade − quantidade (por dobra)": "variety − number (per doubling)",
    "Ransomware acusado": "Ransomware flagged", "Outro malware acusado": "Other malware flagged",
    "Programa legítimo acusado": "Legitimate program flagged", "ransomware × outro malware": "ransomware × other malware",
    "Limiar 0,5": "Threshold 0,5", "limiar 0,5": "threshold 0,5", "outro malware acusado": "other malware flagged",
    "Sem outros malwares no treino": "Without other malware in training", "Com outros malwares no treino": "With other malware in training",
    "Ransomware detectado": "Ransomware detected", "Média por família": "Mean per family",
    "Famílias com menos de 50% de detecção (de 52)": "Families with less than 50% detection (of 52)",
    "Partes aleatórias": "Random folds", "Família fora do treino": "Family left out of training",
    "passado → futuro": "past → future", "Futuro: detecção em famílias já vistas": "Future: detection in families already seen",
    "Futuro: detecção em famílias novas": "Future: detection in new families",
    "compactado (UPX)": "packed (UPX)", "Treino original": "Original training set", "Dataset original": "Original dataset",
    "(seção 12)": "(section 12)", "Cenário": "Scenario",
    "Treino com tudo, goodwares do Windows": "Trained on everything, Windows goodware",
    "Treino com tudo, goodwares de outras fontes": "Trained on everything, goodware from other sources",
    "Treino só com Windows, goodwares de outras fontes": "Trained on Windows only, goodware from other sources",
    "com os campos": "with the fields", "sem eles": "without them", "com defesa": "with the defense",
    "sem ataque": "no attack", "copiando as versões": "copying the versions", "copiando os três grupos": "copying the three groups",
    "copiando 1 programa": "copying 1 program", "melhor de 20": "best of 20", "atacado": "attacked",
    "meta de 1%": "1% target", "alarmes falsos por detecção": "false alarms per detection",
    "Limiar para 0,1% de falsos positivos": "Threshold for 0,1% false positives",
    ", mesma fonte (RanDS)": ", same source (RanDS)", ", outra fonte (MarauderMap)": ", other source (MarauderMap)",
    "Divisão aleatória": "Random split", "Quase iguais juntos (até ": "Near-identical together (up to ",
    "Protocolo": "Protocol", "Menor margem (pontos)": "Smallest margin (points)", "Conjunto": "Dataset",
    "p de Holm, um → dois níveis": "Holm p, one → two levels",
    ", no grupo de boosting e vizinhos": ", in the boosting and neighbors group",
    ", no grupo de algoritmos sobre os campos": ", in the group of algorithms on the fields",
    # ---- versão completa: gráficos
    "Gráfico de intervalos das diferenças": "Interval chart of the differences",
    "Mapa de calor dos resultados": "Heat map of the results",
    "Gráfico de halteres, antes e depois": "Dumbbell chart, before and after",
    "Diferença em pontos (positiva: o primeiro termo da comparação é maior)":
        "Difference in points (positive: the first term of the comparison is larger)",
    "Diferença em pontos": "Difference in points", "Diferença: ": "Difference: ", " pontos": " points",
    "Significativa (p de Holm < 0,05)": "Significant (Holm p < 0,05)",
    "Não significativa": "Not significant", "não significativa": "not significant", "significativa": "significant",
    "uma divisão: ": "one split: ", "uma rodada: ": "one run: ",
    "Acurácia balanceada da RNN": "Balanced accuracy of the RNN",
    "real: ": "actual: ", "prevista: ": "predicted: ", " arquivos por divisão": " files per split",
    "Classe prevista": "Predicted class", "Classe real": "Actual class",
    "Treino": "Training", "Validação": "Validation", ", treino": ", training", ", validação": ", validation",
    "Época": "Epoch", "época ": "epoch ", "mediana ": "median ", "percentis 10 a 90: ": "percentiles 10 to 90: ", "} a %{": "} to %{",
    "Loss (entropia cruzada)": "Loss (cross-entropy)", "acaso": "chance",
    "AUC média": "Mean AUC", "(AUC média ": "(mean AUC ", "falsos positivos ": "false positives ", "verdadeiros positivos ": "true positives ",
    "Taxa de falsos positivos": "False positive rate", "Verdadeiros positivos (recall)": "True positives (recall)",
    "Cabeçalho DOS": "DOS header", "Stub DOS e Rich header": "DOS stub and Rich header",
    "Assinatura PE e COFF": "PE signature and COFF", "Cabeçalho opcional": "Optional header",
    "Diretórios de dados": "Data directories", "Após a tabela de seções": "After the section table", "Tabela de seções": "Section table",
    "Região do formato PE em cada posição": "Region of the PE format at each position", "peso de cada byte": "weight of each byte",
    "queda da AUC por bloco": "AUC drop per block", "queda da AUC: %{y:.2f} ponto": "AUC drop: %{y:.2f} points",
    "posição ": "position ", "% dos arquivos": "% of the files", "% da importância": "% of the importance",
    "Posição do byte no arquivo": "Position of the byte in the file", "Arquivos (%)": "Files (%)",
    "Importância (%)": "Importance (%)", "Queda (pontos)": "Drop (points)", "} arquivos: ": "} files: ",
    # ---- versão completa: descrições para leitores de tela
    "Acurácia balanceada de seis modelos nos três testes: cada ponto claro é uma rodada; o ponto cheio e a barra são a média e o desvio-padrão.":
        "Balanced accuracy of six models in the three tests: each light dot is one run; the solid dot and the bar are the mean and the "
        "standard deviation.",
    "Acurácia balanceada das CNNs, das combinações com redes recorrentes e dos modelos de referência, nos três testes.":
        "Balanced accuracy of the CNNs, the combinations with recurrent networks and the baseline models, in the three tests.",
    "Acurácia balanceada da RNN com byte escalar e com embedding, em duas redes de tamanhos parecidos.":
        "Balanced accuracy of the RNN with a scalar byte and with an embedding, in two networks of similar sizes.",
    "Matriz de confusão de seis modelos no teste na mesma coleta.": "Confusion matrix of six models in the same-collection test.",
    "Loss de treino e de validação por época, para RNN, LSTM e GRU: mediana das 20 divisões, com faixa do percentil 10 ao 90.":
        "Training and validation loss per epoch, for RNN, LSTM and GRU: median of the 20 splits, with a band from the 10th to the 90th "
        "percentile.",
    "Curvas ROC médias de seis modelos, no teste na mesma coleta e no conjunto de 2024.":
        "Mean ROC curves of six models, in the same-collection test and on the 2024 dataset.",
    "Região do formato PE em cada posição dos 1.024 bytes, importância de cada byte no Random Forest e queda da AUC ao embaralhar "
    "cada bloco de 16 bytes.":
        "Region of the PE format at each position of the 1.024 bytes, importance of each byte in the Random Forest and AUC drop when each "
        "block of 16 bytes is shuffled.",
    "Acurácia balanceada de nove modelos antes e depois de acrescentar o RanDS ao treino, em dados fora do treino.":
        "Balanced accuracy of nine models before and after adding RanDS to the training set, on data left out of training.",
    "Acurácia balanceada de cinco modelos conforme o tamanho do treino, em dados fora do treino.":
        "Balanced accuracy of five models as the training set grows, on data left out of training.",
}
_ORDEM = sorted(FRASES, key=len, reverse=True)
# uma expressão que começa ou termina em letra só vale como palavra inteira ("sim" não pega "simples")
_PADRAO = re.compile("|".join((r"(?<!\w)" if f[0].isalnum() else "") + re.escape(f) + (r"(?!\w)" if f[-1].isalnum() else "")
                              for f in _ORDEM))


def so_frases(t):
    """Troca as expressões, sem mexer nos números: pode passar por `traduzir` depois."""
    return _PADRAO.sub(lambda m: FRASES[m.group(0)], t)


def _texto(t):
    t = so_frases(t)
    t = re.sub(r"(?<=[\d%]) a (?=[−-]?\d)", " to ", t)          # intervalos: "1,4 a 3,5"
    t = re.sub(r"(?<=\d) de (?=\d)", " of ", t)                 # contagens: "17 de 20"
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
    partes = re.split(r"(</?[a-zA-Z][^>]*>)", texto)      # "p < 0,001" não é uma tag
    return "".join(_tag(p) if p.startswith("<") else _texto(p) for p in partes)


def traduzir_figura(obj, chave=None):
    """Percorre a figura do Plotly e traduz os textos; troca os separadores numéricos."""
    if chave == "separators":
        return ".,"
    if isinstance(obj, dict):
        return {k: traduzir_figura(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [traduzir_figura(v, chave) for v in obj]
    if isinstance(obj, str) and not obj.startswith(("#", "rgb")) and chave not in ("family", "tickformat", "type", "bdata"):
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
