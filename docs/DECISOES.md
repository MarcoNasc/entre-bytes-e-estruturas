# Decisões metodológicas do experimento

Registro das correções aplicadas ao experimento em 2026-11-07, cada uma com o problema
que resolve, a justificativa e a forma de desfazê-la (para ablação ou para reproduzir a
versão anterior). As decisões são numeradas (D1, D2…) e citadas nos comentários do código.

> **Contexto.** Na execução de 2026-07-07 (configuração original, 20 épocas), as três redes
> ficaram com loss ≈ 0,69 ≈ ln 2 do começo ao fim — o valor de quem sempre prevê 50%.
> A RNN classificou todo o teste como ransomware. Um diagnóstico sobre o mesmo CSV mostrou
> que **os dados têm sinal de sobra** (regressão logística: 96,3% de acurácia; Random Forest:
> 97,5%), então a falha era de representação e otimização, não de dificuldade da tarefa.
> O mesmo diagnóstico encontrou **amostras duplicadas vazando do treino para o teste**.

## Resultado em uma tabela

Teste, média ± desvio-padrão em 5 seeds (42–46), dados deduplicados (D1), limiar 0,5.
Saídas em `results/ablacoes/01_proposta/`.

| Modelo | Acurácia balanceada | F1 | AUC-ROC | Parâmetros |
|---|---|---|---|---|
| Classe majoritária | 0,500 | 0,000 | 0,500 | — |
| Regressão logística | 0,925 ± 0,018 | 0,907 ± 0,021 | 0,972 ± 0,010 | — |
| Random Forest | **0,947 ± 0,016** | **0,934 ± 0,017** | **0,991 ± 0,004** | — |
| RNN | 0,929 ± 0,022 | 0,911 ± 0,025 | 0,962 ± 0,015 | 14.529 |
| LSTM | 0,939 ± 0,013 | 0,925 ± 0,016 | 0,978 ± 0,008 | 51.777 |
| GRU | **0,947 ± 0,016** | 0,933 ± 0,020 | 0,983 ± 0,006 | 39.361 |
| *RNN, configuração original* | *0,634 ± 0,078* | *0,446 ± 0,263* | *0,686 ± 0,068* | *4.353* |

Leitura:

- A RNN convencional passou de ≈ 0,63 para ≈ 0,93 de acurácia balanceada e agora empata
  com a regressão logística. A GRU empata com o Random Forest em acurácia balanceada, mas
  fica abaixo dele em AUC (0,983 × 0,991).
- **Nenhuma rede desta tabela supera o Random Forest.** A CNN do grupo, testada depois, tem médias maiores (A14). O resultado é compatível com a literatura que
  questiona o uso do vetor bruto de 1.024 bytes com modelos sequenciais; é um resultado válido
  para o TCC, desde que discutido assim.
- Estes números valem para uma divisão em que as famílias do teste também aparecem no treino. Com
  famílias nunca vistas, todos os modelos caem e a ordem das médias muda (A5).
- Diferenças de 1 ponto ficam dentro do desvio-padrão. O teste com 20 seeds não encontrou diferença
  significativa entre RNN, GRU e Random Forest, nem em acurácia balanceada nem em AUC (A6).
- Todos os modelos desta tabela recebem bytes crus. O mesmo Random Forest com 41 campos interpretados do cabeçalho
  chega a 0,986 no teste interno (A11).

## Ablações: quanto cada decisão contribui

Cada linha parte da configuração proposta e desfaz **uma** decisão. Teste, acurácia
balanceada, média ± desvio em 5 seeds. Saídas em `results/ablacoes/<nome>/`.

| Execução | Mudança | RNN | LSTM | GRU |
|---|---|---|---|---|
| `01_proposta` | — | **0,929 ± 0,022** | **0,939 ± 0,013** | 0,947 ± 0,016 |
| `02_sem_embedding` | byte/255 em vez de *embedding* (D2) | 0,845 ± 0,022 | 0,892 ± 0,017 | 0,878 ± 0,012 |
| `03_sem_blocos` | 1 byte por passo, 1.024 passos (D3) | 0,817 ± 0,058 | 0,885 ± 0,059 | 0,942 ± 0,013 |
| `04_last_pooling` | último estado em vez da média (D4) | 0,703 ± 0,146 | 0,851 ± 0,188 | 0,934 ± 0,012 |
| `05_sem_clipping` | sem clipping de gradiente (D5) | 0,904 ± 0,034 | 0,923 ± 0,045 | **0,957 ± 0,011** |
| `06_limiar_validacao` | limiar de Youden na validação (D7) | 0,925 ± 0,019 | 0,943 ± 0,008 | 0,947 ± 0,014 |
| `07_sem_dedup` | sem deduplicação (D1) | 0,952 ± 0,011 | 0,947 ± 0,011 | 0,954 ± 0,014 |
| `00_original` | todas desfeitas, 20 épocas | 0,634 ± 0,078 | 0,596 ± 0,075 | 0,628 ± 0,079 |

O que as ablações dizem, decisão por decisão:

- **Embedding (D2): a maior contribuição na média das três redes.** Na RNN, os blocos (D3) têm efeito
  médio maior, mas a diferença entre os dois não é significativa (A4). Sem o *embedding*, as três redes perdem de 5 a
  8 pontos e precisam de 3 a 7× mais épocas. Ressalva: o *embedding* também aumenta o número
  de parâmetros (RNN: 5.313 → 14.529), então parte do ganho pode ser capacidade; um teste com
  `hidden_size` maior na versão escalar separaria os dois efeitos.
  **Testado em A13:** com parâmetros equivalentes, o ganho do *embedding* se mantém.
- **Blocos (D3): essenciais para a RNN, quase irrelevantes para a GRU.** Com 1.024 passos a RNN
  cai 11 pontos e fica mais instável (desvio 0,058), a LSTM cai 5, e a GRU só 0,5. É exatamente
  o que a teoria prevê: as portas da GRU/LSTM existem para lidar com dependências longas, a RNN
  convencional não tem esse mecanismo. **Este é provavelmente o achado mais útil para o texto.**
- **Pooling (D4): o último estado é instável.** Ver D4 abaixo; a decisão foi revista.
- **Clipping (D5): efeito misto, dentro do ruído.** Ajuda a RNN (+2,5) e a LSTM (+1,6), atrapalha
  levemente a GRU (−1,0). Mantido porque a explosão de gradiente acontece de fato: sem clipping,
  a norma do gradiente chegou a 960 na GRU da configuração original.
- **Limiar pela validação (D7): sem efeito.** As probabilidades já estão bem calibradas em
  torno de 0,5; o padrão continua 0,5.
- **Deduplicação (D1): as duplicatas inflavam todas as métricas** em 0,7 a 2,3 pontos
  (Random Forest: 0,947 → 0,965; RNN: 0,929 → 0,952). Sem a deduplicação, a classe majoritária
  também cairia de 61% para 52%, o que esconderia o desbalanceamento.

Interação importante: na primeira rodada, feita com o último estado
(`results/ablacoes_v1_pooling_last/`), tirar os blocos fazia as três redes voltarem ao acaso
(acurácia balanceada 0,52–0,57). Com a média, isso não acontece. **A falha original vinha da
combinação de três fatores** — sequência longa, bytes como escalares e treino curto — e não de
um único erro.

---

## D1. Remover amostras duplicadas antes da divisão

**Problema.** 399 das 2.157 linhas pertencem a 91 grupos de bytes idênticos. Na divisão
original (seed 42), **52 das 324 amostras de teste eram cópias exatas de amostras de treino**:
o modelo era avaliado, em parte, sobre exemplos que já tinha visto.

**Decisão.** Manter só a primeira ocorrência de cada sequência de 1.024 bytes, **antes** de
dividir em treino/validação/teste (`remove_duplicates` em `src/dataset.py`). Grupos idênticos
com rótulos diferentes seriam descartados por inteiro — não há nenhum neste dataset.

**Efeito nos dados.**

| | Goodware | Ransomware | Total |
|---|---|---|---|
| Original | 1.134 | 1.023 | 2.157 |
| Removidas | 7 | **301** | 308 |
| Após deduplicação | 1.127 | 722 | 1.849 |

Quase todas as cópias são de ransomware: variantes da mesma família frequentemente
compartilham o mesmo cabeçalho. Duas consequências para o texto:

- o conjunto fica desbalanceado (61% goodware), por isso passamos a relatar também
  acurácia balanceada e AUC (D7), e a classe majoritária vira o piso de comparação (D6);
- a deduplicação é por igualdade exata. Cabeçalhos *quase* idênticos (mesma família,
  um campo diferente) continuam podendo cair em lados opostos da divisão — ver P1.

**Justificativa.** Sem isso, o teste mede memorização, e qualquer comparação com outros
trabalhos fica inflada de forma desigual (modelos que memorizam bem, como Random Forest,
ganham mais com o vazamento).

**Desfazer:** `--no_dedup`.

---

## D2. Representar cada byte por *embedding*, não por valor normalizado

**Problema.** No original, cada byte entrava como um número contínuo (`valor / 255`).
Isso impõe uma ordem e uma distância que não existem: para a rede, `0x4D` e `0x4E` ficam
"quase iguais" e `0x00` e `0xFF` ficam "opostos", mas em um cabeçalho PE os bytes são
**códigos** — partes de *flags*, números de versão, identificadores de máquina, endereços.

**Decisão.** `nn.Embedding(256, 8)`: cada um dos 256 valores possíveis ganha um vetor
aprendido de 8 dimensões (`--representation embedding --embedding_dim 8`).

**Justificativa.** É a representação usual para dados categóricos em redes neurais
(a mesma ideia de *word embeddings* em processamento de linguagem) e a adotada em trabalhos
de detecção de malware sobre bytes crus, como o MalConv (Raff et al., 2018). Permite à rede
aprender que valores diferentes têm papéis parecidos sem supor nada sobre a ordem numérica.
Oito dimensões bastam para 256 símbolos e mantêm o modelo pequeno.

**Desfazer:** `--representation scalar`.

---

## D3. Agrupar os bytes em blocos de 16 por passo recorrente

**Problema.** Com um byte por passo, a rede precisa propagar informação por **1.024 passos**.
É o cenário clássico de *vanishing/exploding gradient* (Bengio, Simard e Frasconi, 1994;
Pascanu, Mikolov e Bengio, 2013), justamente a limitação da RNN convencional descrita no
referencial teórico. A loss travada em ln 2 e o salto da RNN na época 15 são os sintomas.

**Decisão.** Cada passo recebe 16 bytes consecutivos (16 vetores de *embedding*
concatenados = 128 valores); a sequência passa a ter **64 passos** (`--chunk_size 16`).

**Justificativa.**

- Reduz em 16× o caminho que o gradiente percorre, sem descartar nenhum byte.
- Continua sendo uma RNN convencional: não há convolução nem outra camada extratora
  antes da recorrência, então o trabalho não vira um modelo híbrido (escopo combinado).
- 16 bytes é uma granularidade natural para cabeçalhos PE, cujos campos têm de 1 a 8 bytes
  e estão alinhados em múltiplos de 2, 4 e 8.
- A ordem dos bytes **dentro** do bloco ainda é visível à rede (as posições são
  concatenadas, não somadas).

**Desfazer:** `--chunk_size 1` (sequência de 1.024 passos).

---

## D4. Manter a média dos passos (*mean pooling*) — decisão revista pela validação

**Hipótese inicial.** O original fazia a média das saídas dos 1.024 passos. Como **72% dos
bytes do dataset são zero** (a mediana do último byte não nulo é a posição 687), supus que a
média diluía o sinal e troquei pelo último estado oculto (`--pooling last`), a forma clássica
de classificar sequências com RNN.

**O que os dados mostraram.** Na primeira rodada de ablações (pasta
`results/ablacoes_v1_pooling_last/`), com os blocos de 16 bytes (D3) já aplicados, a média foi
**melhor na validação** para as três redes, e o último estado foi instável:

| Pooling (com D1–D3, D5) | Val loss RNN | Val loss LSTM | Val loss GRU |
|---|---|---|---|
| último estado (`last`) | 0,534 ± 0,101 | 0,277 ± 0,207 | 0,181 ± 0,030 |
| média (`mean`) | **0,162 ± 0,044** | **0,164 ± 0,040** | **0,131 ± 0,017** |

Com `last`, a LSTM ficou presa no palpite constante em 1 das 5 seeds (AUC 0,36 no teste) e a
RNN em 2 das 5.

**Decisão.** Voltar para a média (`--pooling mean`, padrão). A escolha foi feita pela loss de
**validação**, não pelo teste.

**Justificativa.** A diluição era um problema com 1.024 passos de um byte; com 64 passos de
16 bytes, quase todo passo contém bytes não nulos. A média também cria um atalho para o
gradiente: cada passo recebe sinal de erro diretamente da saída, em vez de só através da
cadeia recorrente inteira. É o mesmo motivo pelo qual o último estado sofre mais com
*vanishing gradient* — coerente com o referencial teórico. Para o texto, vale registrar que
a hipótese inicial foi refutada pelo experimento.

**Desfazer:** `--pooling last` (ou `max`).

---

## D5. Treino: clipping de gradiente, mais épocas, early stopping e melhor modelo

**Problemas.**

1. Sem limite para o gradiente, a RNN teve um salto de loss (0,68 → 0,79) na época 15.
2. Com 20 épocas fixas, a GRU ainda estava melhorando quando o treino parou.
3. A avaliação usava os pesos da **última** época, não da melhor.

**Decisões.**

| Mudança | Valor | Argumento |
|---|---|---|
| Clipping da norma do gradiente | 1,0 | `--max_grad_norm` (0 desliga) |
| Máximo de épocas | 100 | `--epochs` |
| Early stopping pela loss de validação | paciência 15 | `--patience` (0 desliga) |
| Restaurar pesos da melhor época | sempre | — |
| Reduzir a taxa de aprendizado pela metade num platô | paciência 5 | automático |

O histórico (`training_history.csv`) agora registra, por época, acurácia e AUC de validação,
a taxa de aprendizado e a **maior norma de gradiente antes do clipping**, que permite mostrar
no texto quando houve explosão de gradiente.

**Justificativa.** O clipping é a solução padrão para explosão de gradiente em redes
recorrentes (Pascanu, Mikolov e Bengio, 2013). Na ablação, o efeito ficou dentro do ruído
(ajuda RNN e LSTM, atrapalha levemente a GRU), mas a explosão é real: sem clipping, a norma
máxima do gradiente chegou a 161 na RNN e a 960 na GRU da configuração original. O early stopping com restauração da melhor
época evita tanto parar cedo demais quanto sobreajustar, e usa só a validação — o teste
continua intocado até o fim.

---

## D6. Modelos de referência (*baselines*) na mesma divisão

**Problema.** Sem referência, não há como responder "por que uma rede recorrente?".
No original, 47% de acurácia parecia "um começo", mas era pior do que prever sempre a
mesma classe.

**Decisão.** Para cada seed, treinar no mesmo conjunto de treino e avaliar no mesmo teste
(`src/baselines.py`):

- **Classe majoritária** (`DummyClassifier`): o piso. Após D1, ≈ 61% de acurácia e F1 = 0.
- **Regressão logística** sobre bytes/255: mostra o quanto o problema é linearmente separável.
- **Random Forest** (500 árvores): referência forte, usada por Moreira et al. (2023) neste dataset.

**Justificativa.** Comparar com um modelo linear e um *ensemble* de árvores é o mínimo para
afirmar algo sobre a adequação da RNN. Um resultado em que a RNN fica abaixo do Random Forest
continua cientificamente válido, desde que a comparação seja justa.

**Desfazer:** `--no_baselines`.

---

## D7. Avaliação: cinco seeds, AUC, acurácia balanceada e limiar opcional pela validação

**Problemas.** Uma única divisão (seed 42) não diz quanto do resultado é sorte da divisão
ou da inicialização. Acurácia sozinha engana com classes desbalanceadas (após D1).

**Decisões.**

- **Cinco seeds** (42–46, `--seeds`): cada uma muda a divisão estratificada **e** a
  inicialização; o resumo (`model_metrics_summary.csv`) traz média ± desvio-padrão.
  Dentro de uma seed, RNN, LSTM e GRU partem da mesma semente, na mesma divisão.
- **AUC-ROC**: mede se o modelo ordena ransomware acima de goodware, sem depender do limiar.
- **Acurácia balanceada**: média do recall das duas classes; não premia prever só a maioria.
- **Limiar**: 0,5 por padrão. Com `--threshold val`, escolhe o limiar que maximiza o índice
  de Youden (TPR − FPR) **na validação** e aplica no teste.

**Justificativa.** Média e desvio entre execuções são o mínimo para comparar modelos cujas
diferenças podem ser pequenas. O limiar nunca é ajustado no teste, para não contaminá-lo.
Na ablação `06_limiar_validacao` o limiar ajustado não mudou os resultados, por isso o
padrão continua 0,5.

**Cuidado metodológico.** As ablações foram avaliadas no teste para *descrever* o efeito de
cada decisão. A única decisão revista a partir delas (D4) foi tomada pela loss de
**validação**. Se outras escolhas forem ajustadas no futuro, devem seguir o mesmo critério
(P3); caso contrário, o teste deixa de ser independente.

---

## Arquivos alterados

| Arquivo | O que mudou |
|---|---|
| `src/dataset.py` | D1 (deduplicação + relatório), bytes guardados como inteiros, conversão por representação (D2) |
| `src/models.py` | Classe única para RNN/LSTM/GRU com *embedding* (D2), blocos (D3) e pooling (D4); IRNN, bidirecionais e Transformer (A7); acesso à CNN (A14); híbridos com convoluções na entrada (A15) e CNN pequena (A16) |
| `src/train.py` | D5 (clipping, early stopping, melhor modelo, LR scheduler, métricas de validação); parada quando o treino diverge (A7); critério de parada do artigo e Adamax (A14) |
| `src/evaluate.py` | AUC, acurácia balanceada, limiar de Youden (D7) |
| `src/baselines.py` | Novo: classe majoritária, regressão logística, Random Forest (D6) |
| `src/save_results.py` | Métricas por seed, resumo média ± desvio, `run_config.json` |
| `main.py` | Laço por seeds, novos argumentos, comando para reproduzir o original |
| `experimento/analises/atalho_64bits.py` | Novo (2026-11-08): teste do atalho de arquitetura (A1) |
| `experimento/analises/exploracao_dados.ipynb` | Novo (2026-11-08): exploração completa dos dados; origem de P10 e P11 |
| `experimento/analises/vies_origem.py` | Novo (2026-11-08): teste do viés de origem dos goodwares (A2) |
| `experimento/analises/vieses_redes.py` | Novo (2026-12-02): A1 e A2 repetidos com RNN, LSTM e GRU (A3) |
| `experimento/analises/teste_estatistico.py` | Novo (2026-12-02): teste pareado das ablações da RNN com 20 seeds (A4) |
| `experimento/analises/divisao_por_familia.py` | Novo (2026-12-03): validação cruzada com famílias inteiras fora do treino (A5) |
| `experimento/analises/comparacao_modelos.py` | Novo (2026-12-03): teste pareado entre RNN, GRU e Random Forest (A6) |
| `experimento/analises/novas_arquiteturas.py` | Novo (2026-12-03): IRNN, BiLSTM, BiGRU e Transformer (A7) |
| `experimento/analises/ajuste_hiperparametros.py` | Novo (2026-12-03): busca de hiperparâmetros para Transformer, IRNN, GRU e RNN (A8) |
| `experimento/analises/extrair_teste_2024.py` | Novo (2026-12-03): extrai os cabeçalhos do conjunto de 2024 sem gravar executáveis em disco (A9) |
| `experimento/analises/exploracao_teste_2024.ipynb` | Novo (2026-12-03): exploração do conjunto de 2024 comparada com a do original (A9) |
| `experimento/analises/teste_externo_2024.py` | Novo (2026-12-03): treino no original e teste no conjunto de 2024 (A9) |
| `experimento/analises/zeros_finais.py` | Novo (2026-12-03): janela de 704 bytes contra 1.024 (A10) |
| `src/pe_fields.py` | Novo (2026-12-04): leitura dos campos do cabeçalho PE e mapa de cada posição (A11, A12) |
| `experimento/analises/campos_decodificados.py` | Novo (2026-12-04): Random Forest com 41 campos interpretados (A11) |
| `experimento/analises/importancia_bytes.py` | Novo (2026-12-04): importância por byte, bloco e campo (A12) |
| `experimento/analises/capacidade_embedding.py` | Novo (2026-12-04): *embedding* contra número de parâmetros (A13) |
| `src/cnn.py` | Novo (2026-12-04): Xception ColSeq, reimplementada a partir do artigo de 2023 (A14); CNN pequena (A16) |
| `experimento/analises/comparacao_cnn.py` | Novo (2026-12-04): CNN contra as redes recorrentes, com dois critérios de parada e com e sem duplicatas (A14) |
| `experimento/analises/combinacoes_cnn_rnn.py` | Novo (2026-12-05): média das previsões da CNN com cada rede recorrente e híbridos com convoluções (A15) |
| `experimento/analises/cnn_pequena.py` | Novo (2026-12-05): CNN de 35 mil parâmetros contra a Xception e as redes recorrentes (A16) |
| `experimento/analises/features_arquivo_2024.py` | Novo (2026-12-05): Random Forest com entropia, DLLs e opcodes do arquivo inteiro (A17) |
| `experimento/analises/modelos_robustez.py` | Novo (2026-12-10): treino dos quatro modelos de A18 a A20 |
| `experimento/analises/adulteracao_cabecalho.py` | Novo (2026-12-10): adulteração de campos do cabeçalho (A18) |
| `experimento/analises/falsos_positivos.py` | Novo (2026-12-10): limiares com poucos falsos positivos e calibração (A19) |
| `experimento/analises/quase_duplicatas.py` | Novo (2026-12-10): divisão sem quase-duplicatas (A20) |
| `experimento/analises/defesa_adulteracao.py` | Novo (2026-12-10): treino sem os campos editáveis (A23) |
| `experimento/analises/resultados_TCC_ransomwares.ipynb` | Novo (2026-12-04): apresentação dos resultados, com as tabelas e as figuras da monografia (P5) |

---

## Análises de robustez

Testes que não mudam o experimento principal, mas verificam se os números dele
significam o que parecem.

### A1. O Random Forest acerta por causa da arquitetura (32 × 64 bits)?

**Motivação.** Lendo os campos do cabeçalho PE de cada amostra, apareceu um desequilíbrio
forte entre as classes. Após a deduplicação (D1):

| | 32 bits (PE32) | 64 bits (PE32+) | Total |
|---|---|---|---|
| Goodware | 640 | **487 (43%)** | 1.127 |
| Ransomware | 689 | **33 (5%)** | 722 |
| Total | 1.329 | 520 | 1.849 |

Um modelo poderia aprender o atalho "64 bits → benigno" (*shortcut learning*). O atalho
funciona neste dataset, mas falharia contra ransomware de 64 bits. A pergunta é **quanto dos
0,947 de acurácia balanceada do Random Forest vem desse atalho**.

**Como foi testado.** `experimento/analises/atalho_64bits.py` usa a mesma leitura, a mesma deduplicação,
a mesma divisão estratificada e as mesmas cinco seeds do experimento principal. A arquitetura
é lida do campo `Magic` do cabeçalho opcional (0x10b = 32 bits, 0x20b = 64 bits), localizado a
partir de `e_lfanew` (byte 60). Saídas em `results/analises/atalho_64bits/`.

| Teste | O que faz | Pergunta que responde |
|---|---|---|
| T0 | baselines com todos os dados | reproduz `01_proposta`? (controle) |
| T1 | regressão logística com **uma única variável**: "é 64 bits?" | quanto o atalho rende sozinho? |
| T2 | modelo treinado com tudo, teste separado por arquitetura | o modelo acerta igual nos dois grupos? |
| T3 | treino e teste **só com 32 bits** | sem a possibilidade do atalho, o desempenho se mantém? |
| T4 | zera os 6 bytes que declaram a arquitetura (`Machine`, `SizeOfOptionalHeader`, `Magic`) | o modelo depende desses campos explícitos? |

**Resultados** (teste, média ± desvio-padrão em 5 seeds, limiar 0,5):

| Teste | Modelo | Amostras de teste | Acurácia balanceada | AUC |
|---|---|---|---|---|
| T0 · todos os dados | Random Forest | 278 | 0,947 ± 0,016 | 0,991 ± 0,004 |
| T0 · todos os dados | Regressão logística | 278 | 0,925 ± 0,018 | 0,972 ± 0,010 |
| T1 · só "é 64 bits?" | Regressão logística (1 variável) | 278 | 0,685 ± 0,012 | 0,685 ± 0,012 |
| T3 · só 32 bits | Random Forest | ≈ 203 | 0,934 ± 0,012 | 0,988 ± 0,003 |
| T3 · só 32 bits | Regressão logística | ≈ 203 | 0,920 ± 0,024 | 0,970 ± 0,015 |
| T4 · campos zerados | Random Forest | 278 | 0,945 ± 0,017 | 0,992 ± 0,003 |
| T4 · campos zerados | Regressão logística | 278 | 0,922 ± 0,021 | 0,975 ± 0,009 |

T2, o Random Forest treinado com tudo e avaliado por grupo:

| Grupo de teste | Acurácia balanceada | AUC |
|---|---|---|
| 32 bits (≈ 203 amostras, ≈ 104 ransomwares) | 0,939 ± 0,015 | 0,989 ± 0,003 |
| 64 bits (≈ 75 amostras, **≈ 5 ransomwares**) | 0,858 ± 0,095 | 0,974 ± 0,027 |

Como há poucos ransomwares de 64 bits no teste de cada seed, as matrizes de confusão das cinco
seeds foram somadas:

| Modelo | Ransomwares de 64 bits detectados | Goodwares de 64 bits aceitos |
|---|---|---|
| Random Forest | **17 de 24 (71%)** | 347 de 350 (99%) |
| Regressão logística | 20 de 24 (83%) | 342 de 350 (98%) |

Ressalva: as 24 ocorrências são só **15 arquivos distintos** (há 33 ransomwares de 64 bits no
dataset, e o mesmo arquivo pode cair no teste de mais de uma seed).

**Leitura.**

1. **O controle bate.** T0 reproduz exatamente `01_proposta` (0,947 e 0,991). Os demais testes
   são comparáveis com o experimento principal.
2. **O atalho existe, mas rende pouco sozinho.** Saber só a arquitetura dá 0,685 de acurácia
   balanceada: bem acima do acaso (0,5), muito abaixo do Random Forest (0,947).
3. **Sem o atalho, o desempenho praticamente se mantém.** Treinando e testando só com 32 bits,
   onde o atalho não pode ser usado, o Random Forest fica em 0,934 ± 0,012. São 1,3 ponto a
   menos, dentro do desvio-padrão. Zerar os campos de arquitetura (T4) não muda nada (0,945).
   **O bom desempenho do Random Forest não vem principalmente da arquitetura.**
4. **O ponto fraco está nos ransomwares de 64 bits.** No geral, o Random Forest detecta 94%
   dos ransomwares (recall de `01_proposta`). Entre os de 64 bits, detecta 71%. É o padrão
   esperado de um atalho parcial: num grupo em que quase tudo é benigno, o modelo tende a
   chamar de benigno. Com 33 amostras, o número é instável, mas a direção é clara.
5. **T4 é um teste fraco, e isso deve ser dito.** Zerar 6 bytes não apaga a arquitetura: em
   64 bits o cabeçalho opcional é 16 bytes maior e campos como `ImageBase` mudam de tamanho,
   então toda a tabela de seções se desloca. O modelo ainda pode inferir a arquitetura. T3 é o
   teste que realmente remove o atalho.

**Para o texto.** Vale apresentar como análise de validade: o viés de arquitetura existe no
dataset (43% × 5%), foi medido, e não explica o desempenho geral, mas reduz a detecção justamente
no caso que o viés favorece (ransomware de 64 bits). Isso também é um argumento para P1 e P9:
o desempenho em grupos pouco representados é o que mais importa para uma ameaça nova.

**Limitações.** Esta seção cobre só os baselines; as redes estão em A3. 33 ransomwares de 64 bits é pouco para uma estimativa precisa.

**Reproduzir:** `python analises/atalho_64bits.py` (a partir de `experimento/`).

### A2. O Random Forest acerta por reconhecer os componentes do Windows? (P10)

**Motivação.** A exploração dos dados (`experimento/analises/exploracao_dados.ipynb`, seção 8.2) mostrou que
cerca de 60% dos goodwares são componentes do próprio Windows, com uma "marca de fábrica" (o linker
14.13) que nenhum ransomware tem. O viés de 64 bits (A1) é parte disso. Duas definições da marca:

| Marca | Goodware (de 1.127) | Ransomware (de 722) |
|---|---|---|
| Linker 14.13 (**estrita**) | 680 | 0 |
| Data de compilação inválida | 525 | 31 |
| Control Flow Guard | 696 | 7 |
| Qualquer uma das três (**ampla**) | 714 | 38 |

**Como foi testado.** `experimento/analises/vies_origem.py`, com a mesma leitura, deduplicação, divisão e seeds
de A1 e do experimento principal. Saídas em `results/analises/vies_origem/`.

| Teste | O que faz | Pergunta que responde |
|---|---|---|
| T0 | baselines com todos os dados | reproduz `01_proposta`? (controle) |
| T1 | regressão logística com uma única variável: "tem a marca estrita?" | quanto o atalho rende sozinho? |
| T2 | treino com tudo; teste contra cada grupo de goodware | o modelo erra igual nos dois grupos? |
| T3 | goodwares com a marca **removidos do treino e do teste** | sem os componentes do Windows, o desempenho se mantém? |
| T4 | treino só com goodwares **do Windows**; teste com os goodwares **de outras fontes** (todos os 447, nunca vistos) | o modelo reconhece como benigno um software de origem nova? |

**Resultados** (teste, média ± desvio-padrão em 5 seeds, limiar 0,5). *Recall* = ransomwares
detectados; *especificidade* = goodwares aceitos como benignos.

| Teste | Modelo | Acurácia balanceada | Recall | Especificidade | AUC |
|---|---|---|---|---|---|
| T0 · todos os dados | Random Forest | 0,947 ± 0,016 | 0,943 | 0,951 | 0,991 ± 0,004 |
| T1 · só a marca | Reg. logística (1 variável) | 0,795 ± 0,017 | 1,000 | 0,591 | 0,795 |
| T2 · contra goodware do Windows | Random Forest | 0,970 ± 0,017 | 0,943 | **0,996** | 0,998 ± 0,001 |
| T2 · contra goodware de outras fontes | Random Forest | 0,916 ± 0,021 | 0,943 | **0,888** | 0,982 ± 0,007 |
| T3 · sem Windows (estrita) | Random Forest | 0,911 ± 0,012 | 0,976 | 0,846 | 0,981 ± 0,005 |
| T3 · sem Windows (ampla) | Random Forest | 0,929 ± 0,012 | 0,982 | 0,876 | 0,982 ± 0,004 |
| T4 · fonte nova | Random Forest | **0,533 ± 0,014** | 0,991 | **0,074** | 0,845 ± 0,017 |
| T4 · fonte nova | Reg. logística | 0,600 ± 0,009 | 0,983 | 0,216 | 0,669 ± 0,036 |

**Leitura.**

1. **O controle bate.** T0 reproduz `01_proposta`.
2. **A marca é um atalho mais forte que a arquitetura.** Sozinha, ela dá 0,795 de acurácia balanceada,
   contra 0,685 da arquitetura (A1). A regra "sem a marca → ransomware" pega todos os ransomwares, mas
   chama de ransomware 41% dos goodwares.
3. **Os erros se concentram nos goodwares que não são do Windows.** Treinado com tudo, o Random Forest
   aceita 99,6% dos componentes do Windows, mas só 88,8% dos outros goodwares: a taxa de falso positivo
   é cerca de 28 vezes maior fora do Windows (11,2% × 0,4%).
4. **Sem os componentes do Windows, o modelo ainda separa as classes.** A comparação justa é
   sobre o **mesmo conjunto de teste**, só com goodwares de outras fontes: treinado com tudo, o Random
   Forest faz 0,916 (T2); treinado sem os goodwares do Windows, 0,911 (T3 estrita). Na definição ampla,
   0,925 e 0,929. Tirar o Windows do treino praticamente não muda nada. A distância até os 0,947 de T0 vem
   do **teste**, que fica mais difícil sem os goodwares fáceis do Windows. **O desempenho geral não é só o
   atalho, mas os componentes do Windows inflam a média.**
   *(Corrigido em 2026-12-02: a versão anterior comparava T3 com T0, que usam testes diferentes, e
   atribuía parte da queda à falta de dados de treino.)*
5. **Mas o conceito de "benigno" que o modelo aprende depende da origem dos goodwares.** Treinado só com
   componentes do Windows (T4), o Random Forest chama de ransomware **93% dos goodwares de outras fontes**
   (especificidade 0,074), praticamente o acaso em acurácia balanceada. A AUC de 0,845 mostra que ainda
   resta alguma ordenação, mas o limiar fica completamente errado. É o achado mais importante desta seção.

**Para o texto.** Os números altos deste dataset dependem de o treino conter goodwares das mesmas
fontes que o teste. Diante de software legítimo de uma origem nova, o modelo tende a gerar **falsos
positivos em massa**, o que na prática é tão grave quanto deixar passar ransomware (um antivírus que
bloqueia programas legítimos é desativado pelo usuário). Isso deve aparecer como limitação do dataset e
da avaliação, ao lado das quase-duplicatas (P1). T4 é deliberadamente extremo: num cenário real, o treino
teria várias fontes, mas nunca todas.

**Limitações.** A marca é uma aproximação (linker 14.13 identifica a instalação do Windows usada na coleta,
não "o Windows" em geral). Esta seção cobre só os baselines; as redes estão em A3. Em T3 e T4 a proporção de
classes muda (mais ransomware que goodware), por isso a análise usa acurácia balanceada, especificidade e AUC.

**Reproduzir:** `python analises/vies_origem.py` (a partir de `experimento/`).

### A3. As redes têm os mesmos vieses? (P9)

**Motivação.** A1 e A2 testaram só a regressão logística e o Random Forest. As redes leem o cabeçalho em
sequência e poderiam usar a arquitetura e a origem de outro jeito.

**Como foi testado.** `experimento/analises/vieses_redes.py` treina RNN, LSTM e GRU na configuração proposta, com as
mesmas divisões e seeds de A1 e A2, em seis cenários de treino (90 treinos). O filtro de cada cenário vale
também para a **validação**, usada no early stopping. Saídas em `results/analises/vieses_redes/`. O controle
reproduz `01_proposta`: 0,929 (RNN), 0,939 (LSTM) e 0,947 (GRU).

Salvo indicação, as tabelas trazem acurácia balanceada no teste, média ± desvio-padrão em 5 seeds, limiar 0,5.

**Arquitetura (como em A1)**

| Treino | Teste | RNN | LSTM | GRU | Random Forest |
|---|---|---|---|---|---|
| tudo | só 32 bits | 0,908 ± 0,024 | 0,926 ± 0,019 | 0,932 ± 0,024 | 0,939 ± 0,015 |
| só 32 bits | só 32 bits | 0,903 ± 0,020 | 0,905 ± 0,023 | 0,927 ± 0,011 | 0,934 ± 0,012 |
| tudo | tudo | 0,929 ± 0,022 | 0,939 ± 0,013 | 0,947 ± 0,016 | 0,947 ± 0,016 |
| campos de arquitetura zerados | tudo (também zerado) | 0,920 ± 0,027 | 0,933 ± 0,012 | 0,952 ± 0,011 | 0,945 ± 0,017 |

Detecção em 64 bits (treino com tudo, matrizes somadas nas 5 seeds):

| | RNN | LSTM | GRU | Random Forest | Reg. logística |
|---|---|---|---|---|---|
| Ransomwares de 64 bits detectados | 20 de 24 | 17 de 24 | 17 de 24 | 17 de 24 | 20 de 24 |
| Goodwares de 64 bits aceitos | 348 de 350 | 350 de 350 | 350 de 350 | 347 de 350 | 342 de 350 |

**Origem dos goodwares (como em A2)**

| Treino | Goodwares no teste | RNN | LSTM | GRU | Random Forest |
|---|---|---|---|---|---|
| tudo | só do Windows | 0,960 ± 0,020 | 0,963 ± 0,010 | 0,975 ± 0,013 | 0,970 ± 0,017 |
| tudo | só de outras fontes | 0,883 ± 0,032 | 0,905 ± 0,021 | 0,906 ± 0,036 | 0,916 ± 0,021 |
| sem Windows (estrita) | só de outras fontes | 0,887 ± 0,016 | 0,865 ± 0,022 | 0,889 ± 0,020 | 0,911 ± 0,012 |
| tudo | sem nenhuma marca | 0,891 ± 0,028 | 0,909 ± 0,014 | 0,913 ± 0,024 | 0,925 ± 0,017 |
| sem Windows (ampla) | sem nenhuma marca | 0,895 ± 0,023 | 0,887 ± 0,033 | 0,876 ± 0,028 | 0,929 ± 0,012 |

Goodwares aceitos como benignos (especificidade), por origem, e o teste de fonte nova (T4 de A2):

| | RNN | LSTM | GRU | Random Forest |
|---|---|---|---|---|
| Treino com tudo, goodware do Windows | 99,4% | 99,4% | 99,6% | 99,6% |
| Treino com tudo, goodware de outras fontes | 83,9% | 87,7% | 85,9% | 88,8% |
| **Treino só com Windows, goodware de outras fontes** | **20,4%** | **14,0%** | **18,2%** | **7,4%** |
| Idem, acurácia balanceada | 0,598 ± 0,030 | 0,569 ± 0,024 | 0,584 ± 0,029 | 0,533 ± 0,014 |
| Idem, AUC | 0,728 ± 0,054 | 0,712 ± 0,063 | 0,758 ± 0,066 | 0,845 ± 0,017 |

**Leitura.**

1. **As redes têm os mesmos vieses dos baselines.** Nenhuma das três arquiteturas escapou deles.
2. **A arquitetura não explica o desempenho geral.** No mesmo teste de 32 bits, treinar só com 32 bits
   custa 0,5 ponto à RNN e à GRU e 2,1 à LSTM, da ordem do desvio-padrão.
3. **Ransomware de 64 bits é detectado menos** pela LSTM e pela GRU (71%, contra 93% e 95% no geral). A RNN
   detecta 83%, mas a diferença são 3 ocorrências em 24, vindas de 15 arquivos: **não dá para ordenar os
   modelos** aqui. Também não dá para separar atalho de simples falta de exemplos (33 no dataset).
4. **Os goodwares do Windows inflam a média.** Fora do Windows, as redes acusam de 12% a 16% dos goodwares
   (Random Forest: 11%), contra menos de 1% dentro dele.
5. **Tirar o Windows do treino não prejudica a RNN, mas custa de 1,7 a 4,0 pontos à LSTM e à GRU.** O treino
   também fica cerca de 37% menor, então o teste não distingue perda do atalho de falta de dados.
6. **Diante de uma fonte nova de goodware, todas falham.** Treinadas só com goodwares do Windows, elas acusam
   de 80% a 86% dos goodwares de outras fontes (Random Forest: 93%). As redes aceitam um pouco mais, mas
   **ordenam pior** (AUC de 0,71 a 0,76, contra 0,845): não são mais robustas.

**Para o texto.** A limitação apareceu nos cinco modelos testados, o que aponta para o dataset e o protocolo,
não para um algoritmo. Relatar a especificidade separada por origem do goodware é mais informativo que a
média geral.

**Limitações.** Cinco seeds com testes sobrepostos, sem teste estatístico (P4). Uma única configuração de
rede, sem busca de hiperparâmetros por cenário. O cenário de fonte nova é propositalmente extremo.

**Reproduzir:** `python analises/vieses_redes.py` (a partir de `experimento/`, ambiente `torch`).

### A4. Quais decisões melhoram a RNN além do ruído? (P4, parcial)

**Motivação.** Nas ablações com 5 seeds, tirar os blocos custou 11,2 pontos à RNN e tirar o *embedding*,
8,4. Faltava saber se esses ganhos, e a diferença entre eles, são maiores que a variação entre seeds.

**Como foi testado.** `experimento/analises/teste_estatistico.py` treina só a RNN, em 5 configurações × 20 seeds (42–61).
Em cada seed a divisão dos dados é a mesma para todas as configurações, então o teste usa a **diferença por
seed**. Métrica, seeds, comparações e teste foram fixados no script antes da rodada de 20 seeds. Saídas em
`results/analises/teste_estatistico/`. As seeds 42–46 reproduzem exatamente as ablações originais.

- **Teste:** t pareado com a correção de Nadeau e Bengio (2003), bilateral. As seeds sorteiam treino e teste
  das mesmas 1.849 amostras, então os resultados não são independentes e o t comum é otimista.
- **Ajuste de Holm** para as cinco comparações, com nível de significância de 0,05.

| Configuração | Acurácia balanceada (20 seeds) |
|---|---|
| Proposta | **0,941 ± 0,022** |
| Sem clipping (D5) | 0,912 ± 0,046 |
| Sem *embedding* (D2) | 0,852 ± 0,036 |
| Sem blocos (D3) | 0,819 ± 0,047 |
| Último estado em vez da média (D4) | 0,732 ± 0,095 |

| Comparação (A × B) | Diferença A − B (pontos) | IC 95% corrigido | Seeds em que A é melhor | p corrigido | p com Holm |
|---|---|---|---|---|---|
| Proposta × sem *embedding* | 8,8 | 4,8 a 12,9 | 20 de 20 | 0,0002 | **0,001** |
| Proposta × sem blocos | 12,1 | 6,5 a 17,7 | 20 de 20 | 0,0002 | **0,001** |
| Proposta × último estado | 20,8 | 10,7 a 30,9 | 20 de 20 | 0,0004 | **0,001** |
| Proposta × sem clipping | 2,9 | −2,3 a 8,1 | 15 de 20 | 0,26 | 0,52 |
| Sem *embedding* × sem blocos | 3,3 | −3,2 a 9,8 | 13 de 20 | 0,30 | 0,52 |

**Leitura.**

1. **Embedding, blocos e média dos passos melhoram a RNN**, com diferença significativa e nas 20 seeds.
2. **Não dá para dizer se os blocos pesam mais que o *embedding*.** O efeito médio dos blocos é maior, mas o
   intervalo inclui zero. Isso também não prova que os dois efeitos sejam iguais.
3. **O ganho do clipping não foi demonstrado.** A média favorece usá-lo e a variação entre seeds é menor com
   ele, mas a diferença não é significativa.
4. **A média dos passos tem o maior efeito, mas não explica o salto em relação à configuração original**, que
   já a usava. O resultado justifica manter a D4.

**Para o texto.** "O agrupamento em blocos e a representação por *embedding* melhoraram significativamente a
RNN; o agrupamento teve o maior efeito médio, mas a diferença entre os dois não foi significativa."

**Limitações.** As seeds 42–46 já eram conhecidas quando as comparações foram escolhidas; usando só as 15
novas (47–61), as conclusões são as mesmas. A correção de Nadeau e Bengio é aproximada. *Embedding* e blocos
também mudam o número de parâmetros (14.529 na proposta, 5.313 sem *embedding*, 6.849 sem blocos), e o teste
não separa esse efeito (para o *embedding*, ver A13). Vale só para a RNN: a comparação RNN × GRU × Random Forest está em A6.

**Reproduzir:** `python analises/teste_estatistico.py` (a partir de `experimento/`, ambiente `torch`).

### A5. Os modelos reconhecem famílias nunca vistas? (P1)

**Motivação.** Na divisão aleatória, variantes quase idênticas da mesma família caem no treino e no teste. O
modelo pode acertar por já conhecer a família, e não por reconhecer ransomware em geral.

**Como foi testado.** `experimento/analises/divisao_por_familia.py` compara dois protocolos de validação cruzada de
5 partes, repetidos 5 vezes com sorteios diferentes (seeds 42–46):

- **Por família:** cada uma das 25 famílias fica inteira em uma parte. O teste e a validação só têm famílias
  ausentes do treino.
- **Aleatório (controle):** os mesmos goodwares em cada parte e o mesmo número de ransomwares, mas sorteados
  sem olhar a família. A única diferença entre os protocolos é a distribuição dos ransomwares.

Em cada rodada, 3 partes são treino, 1 é validação (early stopping) e 1 é teste. Os baselines usam as mesmas
3 partes de treino. As redes usam a configuração proposta. Saídas em `results/analises/divisao_por_familia/`.

**Resultado geral** (média ± desvio-padrão das 5 repetições, limiar 0,5)

| Modelo | Acurácia balanceada, aleatório | Acurácia balanceada, por família | Diferença pareada (pontos) |
|---|---|---|---|
| GRU | 0,943 ± 0,009 | **0,865 ± 0,027** | −7,8 ± 3,0 |
| RNN | 0,931 ± 0,007 | 0,838 ± 0,041 | −9,3 ± 3,6 |
| LSTM | 0,935 ± 0,010 | 0,827 ± 0,037 | −10,8 ± 3,4 |
| Regressão logística | 0,923 ± 0,004 | 0,813 ± 0,014 | −11,1 ± 1,1 |
| Random Forest | **0,952 ± 0,001** | 0,810 ± 0,018 | −14,1 ± 1,8 |

**De onde vem a queda** (aleatório → por família)

| Modelo | Recall (ransomwares detectados) | Especificidade (goodwares aceitos) | AUC | Recall com 5% de falsos positivos |
|---|---|---|---|---|
| GRU | 0,941 → 0,803 | 0,945 → 0,926 | 0,980 → 0,934 | 0,940 → 0,719 ± 0,124 |
| RNN | 0,926 → 0,790 | 0,937 → 0,886 | 0,963 → 0,895 | 0,862 → 0,511 ± 0,135 |
| LSTM | 0,934 → 0,774 | 0,936 → 0,880 | 0,971 → 0,892 | 0,900 → 0,599 ± 0,137 |
| Regressão logística | 0,904 → 0,674 | 0,943 → 0,952 | 0,973 → 0,932 | 0,892 → 0,670 ± 0,068 |
| Random Forest | 0,950 → 0,656 | 0,954 → 0,965 | 0,990 → **0,961** | 0,959 → **0,779 ± 0,044** |

A última coluna ajusta o limiar de cada modelo para que todos acusem no máximo 5% dos goodwares. Ela separa
"reconhece melhor" de "acusa mais". O limiar sai do próprio teste, então a coluna serve para comparar modelos,
não para estimar o desempenho em uso.

**Recall por família** (protocolo por família, limiar 0,5; famílias em que algum modelo detecta menos da metade)

| Família | Amostras | GRU | RNN | LSTM | Random Forest | Reg. logística |
|---|---|---|---|---|---|---|
| 7 | 22 | 0,52 | 0,78 | 0,61 | 0,47 | 0,63 |
| 11 | 35 | 0,45 | 0,38 | 0,48 | 0,39 | 0,60 |
| 13 | 10 | 0,36 | 0,52 | 0,54 | 0,36 | 0,42 |
| 18 | 32 | 0,82 | 0,94 | 0,71 | 0,55 | 0,45 |
| 20 | 23 | 0,82 | 0,94 | 0,81 | 0,30 | 0,31 |
| 21 | 48 | 0,68 | 0,76 | 0,68 | 0,17 | 0,50 |
| 23 | 33 | 0,81 | 0,28 | 0,94 | 0,21 | 0,19 |
| 25 | 42 | 0,80 | 0,73 | 0,60 | 0,32 | 0,37 |

**Leitura.**

1. **A divisão aleatória superestima a detecção de famílias novas.** Os cinco modelos caem de 7,8 a 14,1 pontos,
   e a queda vem principalmente do recall: ransomwares de famílias desconhecidas passam por goodware.
2. **Com o limiar 0,5, o Random Forest deixa de ser o melhor e a GRU passa à frente** nas 5 repetições. Ela
   detecta 80% dos ransomwares de famílias novas, contra 66%, mas acusa mais goodwares (7,4% contra 3,5%).
   A diferença de acurácia balanceada não é estatisticamente significativa (A6).
3. **Isso não prova que a GRU generaliza melhor.** Com a mesma taxa de falsos positivos, a média do Random
   Forest é maior (0,779 contra 0,719; melhor em 4 das 5 repetições), e a AUC dele é a maior nas 5. A vantagem da
   GRU depende do limiar. O Random Forest ordena bem, mas dá às famílias novas notas abaixo de 0,5.
4. **As redes variam mais entre repetições** (desvio de 2,7 a 4,1 pontos, contra 1,8 do Random Forest). Como os
   baselines enfrentam as mesmas divisões, a causa provável é o treino das redes (inicialização e early
   stopping com poucas famílias na validação), mas isso não foi testado.
5. **A média esconde diferenças grandes entre famílias.** O Random Forest detecta menos da metade de 7 das
   25 famílias; a GRU, de 2. Também há o contrário: na família 17 (38 amostras), o Random Forest detecta
   100% e a GRU, 62%. As famílias 11 e 13 são difíceis para quase todos, e a 13 já era no protocolo aleatório
   (0,42 a 0,54).

**Para o texto.** Relatar os dois protocolos: o aleatório mede a detecção de variantes de famílias conhecidas;
o por família se aproxima do cenário de ameaça nova. Evitar "a GRU generaliza melhor que o Random Forest". O
que os dados sustentam é: "com o limiar padrão, a GRU detectou mais ransomwares de famílias não vistas, ao custo
de mais falsos positivos; com a mesma taxa de falsos positivos, a vantagem não se manteve".

**Limitações.**

- O desvio-padrão é entre repetições sobre as mesmas 1.849 amostras, não entre dados novos. O teste entre modelos está em A6.
- Os goodwares continuam divididos ao acaso, sem separar por origem. Pelos resultados de A2 e A3, a
  especificidade aqui é otimista.
- O treino usa 60% dos dados. Os números devem ser comparados com o controle desta seção, não com
  `01_proposta`.
- Uma única configuração de rede, sem busca de hiperparâmetros.
- O CSV identifica as famílias só por código numérico. As famílias 6 (2 amostras) e 10 (5) são pequenas demais
  para interpretar.

**Reproduzir:** `python analises/divisao_por_familia.py` (a partir de `experimento/`, ambiente `torch`). O script
salva cada repetição em `parciais/` e retoma de onde parou; para recomeçar do zero, apague essa pasta.

### A6. As diferenças entre RNN, GRU e Random Forest são maiores que o ruído? (P4)

**Motivação.** O Random Forest tem as maiores médias na divisão principal, e a GRU tem a maior acurácia
balanceada com famílias nunca vistas (A5). Faltava saber se essas diferenças superam a variação entre divisões.

**Como foi testado.** `experimento/analises/comparacao_modelos.py` usa o mesmo teste da A4: t pareado com a correção de Nadeau
e Bengio (2003), bilateral, nível de significância de 0,05. Comparações, métricas e ajuste foram fixados no
script antes de calcular o teste. Saídas em `results/analises/comparacao_modelos/`.

- **Comparações:** as três previstas em P4 (GRU × RNN, Random Forest × RNN, Random Forest × GRU). LSTM e
  regressão logística entram só na tabela descritiva.
- **Métricas:** acurácia balanceada (limiar 0,5) e AUC, que não depende do limiar.
- **Protocolo principal:** divisão 70/15/15 com 20 seeds (42–61), todos os modelos treinados com a mesma divisão.
- **Protocolo por família:** as 25 rodadas já salvas na A5 (5 partes × 5 repetições).
- **Ajuste de Holm** sobre as 6 hipóteses (3 comparações × 2 métricas) de cada protocolo.

As seeds 42–46 reproduzem exatamente `01_proposta`, e a RNN reproduz as 20 seeds da A4.

**Desempenho** (média ± desvio-padrão entre rodadas)

| Modelo | Principal: acurácia balanceada | Principal: AUC | Por família: acurácia balanceada | Por família: AUC |
|---|---|---|---|---|
| Random Forest | 0,951 ± 0,012 | 0,992 ± 0,003 | 0,812 ± 0,092 | 0,961 ± 0,023 |
| GRU | 0,944 ± 0,015 | 0,983 ± 0,007 | 0,864 ± 0,065 | 0,934 ± 0,042 |
| RNN | 0,941 ± 0,022 | 0,972 ± 0,014 | 0,838 ± 0,077 | 0,895 ± 0,079 |
| LSTM | 0,938 ± 0,015 | 0,975 ± 0,012 | 0,827 ± 0,067 | 0,892 ± 0,072 |
| Regressão logística | 0,927 ± 0,012 | 0,974 ± 0,008 | 0,814 ± 0,069 | 0,932 ± 0,026 |

Por família, a média e o desvio são entre as 25 rodadas. Na A5, as partes são juntadas em cada repetição; por
isso as médias diferem em até 0,003 e os desvios são menores lá.

**Testes** (diferença A − B em pontos; para a AUC, 1 ponto = 0,01)

| Protocolo | Métrica | A × B | Diferença | IC 95% corrigido | A melhor em | p corrigido | p com Holm |
|---|---|---|---|---|---|---|---|
| Principal | Acurácia balanceada | GRU × RNN | 0,4 | −2,0 a 2,7 | 9 de 20 | 0,76 | 1,00 |
| Principal | Acurácia balanceada | Random Forest × RNN | 1,0 | −1,3 a 3,4 | 13 de 20 | 0,37 | 1,00 |
| Principal | Acurácia balanceada | Random Forest × GRU | 0,7 | −1,4 a 2,8 | 16 de 20 | 0,50 | 1,00 |
| Principal | AUC | GRU × RNN | 1,1 | −0,1 a 2,3 | 19 de 20 | 0,061 | 0,24 |
| Principal | AUC | Random Forest × RNN | 2,0 | 0,6 a 3,5 | 19 de 20 | 0,009 | 0,056 |
| Principal | AUC | Random Forest × GRU | 0,9 | 0,1 a 1,7 | 18 de 20 | 0,025 | 0,13 |
| Por família | Acurácia balanceada | GRU × RNN | 2,6 | −6,5 a 11,7 | 14 de 25 | 0,56 | 1,00 |
| Por família | Acurácia balanceada | Random Forest × RNN | −2,6 | −13,6 a 8,4 | 11 de 25 | 0,63 | 1,00 |
| Por família | Acurácia balanceada | Random Forest × GRU | −5,2 | −16,1 a 5,8 | 7 de 25 | 0,34 | 1,00 |
| Por família | AUC | GRU × RNN | 4,0 | −4,3 a 12,2 | 20 de 25 | 0,33 | 1,00 |
| Por família | AUC | Random Forest × RNN | 6,6 | −2,3 a 15,6 | 24 de 25 | 0,14 | 0,84 |
| Por família | AUC | Random Forest × GRU | 2,7 | −1,9 a 7,3 | 19 de 25 | 0,24 | 1,00 |

Os intervalos não têm o ajuste de Holm. Por isso dois deles excluem o zero, embora o p ajustado fique acima de 0,05.

**Leitura.**

1. **Nenhuma das 12 comparações é significativa depois do ajuste.** Não há evidência suficiente para apontar um
   vencedor entre RNN, GRU e Random Forest.
2. **Isso não prova que os modelos são iguais.** Na divisão principal, os intervalos da acurácia balanceada
   vão de −2,0 a 3,4 pontos: diferenças maiores que isso são pouco compatíveis com os dados, e menores não
   podem ser descartadas.
3. **O indício mais forte é o Random Forest ordenar melhor que a RNN** na divisão principal (AUC 2,0 pontos maior,
   melhor em 19 de 20 seeds, p = 0,056 com Holm). Fica perto do limite, mas não o cruza.
4. **A vantagem da GRU sobre o Random Forest com famílias novas não se sustenta estatisticamente.** A
   diferença média é de 5,2 pontos, mas o intervalo vai de 5,8 a favor do Random Forest a 16,1 a favor da GRU. O
   resultado muda demais conforme as famílias que ficam de fora.
5. **O teste escolhido muda a conclusão.** Sem a correção, o t pareado comum daria p < 0,05 em 8 das 12
   comparações antes do ajuste de Holm. Ele trata as rodadas como independentes, mas todas reutilizam as
   mesmas 1.849 amostras.

**Para o texto.** "Na divisão principal, as diferenças de acurácia balanceada entre RNN, GRU e Random Forest foram
de cerca de 1 ponto ou menos e não foram significativas. Com famílias não vistas no treino, a GRU teve a maior média, mas a
diferença também não foi significativa." Evitar "a GRU supera", "o Random Forest supera" e "os modelos são
equivalentes": nenhuma das três afirmações foi demonstrada.

**Limitações.**

- As comparações já estavam previstas em P4, mas os resultados das seeds 42–46 e da A5 eram conhecidos antes do
  teste. No protocolo principal, usando só as 15 seeds novas (47–61), nenhuma comparação é significativa
  após o ajuste de Holm.
- A correção de Nadeau e Bengio é aproximada e costuma ser conservadora: pode deixar passar diferenças reais.
- Por família, há só 25 famílias. Repetir mais vezes não cria famílias novas; para ter mais poder seria preciso
  um conjunto com mais famílias.
- O teste compara uma configuração de cada modelo, sem busca de hiperparâmetros (P3).

**Reproduzir:** `python analises/divisao_por_familia.py` e depois `python analises/comparacao_modelos.py` (a partir de
`experimento/`, ambiente `torch`).

### A7. Outras arquiteturas melhoram o resultado? (IRNN, BiLSTM, BiGRU e Transformer)

**Motivação.** RNN, LSTM e GRU ficaram próximas (A6). Faltava testar outras ideias da família recorrente e a
atenção, cada uma com uma pergunta:

| Modelo | O que muda | Pergunta | Parâmetros |
|---|---|---|---|
| BiLSTM e BiGRU | leem a sequência nos dois sentidos, com 32 unidades em cada | o contexto dos dois lados ajuda? | 43.585 e 33.217 |
| IRNN (Le, Jaitly e Hinton, 2015) | RNN com ReLU e pesos recorrentes iniciados na identidade | dá para melhorar a RNN sem portas? | 14.529 (igual à RNN) |
| Transformer (Vaswani et al., 2017) | 1 camada de autoatenção, 4 cabeças, posição aprendida | a atenção supera a recorrência? | 48.065 |

Ler nos dois sentidos é legítimo aqui porque a análise é estática: o cabeçalho inteiro está disponível.

**Como foi testado.** `experimento/analises/novas_arquiteturas.py`, com a configuração proposta e sem ajuste de
hiperparâmetros. Comparações, métricas e teste foram fixados antes da rodada completa. O teste é o mesmo de A4 e
A6 (t pareado de Nadeau e Bengio, com Holm em cada protocolo). RNN, LSTM, GRU e Random Forest vêm das saídas
de A4, A5 e A6, com as mesmas divisões. Saídas em `results/analises/novas_arquiteturas/`.

- **Principal:** 20 seeds (42–61), blocos de 16 bytes (64 passos).
- **Por família:** as 25 rodadas da A5.
- **Sem blocos:** 20 seeds com 1 byte por passo (1.024 passos), só RNN, IRNN e GRU.

**Desempenho** (média ± desvio-padrão entre rodadas)

| Modelo | Principal: acurácia balanceada | Principal: AUC | Por família: acurácia balanceada | Por família: AUC |
|---|---|---|---|---|
| **BiGRU** | 0,944 ± 0,013 | 0,987 ± 0,006 | 0,830 ± 0,070 | 0,943 ± 0,030 |
| GRU | 0,944 ± 0,015 | 0,983 ± 0,007 | 0,864 ± 0,065 | 0,934 ± 0,042 |
| RNN | 0,941 ± 0,022 | 0,972 ± 0,014 | 0,838 ± 0,077 | 0,895 ± 0,079 |
| **BiLSTM** | 0,940 ± 0,014 | 0,986 ± 0,008 | 0,826 ± 0,098 | 0,917 ± 0,063 |
| LSTM | 0,938 ± 0,015 | 0,975 ± 0,012 | 0,827 ± 0,067 | 0,892 ± 0,072 |
| **Transformer** | 0,929 ± 0,022 | 0,977 ± 0,013 | 0,830 ± 0,076 | 0,920 ± 0,038 |
| **IRNN** | 0,895 ± 0,034 | 0,952 ± 0,027 | 0,775 ± 0,080 | 0,860 ± 0,073 |
| *Random Forest (referência)* | *0,951 ± 0,012* | *0,992 ± 0,003* | *0,812 ± 0,092* | *0,961 ± 0,023* |

**Testes** (diferença A − B em pontos; para a AUC, 1 ponto = 0,01)

| Protocolo | Métrica | A × B | Diferença | IC 95% corrigido | A melhor em | p corrigido | p com Holm |
|---|---|---|---|---|---|---|---|
| Principal | Acurácia balanceada | BiLSTM × LSTM | 0,2 | −1,6 a 2,1 | 9 de 20 | 0,79 | 1,00 |
| Principal | Acurácia balanceada | BiGRU × GRU | 0,0 | −1,2 a 1,2 | 11 de 20 | 0,96 | 1,00 |
| Principal | Acurácia balanceada | IRNN × RNN | −4,6 | −8,4 a −0,8 | 2 de 20 | 0,020 | 0,16 |
| Principal | Acurácia balanceada | Transformer × GRU | −1,5 | −3,9 a 0,8 | 6 de 20 | 0,20 | 0,97 |
| Principal | AUC | BiLSTM × LSTM | 1,1 | −0,3 a 2,6 | 16 de 20 | 0,13 | 0,88 |
| Principal | AUC | BiGRU × GRU | 0,5 | −0,2 a 1,1 | 15 de 20 | 0,18 | 0,97 |
| Principal | AUC | IRNN × RNN | −2,0 | −4,8 a 0,9 | 5 de 20 | 0,16 | 0,97 |
| Principal | AUC | Transformer × GRU | −0,6 | −1,7 a 0,4 | 6 de 20 | 0,23 | 0,97 |
| Por família | Acurácia balanceada | BiLSTM × LSTM | −0,1 | −11,2 a 10,9 | 13 de 25 | 0,98 | 1,00 |
| Por família | Acurácia balanceada | BiGRU × GRU | −3,3 | −12,3 a 5,7 | 11 de 25 | 0,45 | 1,00 |
| Por família | Acurácia balanceada | IRNN × RNN | −6,2 | −16,3 a 3,9 | 3 de 25 | 0,22 | 1,00 |
| Por família | Acurácia balanceada | Transformer × GRU | −3,4 | −13,4 a 6,6 | 5 de 25 | 0,49 | 1,00 |
| Por família | AUC | BiLSTM × LSTM | 2,5 | −5,7 a 10,8 | 19 de 25 | 0,54 | 1,00 |
| Por família | AUC | BiGRU × GRU | 0,9 | −3,9 a 5,7 | 17 de 25 | 0,70 | 1,00 |
| Por família | AUC | IRNN × RNN | −3,5 | −13,4 a 6,4 | 7 de 25 | 0,47 | 1,00 |
| Por família | AUC | Transformer × GRU | −1,4 | −7,8 a 4,9 | 7 de 25 | 0,64 | 1,00 |
| Sem blocos | Acurácia balanceada | IRNN × RNN | −1,4 | −10,8 a 8,1 | 11 de 20 | 0,77 | 0,82 |
| Sem blocos | Acurácia balanceada | IRNN × GRU | −13,3 | −21,4 a −5,3 | 0 de 20 | 0,003 | **0,011** |
| Sem blocos | AUC | IRNN × RNN | −3,0 | −10,4 a 4,4 | 7 de 20 | 0,41 | 0,82 |
| Sem blocos | AUC | IRNN × GRU | −9,9 | −16,6 a −3,3 | 0 de 20 | 0,006 | **0,017** |

**Sequência longa (1.024 passos, acurácia balanceada)**

| | GRU | RNN | IRNN |
|---|---|---|---|
| 20 seeds | **0,939 ± 0,021** | 0,819 ± 0,047 | 0,806 ± 0,072 |
| Treinos que divergiram (NaN) | 0 | 0 | **8** |
| Só as 12 seeds em que a IRNN não divergiu | 0,932 | 0,834 | 0,833 |

Quando a IRNN diverge, `src/train.py` para e mantém a melhor época anterior (ver Limitações).

**Leitura.**

1. **Nenhum modelo novo superou de forma significativa a rede com que foi comparado.**
2. **Ler nos dois sentidos não mudou a acurácia balanceada na divisão principal.** A AUC média subiu 1,1 ponto na
   BiLSTM e 0,5 na BiGRU, e em 15 a 19 das rodadas de cada protocolo a bidirecional ordenou melhor. É um indício,
   não um ganho demonstrado.
3. **A IRNN não melhorou a RNN.** Com 64 passos, ficou 4,6 pontos abaixo e perdeu em 18 de 20 seeds, mas a
   diferença não é significativa após o ajuste (p = 0,16).
4. **Com 1.024 passos, a IRNN não alcançou a GRU**, que foi melhor nas 20 seeds (diferença significativa). Ela
   divergiu em 8 de 20 e, mesmo nas outras 12, só empatou com a RNN. Preservar o gradiente pela inicialização
   não bastou nesta configuração. Isso favorece a explicação pelas portas, mas não a prova: a GRU também tem mais
   parâmetros (16.321 contra 6.849).
5. **O Transformer não superou a GRU.** Ficou 1,5 ponto abaixo na divisão principal e 3,4 por família, sem diferença
   significativa. O resultado não mostra que a atenção é inadequada: foi uma configuração pequena, sem ajuste e sem pré-treino.

**Para o texto.** "Variantes bidirecionais, a IRNN e um Transformer pequeno não superaram de forma significativa as redes de
referência. Em sequências de 1.024 passos, a GRU foi significativamente melhor que a IRNN, que
divergiu em 8 de 20 treinos." Evitar "o Transformer não funciona" e "as arquiteturas são equivalentes".

**Limitações.**

- **Uma configuração, escolhida para a RNN, a LSTM e a GRU.** Taxa de aprendizado, dropout e aquecimento podem
  importar mais para o Transformer e a IRNN. Seria preciso buscar hiperparâmetros na validação (P3), para todos; a A8 faz
  isso para o Transformer, a IRNN, a GRU e a RNN.
- **Tratamento da divergência definido depois de vê-la.** A primeira rodada parou com NaN na IRNN sem blocos. O
  treino passou a encerrar nesse ponto e a usar a melhor época anterior. As outras redes não mudaram (RNN, LSTM e GRU
  reproduzem exatamente as seeds 42 e 43). O corte das 12 seeds sem divergência também foi decidido depois.
- **Uma rodada por família da BiLSTM falhou** (seed 43, parte 2): todas as probabilidades ficaram abaixo de 0,5,
  com acurácia balanceada de 0,500 e AUC de 0,824. A causa provável é a escolha de uma época muito inicial pela
  validação. A rodada foi mantida; sem ela, a média seria 0,839, contra 0,829 da LSTM.
- **A ordem dos lotes depende dos modelos treinados antes na mesma execução**, porque eles compartilham o gerador
  que embaralha o treino. A divisão dos dados não muda, mas, para repetir um número exato, use a mesma lista em
  `--models`. Isso também vale para as análises anteriores.
- São mais 20 hipóteses sobre as mesmas 1.849 amostras, com Holm só dentro de cada protocolo.

**Reproduzir:** `python analises/novas_arquiteturas.py`, depois dos scripts de A4, A5 e A6 (a partir de `experimento/`,
ambiente `torch`).

### A8. O Transformer e a IRNN ficaram atrás por falta de ajuste? (P3, parcial)

**Motivação.** Em A7, todos os modelos usaram a configuração escolhida para RNN, LSTM e GRU. O Transformer e a IRNN
podiam estar em desvantagem por isso.

**Como foi testado.** `experimento/analises/ajuste_hiperparametros.py` busca hiperparâmetros para os dois **e também para a RNN e a
GRU**, com o mesmo número de tentativas. Comparar modelos ajustados com modelos sem ajuste favoreceria quem recebeu
mais tentativas. Busca, critério e comparações foram fixados no script antes da rodada completa. Saídas em
`results/analises/ajuste_hiperparametros/`.

| Modelo | 12 configurações: todas as combinações (o primeiro valor é o padrão) |
|---|---|
| Transformer | taxa de aprendizado 1e-3, 3e-4, 1e-4 · dropout 0, 0,2 · 1 ou 2 camadas |
| IRNN | taxa de aprendizado 1e-3, 3e-4, 1e-4 · clipping 1,0, 0,1 · escala da identidade 1,0, 0,9 |
| RNN e GRU | taxa de aprendizado 1e-3, 3e-3, 3e-4 · dropout 0, 0,2 · 1 ou 2 camadas |

- **Escolha:** em cada rodada, a configuração de menor loss de **validação** daquela rodada. O teste não participa. Não
  há uma configuração única, porque a validação de uma seed contém amostras do teste de outra.
- **Divisões:** as mesmas de A7 (20 seeds; 25 rodadas por família; 20 seeds sem blocos, sem o Transformer).
- **Teste:** o de A4, com Holm em cada protocolo.

**Desempenho** (média ± desvio-padrão entre rodadas; "padrão" é a configuração de A7)

| Protocolo | Modelo | Acurácia balanceada, padrão | Acurácia balanceada, ajustado | AUC, padrão | AUC, ajustado |
|---|---|---|---|---|---|
| Principal | GRU | 0,946 ± 0,015 | 0,955 ± 0,013 | 0,983 ± 0,007 | 0,988 ± 0,006 |
| Principal | RNN | 0,941 ± 0,022 | 0,948 ± 0,015 | 0,972 ± 0,014 | 0,977 ± 0,008 |
| Principal | Transformer | 0,929 ± 0,026 | 0,945 ± 0,015 | 0,973 ± 0,014 | 0,983 ± 0,007 |
| Principal | IRNN | 0,895 ± 0,034 | 0,908 ± 0,021 | 0,952 ± 0,027 | 0,961 ± 0,017 |
| Por família | GRU | 0,841 ± 0,075 | 0,882 ± 0,059 | 0,923 ± 0,043 | 0,950 ± 0,026 |
| Por família | RNN | 0,838 ± 0,077 | 0,857 ± 0,085 | 0,895 ± 0,079 | 0,906 ± 0,075 |
| Por família | Transformer | 0,833 ± 0,072 | 0,857 ± 0,060 | 0,927 ± 0,043 | 0,946 ± 0,025 |
| Por família | IRNN | 0,775 ± 0,080 | 0,796 ± 0,096 | 0,860 ± 0,073 | 0,875 ± 0,081 |
| Sem blocos (1.024 passos) | GRU | 0,938 ± 0,022 | 0,946 ± 0,015 | 0,975 ± 0,015 | 0,985 ± 0,013 |
| Sem blocos (1.024 passos) | RNN | 0,819 ± 0,047 | 0,864 ± 0,026 | 0,906 ± 0,039 | 0,940 ± 0,018 |
| Sem blocos (1.024 passos) | IRNN | 0,806 ± 0,072 | 0,874 ± 0,042 | 0,876 ± 0,058 | 0,934 ± 0,033 |

**Testes** (diferença A − B em pontos; para a AUC, 1 ponto = 0,01)

| Protocolo | Métrica | A × B | Diferença | IC 95% corrigido | A melhor em | p corrigido | p com Holm |
|---|---|---|---|---|---|---|---|
| Principal | Acurácia balanceada | Transformer ajustado × GRU ajustada | −1,0 | −3,1 a 1,1 | 6 de 20 | 0,333 | 1,00 |
| Principal | Acurácia balanceada | IRNN ajustada × RNN ajustada | −3,9 | −6,7 a −1,2 | 0 de 20 | 0,007 | 0,054 |
| Principal | Acurácia balanceada | Transformer ajustado × Transformer padrão | 1,6 | −1,5 a 4,7 | 11 de 20 | 0,294 | 1,00 |
| Principal | Acurácia balanceada | IRNN ajustada × IRNN padrão | 1,3 | −2,6 a 5,3 | 14 de 20 | 0,487 | 1,00 |
| Principal | AUC | Transformer ajustado × GRU ajustada | −0,5 | −1,3 a 0,3 | 5 de 20 | 0,192 | 1,00 |
| Principal | AUC | IRNN ajustada × RNN ajustada | −1,6 | −3,5 a 0,3 | 2 de 20 | 0,092 | 0,64 |
| Principal | AUC | Transformer ajustado × Transformer padrão | 1,0 | −0,5 a 2,4 | 13 de 20 | 0,180 | 1,00 |
| Principal | AUC | IRNN ajustada × IRNN padrão | 0,9 | −1,6 a 3,4 | 12 de 20 | 0,466 | 1,00 |
| Por família | Acurácia balanceada | Transformer ajustado × GRU ajustada | −2,5 | −10,2 a 5,2 | 6 de 25 | 0,504 | 1,00 |
| Por família | Acurácia balanceada | IRNN ajustada × RNN ajustada | −6,0 | −19,9 a 7,8 | 5 de 25 | 0,378 | 1,00 |
| Por família | Acurácia balanceada | Transformer ajustado × Transformer padrão | 2,4 | −6,3 a 11,2 | 14 de 25 | 0,575 | 1,00 |
| Por família | Acurácia balanceada | IRNN ajustada × IRNN padrão | 2,1 | −6,0 a 10,1 | 14 de 25 | 0,602 | 1,00 |
| Por família | AUC | Transformer ajustado × GRU ajustada | −0,4 | −4,5 a 3,6 | 9 de 25 | 0,821 | 1,00 |
| Por família | AUC | IRNN ajustada × RNN ajustada | −3,2 | −13,8 a 7,5 | 7 de 25 | 0,545 | 1,00 |
| Por família | AUC | Transformer ajustado × Transformer padrão | 1,9 | −2,7 a 6,4 | 14 de 25 | 0,405 | 1,00 |
| Por família | AUC | IRNN ajustada × IRNN padrão | 1,5 | −5,1 a 8,1 | 13 de 25 | 0,642 | 1,00 |
| Sem blocos | Acurácia balanceada | IRNN ajustada × RNN ajustada | 1,0 | −4,3 a 6,3 | 11 de 20 | 0,706 | 1,00 |
| Sem blocos | Acurácia balanceada | IRNN ajustada × GRU ajustada | −7,2 | −11,8 a −2,5 | 1 de 20 | 0,004 | **0,026** |
| Sem blocos | Acurácia balanceada | IRNN ajustada × IRNN padrão | 6,8 | −1,9 a 15,6 | 14 de 20 | 0,119 | 0,44 |
| Sem blocos | AUC | IRNN ajustada × RNN ajustada | −0,6 | −5,0 a 3,7 | 11 de 20 | 0,765 | 1,00 |
| Sem blocos | AUC | IRNN ajustada × GRU ajustada | −5,1 | −9,2 a −1,0 | 1 de 20 | 0,017 | 0,087 |
| Sem blocos | AUC | IRNN ajustada × IRNN padrão | 5,8 | −1,4 a 13,0 | 14 de 20 | 0,111 | 0,44 |

**Leitura.**

1. **O ajuste melhorou as médias dos quatro modelos em todos os protocolos testados**, inclusive as da RNN e da GRU. Para o
   Transformer e a IRNN, os dois testados contra a própria versão padrão, o ganho não é significativo.
2. **O Transformer ajustado chegou perto, mas não passou a GRU ajustada.** Na divisão principal, foi de 0,929 para 0,945,
   perto da GRU padrão (0,946). A GRU também subiu, para 0,955. A diferença (1,0 ponto; 2,5 por família) não é
   significativa. Sem ajustar a GRU, a conclusão seria um empate na divisão principal.
3. **A IRNN continuou atrás da RNN com 64 passos**: 3,9 pontos a menos, pior nas 20 seeds, com p = 0,054 após o
   ajuste, pouco acima do limite.
4. **Com 1.024 passos, o ajuste resolveu a divergência da IRNN, mas não a levou ao nível da GRU.** As 26 divergências (em 240
   treinos) ocorreram todas com taxa 1e-3; com taxas menores não houve nenhuma, e nenhum modelo escolhido divergiu. A
   acurácia balanceada subiu de 0,806 para 0,874, parecida com a da RNN ajustada (0,864). A GRU ajustada ficou 7,2
   pontos acima (p = 0,026). Na AUC, a vantagem de 5,1 pontos não é significativa após o ajuste (p = 0,087).
5. **A vantagem da GRU em sequências longas resistiu ao ajuste**, embora menor que em A7 (13,3 pontos). Isso reforça a
   explicação pelas portas, mas não a isola: a GRU também tem mais parâmetros.

**Para o texto.** "Após uma busca de hiperparâmetros com o mesmo número de tentativas para cada modelo, o Transformer e a
IRNN não superaram a GRU e a RNN. Em sequências de 1.024 passos, a GRU manteve acurácia balanceada
significativamente maior que a da IRNN." Evitar "o ajuste melhorou significativamente" e "a GRU é superior ao Transformer".

**Limitações.**

- **A busca é pequena, e a melhor taxa ficou na borda.** A GRU escolheu 3e-3, a maior testada, em 52 de 65 rodadas, e a
  RNN, em 39 de 65. A IRNN escolheu 1e-3, também a maior da sua grade, em 42 de 65. Taxas maiores podem ser melhores.
- As grades são diferentes: têm o mesmo número de tentativas, mas não os mesmos valores. Tamanho da rede, número de
  cabeças, aquecimento da taxa e *weight decay* não foram buscados, nem houve pré-treino do Transformer.
- A mesma validação decide o early stopping e a configuração, e é pequena (cerca de 280 amostras na divisão
  principal). A escolha é ruidosa e varia entre rodadas.
- **O acaso do treino pesa.** A GRU padrão por família fez 0,864 em A7 e 0,841 aqui, com os mesmos dados e
  hiperparâmetros: só a ordem dos lotes mudou. São 2,3 pontos, da ordem das diferenças entre modelos.
- Uma rodada por família da IRNN ajustada ficou em 0,500 de acurácia balanceada; foi mantida na média.
- A LSTM, as bidirecionais e o Random Forest não foram ajustados. Os números ajustados daqui não devem ser comparados
  com os deles em A6 e A7.

**Reproduzir:** `python analises/ajuste_hiperparametros.py --workers 8` (a partir de `experimento/`, ambiente `torch`;
cerca de 2h30). Cada tarefa é salva ao terminar e a execução retoma de onde parou.

### A9. Os modelos funcionam no conjunto de teste novo do grupo (2024)?

**Motivação.** Todas as análises anteriores avaliam amostras da mesma coleta usada no treino. O *Ransomware Combined
Structural Feature Dataset* (DOI 10.17632/yzhcvn7sj5.3), do mesmo grupo de pesquisa, traz um conjunto de teste à
parte, com famílias que não estão no original. Ele permite medir o que acontece com arquivos de outra coleta.

**Como foi testado.**

- `experimento/analises/extrair_teste_2024.py` lê os 1.024 primeiros bytes dos executáveis direto do ZIP, em memória. Controle: as
  2.157 amostras de treino extraídas assim são idênticas, byte a byte, às do CSV original.
- Das 518 amostras de teste, saíram 123 cópias internas e 1 goodware igual a um do treino. Ficaram **394: 124
  goodwares e 270 ransomwares de 15 famílias novas**.
- `experimento/analises/teste_externo_2024.py` treina só com o conjunto original (seeds 42–61, configuração proposta, limiar 0,5)
  e avalia no teste interno e no novo. Nada foi ajustado com o conjunto novo.
- Intervalos de 95% no conjunto novo por *bootstrap*, com as famílias de ransomware como unidade. Não há correção
  por múltiplas comparações.
- Exploração dos dados em `experimento/analises/exploracao_teste_2024.ipynb`. Saídas em `results/analises/teste_externo_2024/`.

**Desempenho** (média de 20 seeds; queda em pontos)

| Modelo | Acurácia balanceada: interno | Novo | Queda | Recall novo | Especificidade nova | AUC nova |
|---|---|---|---|---|---|---|
| Random Forest | 0,951 | **0,866** | 8,5 | 0,901 | 0,831 | 0,935 |
| BiGRU | 0,944 | 0,855 | 8,9 | 0,833 | 0,877 | **0,943** |
| GRU | 0,946 | 0,830 | 11,6 | 0,843 | 0,817 | 0,915 |
| BiLSTM | 0,941 | 0,824 | 11,7 | 0,808 | 0,839 | 0,902 |
| Regressão logística | 0,927 | 0,805 | 12,2 | 0,813 | 0,798 | 0,891 |
| RNN | 0,941 | 0,797 | 14,4 | 0,842 | 0,753 | 0,882 |
| Transformer | 0,929 | 0,794 | 13,5 | 0,782 | 0,806 | 0,875 |
| LSTM | 0,933 | 0,777 | 15,6 | 0,801 | 0,754 | 0,864 |
| IRNN | 0,895 | 0,685 | 21,0 | 0,704 | 0,665 | 0,749 |

**Diferenças no conjunto novo** (IC 95%, em pontos)

| A − B | Acurácia balanceada | AUC |
|---|---|---|
| Random Forest − RNN | 0,9 a 12,4 | 1,0 a 9,5 |
| GRU − RNN | −0,8 a 7,4 | 0,7 a 6,0 |
| Random Forest − GRU | −0,7 a 7,2 | −1,3 a 5,1 |

**Leitura.**

1. **Todos os modelos perdem desempenho**, entre 8,5 e 21 pontos de acurácia balanceada. O teste interno é otimista
   para arquivos de outra coleta.
2. **Modelos próximos no teste interno se separam no novo.** RNN, GRU e Random Forest ficam a 1 ponto um do
   outro no interno e a 7 no novo. O Random Forest supera a RNN; contra a GRU, o intervalo inclui zero.
3. **Parte da especificidade vem de goodwares quase iguais aos do treino.** 50 dos 124 estão a até 16 bytes de uma
   amostra original. Neles, a especificidade do Random Forest é 99,4%; nos outros 74, 72,0%. Na RNN, 95,6% e 61,6%.
4. **O viés de 64 bits (A1) não impediu a detecção.** O recall em ransomware de 64 bits foi 0,938 no Random Forest
   e 0,865 na GRU, contra 0,885 e 0,834 em 32 bits. RNN e Transformer fazem o contrário: 0,754 e 0,673 em
   64 bits, contra 0,879 e 0,829.
5. **O erro se concentra em poucas famílias.** O Random Forest detecta 95% ou mais em 11 das 15, mas só 53% da Lorenz
   (a RNN detecta 96%) e 71% da BlackBasta. Quantum tem só 3 amostras.

**Para o texto.** "Avaliados em um conjunto independente, com 15 famílias ausentes do treino, todos os modelos perderam
desempenho. O Random Forest teve a maior acurácia balanceada média (0,866) e a BiGRU, a maior AUC (0,943)." Evitar
"a BiGRU é a melhor rede": ela não estava nas comparações previstas.

**Limitações.**

- São 394 amostras, com 124 goodwares e famílias pequenas (2 a 49 amostras).
- Mudam ao mesmo tempo as famílias, a época e a origem dos goodwares. A queda não pode ser atribuída a uma só causa.
- Os conjuntos são do mesmo grupo e parte dos goodwares é quase igual; não é uma validação totalmente externa (P12).
- O conjunto novo já foi visto. Se for usado para escolher configuração, deixa de servir como teste.
- GRU e LSTM diferem um pouco de A6 e A7 no teste interno porque aqui cada rede tem seu próprio gerador de lotes.

**Reproduzir:** `python analises/extrair_teste_2024.py "caminho/do/arquivo.zip"` (ambiente `base`), depois
`python analises/teste_externo_2024.py` (ambiente `torch`), e então executar o notebook.

### A10. Os zeros do fim da janela atrapalham as redes? (704 × 1.024 bytes)

**Motivação.** Boa parte da janela de 1.024 bytes é preenchimento com zeros, principalmente no fim. Com a média dos
passos (D4), esses blocos entram no resumo da sequência. A pergunta é se retirar o fim da janela melhora as redes.

**Como foi testado.** `experimento/analises/zeros_finais.py` repete A9 só com os 704 primeiros bytes (44 passos em vez de 64), com
as mesmas amostras, divisões e seeds (42–61). RNN, LSTM e GRU na configuração proposta; Random Forest e regressão
logística só como descrição. Teste pareado de A4 no conjunto interno, com Holm sobre 6 hipóteses, definido antes de
rodar. O conjunto de 2024 é só descritivo. Saídas em `results/analises/zeros_finais/`.

**Resultado** (média de 20 seeds; diferença 704 − 1.024 em pontos)

| Modelo | Interno: 1.024 | Interno: 704 | Diferença (IC 95%) | AUC interna: diferença (IC 95%) | Novo: 1.024 | Novo: 704 |
|---|---|---|---|---|---|---|
| RNN | 0,941 | 0,948 | 0,8 (−1,4 a 3,0) | 0,8 (−0,3 a 1,9) | 0,797 | 0,790 |
| LSTM | 0,933 | 0,941 | 0,8 (−0,9 a 2,4) | 0,3 (−1,2 a 1,8) | 0,777 | 0,756 |
| GRU | 0,946 | 0,951 | 0,5 (−0,8 a 1,7) | 0,0 (−0,6 a 0,6) | 0,830 | 0,829 |
| *Random Forest* | *0,951* | *0,951* | *0,0* | *0,0* | *0,866* | *0,867* |
| *Regressão logística* | *0,927* | *0,922* | *−0,5* | *−0,3* | *0,805* | *0,788* |

As colunas sem indicação são de acurácia balanceada. Nenhuma das seis diferenças é significativa (p com Holm ≥ 0,87).

**O corte não tira só zeros.** Dos arquivos originais, 50,2% dos goodwares e 32,1% dos ransomwares têm algum byte
diferente de zero depois do byte 704. No conjunto novo, são 39,5% e 47,4%.

**Leitura.**

1. **Não há evidência de que o fim da janela atrapalhe.** No teste interno, as redes subiram de 0,5 a 0,8 ponto em média,
   dentro do ruído.
2. **No conjunto novo não houve ganho médio de acurácia balanceada nas redes:** a GRU e a RNN quase não mudaram e a
   LSTM caiu 2,1 pontos. Os zeros finais não parecem explicar a queda vista em A9.
3. **O Random Forest praticamente não mudou**, sinal de que os bytes finais pouco acrescentam a ele.

**Decisão.** Manter os 1.024 bytes, que também é o formato do dataset e dos trabalhos anteriores.

**Para o texto.** "Reduzir a entrada de 1.024 para 704 bytes não alterou de forma significativa o desempenho das redes."
Evitar "os zeros não afetam as redes": o corte fixo também removeu conteúdo, e ausência de significância não prova
equivalência.

**Limitações.**

- O teste mede o efeito de encurtar a janela, não o dos zeros isolados. Para isolá-los, seria preciso ignorar em cada
  arquivo só o preenchimento final (máscara no *pooling*).
- Foi testado um único ponto de corte.

**Reproduzir:** `python analises/zeros_finais.py`, depois de A9 (ambiente `torch`).

### A11. Vale mais dar ao modelo os campos do cabeçalho do que os bytes crus? (P11)

**Motivação.** RNN, GRU e Random Forest recebem os mesmos 1.024 bytes crus e ficam próximos no teste interno (A6). Faltava saber quanto
desse desempenho depende da **representação**: o mesmo Random Forest, com os campos do cabeçalho já interpretados.

**Como foi testado.** `experimento/analises/campos_decodificados.py`, com o leitor de `src/pe_fields.py`. Comparações, métricas e testes
foram fixados no script antes de rodar. Saídas em `results/analises/campos_decodificados/`.

- **Entrada:** 41 campos por arquivo (datas, versões, tamanhos, permissões, diretórios, seções), lidos dos mesmos 1.024
  bytes. O Random Forest é o de D6, sem ajuste.
- **Variante sem origem** (só descritiva): tira `linker`, `linker_major`, `timestamp`, `dll_characteristics`, `os_major` e
  `subsystem_major`, ligados à marca do Windows (A2).
- **Protocolos:** as 20 divisões de A6, as 25 rodadas por família de A5, o conjunto de 2024 de A9 e o teste de fonte nova
  de A2 (T4), agora com 20 seeds.
- **Testes:** t pareado de A4 com Holm sobre 6 hipóteses por protocolo; no conjunto de 2024, o *bootstrap* de A9.

**Acurácia balanceada** (média ± desvio-padrão entre rodadas)

| Modelo | Interno | Famílias nunca vistas | Conjunto de 2024 | Fonte nova de goodware |
|---|---|---|---|---|
| Random Forest, **campos** | **0,986 ± 0,005** | **0,960 ± 0,037** | **0,944 ± 0,016** | 0,509 ± 0,000 |
| Random Forest, campos sem origem | 0,979 ± 0,008 | 0,936 ± 0,038 | 0,931 ± 0,015 | 0,546 ± 0,036 |
| Random Forest, bytes | 0,951 ± 0,012 | 0,812 ± 0,092 | 0,866 ± 0,025 | 0,521 ± 0,011 |
| GRU | 0,944 ± 0,015 | 0,864 ± 0,065 | 0,830 ± 0,048 | — |
| RNN | 0,941 ± 0,022 | 0,838 ± 0,077 | 0,797 ± 0,042 | — |

A AUC do Random Forest com campos é 0,999 no interno, 0,997 por família e 0,994 no conjunto de 2024.

**Diferenças de acurácia balanceada** (campos − outro modelo, em pontos)

| Comparação | Interno (IC 95%; p com Holm) | Famílias (IC 95%; p com Holm) | Conjunto de 2024 (IC 95%) |
|---|---|---|---|
| × Random Forest, bytes | 3,5 (2,2 a 4,9; **< 0,001**) | 14,8 (4,2 a 25,4; **0,041**) | 3,4 a 13,1 |
| × GRU | 4,2 (2,6 a 5,9; **< 0,001**) | 9,6 (1,2 a 18,0; 0,054) | 7,9 a 15,6 |
| × RNN | 4,6 (2,4 a 6,7; **< 0,001**) | 12,2 (3,9 a 20,5; **0,035**) | 10,8 a 18,6 |

Na AUC, as três diferenças são significativas no interno. Por família, só contra o Random Forest com bytes (p = 0,041);
contra GRU e RNN, p = 0,053 e 0,054.

**Leitura.**

1. **A representação pesa mais que o algoritmo.** Trocar bytes por campos, com o mesmo Random Forest, rende 3,5 pontos no
   teste interno, enquanto RNN, GRU e Random Forest com bytes diferem em cerca de 1 ponto.
2. **O ganho é maior onde os bytes falham:** 14,8 pontos com famílias nunca vistas e 7,8 no conjunto de 2024. Uma explicação
   provável é que o campo está sempre na mesma coluna, enquanto o byte muda de posição conforme o `e_lfanew`.
3. **Os campos não resolvem o viés de origem.** Treinado só com goodwares do Windows, o modelo chama de ransomware 98% dos
   goodwares de outras fontes. Com bytes, 95%. O limite aqui é a composição do dataset, não a representação.
4. **O ganho não depende só da marca do Windows.** Sem os seis campos ligados a ela, o desempenho cai de 0,7 a 2,4 pontos e
   continua acima dos bytes nos três protocolos. Outros campos (`checksum`, assinatura digital) também podem registrar a origem.

**Para o texto.** "Com os mesmos 1.024 bytes, um Random Forest sobre 41 campos interpretados superou os modelos que recebem
os bytes crus no teste interno e no conjunto de 2024." Com famílias novas, a diferença para a GRU não é significativa após o
ajuste. Evitar "redes neurais são piores": nenhuma rede recebeu os campos.

**Limitações.**

- A direção do resultado já era conhecida: a exploração (`exploracao_dados.ipynb`, 7.2, e `exploracao_teste_2024.ipynb`) tinha
  comparado campos e bytes nos dois conjuntos.
- Os campos e a lista de nomes comuns de seções foram definidos olhando o dataset inteiro, inclusive amostras de teste.
- O conjunto de 2024 tem goodwares quase iguais aos do treino (A9).

**Reproduzir:** `python analises/campos_decodificados.py`, depois de A5, A6 e A9 (ambiente `torch`).

### A12. Em que partes do cabeçalho os modelos se apoiam? (P6)

**Motivação.** Saber se os modelos usam partes do cabeçalho que fazem sentido e se a RNN olha para as mesmas que o Random
Forest. A proposta original era só para o Random Forest; RNN e GRU entraram porque são o foco do trabalho.

**Como foi testado.** `experimento/analises/importancia_bytes.py`, nas 20 divisões de A6. Os modelos foram treinados de novo e repetem
exatamente as métricas de A6. Saídas em `results/analises/importancia_bytes/`; figura na seção 6 de `experimento/analises/resultados_TCC_ransomwares.ipynb`.

- **Impureza:** importância de cada byte no Random Forest.
- **Permutação:** com o modelo treinado, embaralha um bloco de 16 bytes entre as amostras do teste e mede a queda da AUC (10
  sorteios por divisão). Vale para Random Forest, RNN e GRU. O bloco é o passo recorrente (D3).
- Cada posição é traduzida para a região do PE que a ocupa em cada arquivo, porque o cabeçalho muda de lugar.

**Importância por região no Random Forest** (impureza)

| Região | Importância | Parte dos bytes | Razão |
|---|---|---|---|
| Stub DOS e *Rich header* | 31,6% | 15,8% | 2,0 |
| Tabela de seções | 22,5% | 20,7% | 1,1 |
| Cabeçalho opcional | 17,1% | 9,8% | 1,7 |
| Diretórios de dados | 14,2% | 12,5% | 1,1 |
| Após a tabela de seções | 7,7% | 32,6% | 0,2 |
| Assinatura PE e COFF | 5,3% | 2,3% | 2,3 |
| Cabeçalho DOS | 1,7% | 6,2% | 0,3 |

**Queda da AUC ao embaralhar blocos** (média de 20 divisões)

| | Random Forest | RNN | GRU |
|---|---|---|---|
| Maior queda em um bloco (pontos) | 0,2 (bytes 224–239) | 2,7 (bytes 304–319) | 1,4 (bytes 304–319) |
| Parte da queda total nos bytes 128–383 | 58% | 87% | 96% |
| Parte da queda total nos bytes 272–335 | 17% | 43% | 41% |
| Parte da queda total depois do byte 704 | 3% | 1% | 0,2% |

**Leitura.**

1. **As redes se concentram no miolo do cabeçalho.** Nos bytes 272–335, onde está mais de 40% da queda da RNN e da GRU, 85% do
   conteúdo é cabeçalho opcional, a região com versões, tamanhos, *checksum* e permissões.
2. **O Random Forest espalha a decisão.** Nenhum bloco custa mais de 0,2 ponto de AUC, e ele usa também a tabela de seções. A
   RNN depende mais de poucos trechos, o que é compatível com a queda maior dela no conjunto de 2024 (A9), mas não a prova.
3. **O byte isolado mais importante é o 60 (`e_lfanew`)**, que diz onde começa o cabeçalho PE. Vários dos seguintes ficam no
   *Rich header*, que registra as ferramentas de compilação. Isso reforça o alerta de A2: parte do sinal é a origem do arquivo.
4. **O fim da janela quase não é usado**, coerente com A10.
5. **No Random Forest de A11, nenhum campo é indispensável:** embaralhar um por vez custa no máximo 0,2 ponto de AUC
   (`timestamp`). Na acurácia balanceada, os maiores são a presença de recursos (1,0) e de assinatura digital (0,5).

**Para o texto.** "Nas redes, as maiores quedas ocorreram ao embaralhar os blocos em que costuma estar o cabeçalho opcional."
Evitar "a rede aprendeu o campo X": o bloco mistura campos diferentes conforme o arquivo.

**Limitações.**

- Queda pequena não quer dizer informação inútil: blocos e campos são redundantes, e o modelo compensa um com o outro.
- Embaralhar um bloco cria cabeçalhos que não existem, e os modelos podem reagir a isso.
- A impureza é calculada no treino e favorece bytes com muitos valores distintos, como os do *Rich header*.
- É uma análise descritiva, sem teste estatístico.

**Reproduzir:** `python analises/importancia_bytes.py`, depois de A6 (ambiente `torch`).

### A13. O ganho do *embedding* vem da representação ou de ter mais parâmetros? (P6b)

**Motivação.** Em A4, tirar o *embedding* custou 8,8 pontos à RNN, mas também reduziu os parâmetros de 14.529 para 5.313.

**Como foi testado.** `experimento/analises/capacidade_embedding.py` cruza as duas coisas, mudando o tamanho do estado oculto: 4
configurações × 20 seeds (42–61), com a mesma divisão para todas. Comparações e teste foram fixados antes de rodar: t pareado de
A4, com Holm sobre 8 hipóteses (4 comparações × 2 métricas). Saídas em `results/analises/capacidade_embedding/`.

O limite subiu de 100 para 300 épocas, com a mesma parada antecipada, para não prejudicar o byte escalar, que treina mais
devagar. Nenhuma execução passou de 130 épocas.

| Configuração | Estado oculto | Parâmetros | Acurácia balanceada | AUC |
|---|---|---|---|---|
| Byte escalar, pequena | 64 | 5.313 | 0,852 ± 0,036 | 0,916 ± 0,023 |
| *Embedding*, pequena | 21 | 5.241 | 0,935 ± 0,017 | 0,963 ± 0,015 |
| Byte escalar, grande | 112 | 14.673 | 0,867 ± 0,026 | 0,926 ± 0,019 |
| *Embedding*, grande (proposta) | 64 | 14.529 | **0,941 ± 0,022** | **0,972 ± 0,014** |

| Comparação (acurácia balanceada) | Diferença (pontos) | IC 95% | p com Holm |
|---|---|---|---|
| *Embedding* × escalar, modelos grandes | 7,3 | 3,8 a 10,9 | **0,003** |
| *Embedding* × escalar, modelos pequenos | 8,3 | 4,3 a 12,2 | **0,002** |
| Grande × pequena, com byte escalar | 1,5 | −1,5 a 4,5 | 0,81 |
| Grande × pequena, com *embedding* | 0,5 | −1,6 a 2,6 | 0,81 |

Na AUC a conclusão é a mesma: só as duas comparações de representação são significativas (p = 0,008 e 0,017).

**Leitura.**

1. **O ganho vem da representação.** Com número parecido de parâmetros, o *embedding* rende de 7 a 8 pontos a mais.
2. **Não há evidência de ganho por ter mais parâmetros** nesta faixa. Com *embedding*, uma RNN com cerca de um terço dos parâmetros
   fica a 0,5 ponto da proposta.

**Para o texto.** "Com número de parâmetros equivalente, a RNN com *embedding* superou a que recebe o byte como valor escalar,
o que indica que o ganho vem da representação, e não do tamanho do modelo."

**Limitações.** Vale só para a RNN e para esta faixa de tamanhos. O *embedding* também aumenta a entrada de cada passo (de 16 para
128 valores); o teste iguala o total de parâmetros, não a forma como eles se distribuem.

**Reproduzir:** `python analises/capacidade_embedding.py` (ambiente `torch`).

### A14. A CNN do grupo supera as redes recorrentes? (P13)

**Motivação.** Moreira, Moreira e Sales Jr. (2023) tratam os mesmos 1.024 bytes como imagem e publicam 98,20% de acurácia neste
dataset. O número não é comparável com os daqui: mudam a divisão, o critério de parada e, provavelmente, as duplicatas.

**Como foi testado.** `experimento/analises/comparacao_cnn.py` treina a CNN (*Xception ColSeq*, `src/cnn.py`) e as redes recorrentes nas mesmas
amostras. Cenários, comparações e testes foram fixados no script antes de rodar. Saídas em `results/analises/comparacao_cnn/`.

- **CNN:** reimplementação a partir do artigo, com o mesmo número de parâmetros treináveis da Xception do Keras (20.809.001) e
  as configurações de P13.
- **Critério do TCC:** perda de validação, paciência 15, até 100 épocas, melhor época restaurada (D5).
- **Critério do artigo:** acurácia de treino, paciência 10, variação mínima 0,001, até 35 épocas, pesos da última época.
- **Otimizador:** cada rede mantém o seu nos dois critérios (Adam com clipping nas recorrentes, Adamax na CNN).
- **Cenários:** as 20 divisões de A6 com cada critério, também avaliadas no conjunto de 2024 (A9); as 25 rodadas por família
  de A5, com o critério do TCC; e o protocolo do artigo (10 partes estratificadas, critério do artigo), com e sem duplicatas.
- **Testes:** t pareado de A4, com Holm sobre 6 hipóteses por cenário (CNN × RNN, GRU e Random Forest; acurácia balanceada e
  AUC). No conjunto de 2024, o *bootstrap* de A9.

**Desvio em relação ao artigo.** O *momentum* do BatchNorm é 0,9, e não 0,99 (padrão do Keras). Com 0,99 e cerca de 40 lotes por
época, a rede erra fora do modo de treino até perto da 18ª época, inclusive nas amostras de treino, e o critério do TCC a
interromperia antes. Conferência: em 10 rodadas do protocolo do artigo, as duas versões deram a mesma classe a todas as amostras.

**1. Acurácia balanceada, sem duplicatas** (média ± desvio-padrão entre rodadas)

| Modelo | Interno, critério do TCC | Interno, critério do artigo | Conjunto de 2024, critério do TCC | Famílias nunca vistas, critério do TCC |
|---|---|---|---|---|
| **CNN** | **0,967 ± 0,014** | **0,971 ± 0,010** | **0,904 ± 0,029** | **0,909 ± 0,051** |
| Random Forest | 0,951 ± 0,012 | 0,951 ± 0,012 | 0,866 ± 0,025 | 0,812 ± 0,092 |
| GRU | 0,946 ± 0,015 | 0,942 ± 0,014 | 0,830 ± 0,048 | 0,864 ± 0,065 |
| RNN | 0,941 ± 0,022 | 0,924 ± 0,029 | 0,797 ± 0,042 | 0,838 ± 0,077 |
| LSTM | 0,933 ± 0,019 | 0,937 ± 0,016 | 0,777 ± 0,066 | 0,827 ± 0,067 |

O Random Forest não tem critério de parada. A AUC da CNN com o critério do TCC é 0,995 no interno, 0,965 em 2024 e 0,981 por família.

**2. Diferenças da CNN** (CNN − outro modelo, em pontos; IC 95% e p com Holm)

| Cenário | Métrica | × RNN | × GRU | × Random Forest |
|---|---|---|---|---|
| Interno, critério do TCC | Acurácia balanceada | 2,6 (0,3 a 5,0; 0,12) | 2,1 (0,0 a 4,2; 0,15) | 1,6 (0,0 a 3,2; 0,15) |
| Interno, critério do TCC | AUC | 2,3 (0,9 a 3,7; **0,014**) | 1,2 (0,3 a 2,0; **0,049**) | 0,3 (−0,1 a 0,7; 0,17) |
| Interno, critério do artigo | Acurácia balanceada | 4,8 (1,6 a 7,9; **0,014**) | 2,9 (1,8 a 4,1; **< 0,001**) | 2,0 (0,7 a 3,4; **0,014**) |
| Interno, critério do artigo | AUC | 2,8 (1,3 a 4,4; **0,005**) | 2,2 (1,2 a 3,3; **0,002**) | 0,4 (0,1 a 0,8; **0,018**) |
| Famílias, critério do TCC | Acurácia balanceada | 7,2 (−1,5 a 15,8; 0,33) | 4,6 (−5,3 a 14,4; 0,35) | 9,7 (−0,3 a 19,8; 0,33) |
| Famílias, critério do TCC | AUC | 8,6 (−0,6 a 17,8; 0,33) | 4,7 (−0,1 a 9,4; 0,33) | 2,0 (−0,5 a 4,4; 0,33) |
| 2024, critério do TCC (*bootstrap*) | Acurácia balanceada | 6,2 a 15,3 | 5,1 a 10,2 | 0,4 a 8,6 |
| 2024, critério do TCC (*bootstrap*) | AUC | 5,9 a 11,2 | 3,4 a 7,6 | 0,6 a 6,4 |

Os intervalos não têm o ajuste de Holm. No protocolo do artigo, as 12 comparações (com e sem duplicatas) são significativas, a favor
da CNN.

**3. Protocolo do artigo** (3 repetições de 10 partes; acurácia e F1 em %)

| Modelo | Publicado: acurácia / F1 | Com duplicatas: acurácia / F1 | Sem duplicatas: acurácia / F1 | Queda da acurácia balanceada (pontos) |
|---|---|---|---|---|
| CNN | 98,20 / 98,12 | 98,10 / 98,01 | 97,71 / 97,09 | 0,4 |
| Random Forest | 96,51 / 96,35 | 96,61 / 96,47 | 95,69 / 94,55 | 1,0 |
| GRU | — | 96,62 / 96,44 | 95,48 / 94,23 | 1,3 |
| LSTM | — | 96,41 / 96,25 | 95,06 / 93,65 | 1,7 |
| RNN | — | 95,60 / 95,42 | 94,61 / 93,22 | 1,0 |

Com as duplicatas, 18% das amostras de teste têm uma cópia idêntica no treino: 37% dos ransomwares e 1% dos goodwares.

**Leitura.**

1. **A reimplementação repete o artigo.** Com as duplicatas, a CNN fica a cerca de 0,1 ponto da acurácia e do F1 publicados. O
   Random Forest também. O artigo não informa se as duplicatas foram removidas.
2. **A CNN tem a maior média nos cinco cenários e no conjunto de 2024.** Com o critério do TCC, a vantagem em acurácia
   balanceada no teste interno (1,6 a 2,6 pontos) não é significativa após o ajuste; em AUC, é contra RNN e GRU.
3. **No conjunto de 2024 a vantagem cresce:** 10,7 pontos sobre a RNN, 7,4 sobre a GRU e 3,8 sobre o Random Forest, com
   intervalos que excluem o zero.
4. **O critério de parada não muda a ordem entre a CNN e os demais.** No teste interno, trocá-lo altera a acurácia balanceada média em
   até 0,5 ponto na CNN, na GRU e na LSTM. A RNN perde 1,7 ponto com o critério do artigo.
5. **As duplicatas inflam todos os modelos, mas não explicam a vantagem da CNN.** Ela é a que menos perde sem elas (0,4 ponto).
6. **Com famílias nunca vistas, nada é significativo,** embora a CNN tenha a maior média. Ela detecta cerca de 50% de Makop,
   MountLocker e Thanos, as três famílias difíceis do artigo. Na Thanos, a GRU detecta 81% e a RNN, 28%.
7. **Os campos interpretados (A11) continuam com médias maiores** que as da CNN: 0,986 no interno, 0,960 por família e 0,944 em
   2024. Essa comparação é só descritiva.

**Para o texto.** "Nas mesmas amostras e com o mesmo critério de parada, a CNN teve desempenho médio superior ao das redes
recorrentes. No teste interno, a diferença foi significativa em AUC, mas não em acurácia balanceada; no conjunto de 2024, os intervalos
das duas métricas excluíram o zero." Evitar "imagem é melhor que sequência": as redes também diferem em tamanho e arquitetura. Evitar
também escolher o critério do artigo só porque ele dá mais resultados significativos.

**Limitações.**

- **Tamanho muito diferente:** 20,8 milhões de parâmetros na CNN, contra 14.529 na RNN e 39.361 na GRU. O experimento não separa o
  efeito da imagem do efeito da capacidade. O treino da CNN leva cerca de 150 s; o das recorrentes, menos de 10 s.
- São 3 repetições das 10 partes (o artigo fez 10), e o teste do artigo com uma família por vez não foi repetido.
- O *momentum* do BatchNorm foi escolhido olhando o treino e a validação das seeds 42 e 43 e uma parte de teste do protocolo do artigo.
- O artigo não informa a normalização dos pixels nem a escala das cores; aqui, pixels de 0 a 1 e escala fixa de 0 a 255. A CNN
  foi treinada com precisão mista.
- Valem as limitações de A9 para o conjunto de 2024 e as de A5 para as famílias.

**Reproduzir:** `python analises/comparacao_cnn.py`, depois de A5 e A9 (ambiente `torch`; cerca de 6 horas em uma RTX 4070 de notebook).

### A15. Combinar a CNN com as redes recorrentes melhora o resultado? (P14)

**Motivação.** Em A14, a CNN e as redes recorrentes erraram em amostras diferentes (na família Thanos, a GRU detectou 81% e a
CNN, 48%). Foram testadas duas formas de juntar as duas ideias. A pergunta surgiu depois de ver os resultados de A14.

**Como foi testado.** `experimento/analises/combinacoes_cnn_rnn.py`. Regras, comparações e testes foram fixados no script antes de rodar.
Saídas em `results/analises/combinacoes_cnn_rnn/`.

- **Média:** CNN + RNN, CNN + LSTM e CNN + GRU, com a média simples (1/2 e 1/2) das probabilidades já salvas em A14. Nada é
  treinado. Comparação: cada combinação × CNN sozinha, que é o membro mais forte.
- **Híbrido:** a rede recorrente da proposta com duas convoluções de 7 bytes na entrada (32 canais, ReLU), que voltam ao
  tamanho do *embedding* (`src/models.py`). Custa cerca de 3,6 mil parâmetros a mais: 18.153 na RNN, 55.401 na LSTM e 42.985
  na GRU. Configuração fixa, sem ajuste. Comparações: cada híbrido × a sua rede sem convoluções, e × CNN.
- **Cenários e testes:** os cinco de A14, com os mesmos critérios de parada; t pareado de A4 com Holm em cada cenário (6
  hipóteses para a média, 12 para o híbrido); *bootstrap* de A9 no conjunto de 2024.

**Acurácia balanceada** (média das rodadas; critério do TCC, exceto nas duas últimas colunas)

| Modelo | Interno | Conjunto de 2024 | Famílias nunca vistas | Artigo, com duplicatas | Artigo, sem duplicatas |
|---|---|---|---|---|---|
| CNN (Xception) | 0,967 | **0,904** | 0,909 | 0,981 | **0,977** |
| CNN + RNN (média) | **0,971** | 0,899 | 0,912 | **0,982** | 0,977 |
| CNN + GRU (média) | 0,969 | 0,899 | **0,914** | 0,979 | 0,972 |
| CNN + LSTM (média) | 0,967 | 0,889 | 0,907 | 0,979 | 0,972 |
| Convolução + GRU | 0,959 | 0,853 | 0,893 | 0,974 | 0,967 |
| Convolução + LSTM | 0,962 | 0,828 | 0,871 | 0,973 | 0,964 |
| Convolução + RNN | 0,955 | 0,835 | 0,873 | 0,969 | 0,962 |
| GRU | 0,946 | 0,830 | 0,864 | 0,966 | 0,953 |
| RNN | 0,941 | 0,797 | 0,838 | 0,956 | 0,947 |
| LSTM | 0,933 | 0,777 | 0,827 | 0,964 | 0,948 |

**Ganho das convoluções** (híbrido − mesma rede sem convoluções, acurácia balanceada, em pontos; p com Holm)

| Rede | Interno | Interno, critério do artigo | Famílias | Conjunto de 2024 (IC 95%) |
|---|---|---|---|---|
| RNN | 1,5 (0,73) | 3,0 (0,19) | 3,5 (1,00) | 2,0 a 5,9 |
| LSTM | 2,8 (**0,023**) | 1,8 (0,62) | 4,4 (1,00) | 1,8 a 8,8 |
| GRU | 1,3 (0,73) | 1,6 (0,62) | 3,0 (1,00) | 0,1 a 4,6 |

**Leitura.**

1. **A média não melhora a CNN.** As diferenças para a CNN sozinha ficam entre −0,6 e +0,5 ponto e nenhuma é significativa. No
   conjunto de 2024, CNN + LSTM e CNN + GRU ficam abaixo dela, com intervalos que excluem o zero: a rede recorrente puxa a
   nota para baixo mais do que corrige os erros da CNN.
2. **As convoluções melhoram as três redes recorrentes, de forma consistente.** O híbrido tem média maior que a rede
   original nas 30 comparações (3 redes × 5 cenários × 2 métricas), de 0,5 a 4,4 pontos. Após o ajuste de Holm, só o ganho da
   LSTM no teste interno é significativo; no conjunto de 2024, os intervalos das três excluem o zero.
3. **O híbrido continua abaixo da CNN:** de 0,6 a 1,8 ponto no teste interno e de 5 a 8 pontos no conjunto de 2024. As
   diferenças de AUC para a CNN são significativas em alguns cenários (por exemplo, Convolução + GRU no protocolo do artigo sem
   duplicatas, p = 0,005).

**Para o texto.** "Acrescentar duas camadas convolucionais à entrada das redes recorrentes elevou o desempenho médio das três em
todos os cenários, com cerca de 3.600 parâmetros a mais. Nenhuma rede recorrente, com ou sem convoluções, alcançou a CNN." Evitar
"o híbrido é significativamente melhor": no teste interno, isso só vale para a LSTM.

**Limitações.** A ideia e a arquitetura do híbrido foram escolhidas depois de ver A14, sem busca de hiperparâmetros. A média
usa pesos fixos; outros pesos não foram testados. Valem as limitações de A14.

**Reproduzir:** `python analises/combinacoes_cnn_rnn.py`, depois de `comparacao_cnn.py` (ambiente `torch`; cerca de 1 hora).

### A16. A vantagem da CNN vem da imagem ou do tamanho? (P15)

**Motivação.** Em A14, a CNN superou as redes recorrentes, mas tem 20,8 milhões de parâmetros, contra 14.529 na RNN. O
experimento não separava o efeito da imagem do efeito do tamanho.

**Como foi testado.** `experimento/analises/cnn_pequena.py`, com a rede de `src/cnn.py` (`SmallColSeqCNN`). Regras, comparações e testes foram
fixados no script antes de rodar. Saídas em `results/analises/cnn_pequena/`.

- **CNN pequena:** a mesma imagem colorida, com um pixel por byte (32 × 32 × 3; a ampliação para 8 × 8 pixels só repete a cor).
  Cinco convoluções 3 × 3 (16, 16, 32, 32 e 64 canais) com BatchNorm, duas reduções por *max pooling* e média espacial. São
  **35.377 parâmetros**, entre a RNN (14.529) e a GRU (39.361). Arquitetura fixa, sem ajuste.
- **Treino:** a receita da Xception (Adamax, taxa de 0,001, sem *clipping*), nos cinco cenários de A14.
- **Comparações:** CNN pequena × Xception (o tamanho importa?), × RNN e × GRU (imagem ou sequência, com tamanho parecido).
  Acurácia balanceada e AUC; t pareado de A4 com Holm sobre 6 hipóteses por cenário; *bootstrap* de A9 no conjunto de 2024.

**Desempenho** (média das rodadas, critério do TCC)

| Modelo | Parâmetros | Interno: acurácia balanceada / AUC | 2024: acurácia balanceada / AUC | Famílias: acurácia balanceada / AUC | Treino |
|---|---|---|---|---|---|
| Xception | 20.809.001 | **0,967** / **0,995** | **0,904** / **0,965** | **0,909** / **0,981** | 154 s |
| CNN pequena | 35.377 | 0,960 / 0,995 | 0,869 / 0,944 | 0,906 / 0,974 | 12 s |
| GRU | 39.361 | 0,946 / 0,983 | 0,830 / 0,915 | 0,864 / 0,934 | 5 s |
| RNN | 14.529 | 0,941 / 0,972 | 0,797 / 0,882 | 0,838 / 0,895 | 8 s |

**Diferenças da CNN pequena** (em pontos; IC 95% e p com Holm)

| Cenário | Métrica | × Xception | × RNN | × GRU |
|---|---|---|---|---|
| Interno | Acurácia balanceada | −0,7 (−2,7 a 1,2; 0,89) | 1,9 (−0,5 a 4,3; 0,45) | 1,4 (−0,5 a 3,2; 0,45) |
| Interno | AUC | 0,0 (−0,4 a 0,4; 0,89) | 2,3 (0,8 a 3,8; **0,027**) | 1,1 (0,4 a 1,9; **0,027**) |
| Famílias | Acurácia balanceada | −0,4 (−4,8 a 4,1; 0,87) | 6,8 (−2,3 a 15,9; 0,60) | 4,2 (−4,9 a 13,4; 0,70) |
| 2024 (*bootstrap*) | Acurácia balanceada | −5,7 a −1,5 | 1,5 a 12,5 | 0,6 a 7,1 |
| 2024 (*bootstrap*) | AUC | −3,8 a −0,9 | 3,0 a 9,4 | 1,1 a 5,1 |

Nos protocolos do artigo, o padrão se repete: a CNN pequena fica de 1,0 a 2,0 pontos abaixo da Xception em acurácia balanceada
(não significativo) e supera RNN e GRU em AUC (p ≤ 0,031).

**Leitura.**

1. **Quase toda a vantagem da Xception se mantém com 600 vezes menos parâmetros.** No teste interno e com famílias novas, a CNN
   pequena fica a menos de 1 ponto da Xception, e a AUC interna é a mesma.
2. **Com tamanho parecido, a CNN ainda supera as redes recorrentes em AUC** (interno e conjunto de 2024). Em acurácia balanceada,
   a vantagem no interno não é significativa.
3. **O tamanho pesa no conjunto de 2024:** a Xception fica de 1,5 a 5,7 pontos acima da CNN pequena. A capacidade extra parece
   ajudar com arquivos de outra coleta.
4. **A CNN pequena e o híbrido de A15 ficam próximos** (0,960 e 0,959 no interno; 0,869 e 0,853 em 2024). Os dois aplicam
   convoluções aos bytes antes de resumi-los; muda a disposição (imagem 32 × 32 ou sequência). Essa comparação é só descritiva.

**Para o texto.** "Uma CNN com 35 mil parâmetros, tamanho comparável ao das redes recorrentes, ficou a menos de 1 ponto da Xception
no teste interno e superou RNN e GRU em AUC. A vantagem da CNN não depende do tamanho da Xception, embora a rede maior tenha se
saído melhor no conjunto de 2024." Evitar "imagem é melhor que sequência": a vantagem pode vir das convoluções (A15), e não da
disposição em imagem.

**Limitações.** Arquitetura escolhida depois de ver A14, sem busca de hiperparâmetros. A CNN pequena recebe 32 × 32 pixels, e a
Xception, a imagem ampliada para 256 × 256; a informação é a mesma, mas a resolução também muda. Valem as limitações de A14.

**Reproduzir:** `python analises/cnn_pequena.py`, depois de `comparacao_cnn.py` (ambiente `torch`; cerca de 20 minutos).

### A17. Quanto se perde por olhar só o cabeçalho? Características do arquivo inteiro (P16)

**Motivação.** O conjunto de 2024 do grupo traz características calculadas pelos autores sobre o arquivo inteiro, para as 2.675
amostras: as 2.157 do dataset original (mesmos IDs, nomes, rótulos e famílias) e as 518 de teste. Isso permite medir o que o
cabeçalho deixa de fora sem mudar as amostras nem perder o teste externo, já que o treino continua só com o dataset original.

**Como foi testado.** `experimento/analises/features_arquivo_2024.py`. Regras, comparações e testes foram fixados no script antes de rodar.
Os CSVs são lidos de dentro do ZIP, em memória; os executáveis não são extraídos. Saídas em
`results/analises/features_arquivo_2024/`.

- **Entradas:** sete conjuntos de colunas para o Random Forest de D6 (500 árvores, sem ajuste):
  - `CABECALHO_2024`: os 84 campos do cabeçalho calculados pelos autores (controle da A11, que usa 41 campos);
  - `ENTROPIA`: entropia total, do cabeçalho, do *overlay* e de cada seção pelo nome (150 colunas);
  - `ENTROPIA_GERAL`: só as três primeiras, sem os nomes de seção;
  - `DLL`: presença de cada uma de 580 DLLs importadas;
  - `OPCODES`: contagens de 1.000 n-gramas de 3, 4 e 5 opcodes (3.000 colunas);
  - `TUDO`: todos os grupos (3.814 colunas); `TUDO_SEM_SECOES`: sem as 147 colunas de entropia por nome de seção, que
    poderiam identificar famílias e empacotadores (`.2fu0`, `upx0`, `tablero`).
- **Amostras:** as mesmas de A5, A6, A9 e A11 (deduplicadas pelos 1.024 bytes), ligadas por ID; rótulos conferidos.
- **Protocolos:** os quatro de A11: principal (20 divisões), famílias (25 rodadas), 2024 e fonte nova (T4 de A2: treino só com
  goodwares do Windows, teste com goodwares de outras fontes).
- **Comparações:** `TUDO` × `CAMPOS` (A11), × Random Forest com bytes, × GRU, e `TUDO_SEM_SECOES` × `TUDO`. Acurácia balanceada
  e AUC; t pareado de A4 com Holm sobre 8 hipóteses por protocolo; *bootstrap* de A9 no conjunto de 2024.

**Desempenho** (acurácia balanceada; média das rodadas)

| Entrada | O que exige ler | Interno | Famílias | 2024 | Fonte nova |
|---|---|---|---|---|---|
| `CABECALHO_2024` (84 campos) | Cabeçalho | **0,987** | 0,956 | **0,967** | 0,518 |
| `CAMPOS` (41 campos, A11) | Cabeçalho | 0,986 | **0,960** | 0,944 | 0,509 |
| `ENTROPIA` | Arquivo inteiro | 0,975 | 0,924 | 0,908 | 0,574 |
| `OPCODES` | Arquivo inteiro, desmontado | 0,974 | 0,878 | 0,878 | 0,631 |
| `DLL` | Tabela de importação | 0,958 | 0,921 | 0,840 | **0,746** |
| `ENTROPIA_GERAL` | Arquivo inteiro | 0,892 | 0,815 | 0,786 | 0,628 |
| `TUDO` | Arquivo inteiro, desmontado | 0,983 | 0,900 | 0,906 | 0,513 |
| `TUDO_SEM_SECOES` | Arquivo inteiro, desmontado | 0,982 | 0,899 | 0,902 | 0,512 |
| Random Forest com bytes | Cabeçalho | 0,951 | 0,812 | 0,866 | 0,521 |
| GRU | Cabeçalho | 0,944 | 0,864 | 0,830 | — |

A AUC segue a mesma ordem: no interno, 0,999 para `TUDO`, `CAMPOS` e `CABECALHO_2024`; em 2024, 0,972 para `TUDO` e 0,994 para
`CAMPOS`.

**Diferenças de `TUDO`** (em pontos; IC 95% e p com Holm)

| Cenário | Métrica | × `CAMPOS` | × RF com bytes | × GRU | `TUDO_SEM_SECOES` × `TUDO` |
|---|---|---|---|---|---|
| Interno | Acurácia balanceada | −0,3 (−1,1 a 0,5; 1,0) | 3,2 (2,0 a 4,5; **< 0,001**) | 3,9 (2,2 a 5,7; **0,001**) | −0,1 (−0,6 a 0,3; 1,0) |
| Interno | AUC | 0,0 (−0,1 a 0,1; 1,0) | 0,7 (0,4 a 1,1; **0,002**) | 1,6 (0,9 a 2,4; **0,002**) | 0,0 |
| Famílias | Acurácia balanceada | −5,9 (−13,6 a 1,7; 0,74) | 8,9 (−3,6 a 21,3; 0,74) | 3,7 (−7,5 a 14,9; 1,0) | −0,1 (−0,9 a 0,7; 1,0) |
| Famílias | AUC | −0,8 (−1,8 a 0,3; 0,74) | 2,8 (0,5 a 5,1; 0,15) | 5,5 (0,4 a 10,6; 0,26) | 0,0 |
| 2024 (*bootstrap*) | Acurácia balanceada | −9,9 a 1,2 | −3,7 a 11,0 | **1,0 a 14,1** | **−0,7 a −0,1** |
| 2024 (*bootstrap*) | AUC | **−5,0 a −0,3** | −0,9 a 8,3 | **1,8 a 10,4** | −0,2 a 0,0 |

**Leitura.**

1. **O arquivo inteiro não acrescenta nada aos campos do cabeçalho.** No interno, `TUDO` empata com `CAMPOS`. Com famílias novas,
   fica 5,9 pontos abaixo e só vence em 5 de 25 rodadas (não significativo depois de Holm). No conjunto de 2024, perde em AUC, com
   intervalo que exclui zero. Os campos calculados pelos autores (`CABECALHO_2024`) dão o melhor resultado em 2024 (0,967).
2. **Isso sustenta o escopo do TCC.** O que separa ransomware de goodware nesse conjunto já está no cabeçalho. O que as redes
   perdem para o Random Forest com campos (A11) vem da forma de ler os bytes, não da falta do resto do arquivo.
3. **O atalho dos nomes de seção não se confirmou.** Retirar as 147 colunas muda menos de 1 ponto em todos os cenários. Em 2024,
   a diferença exclui zero, mas é de 0,1 a 0,7 ponto.
4. **O viés de origem continua.** Com treino só em goodwares do Windows, `TUDO` cai para 0,513: quase todo goodware de outra
   fonte vira ransomware. Só `DLL` escapa em parte (0,746, especificidade 0,50). Mesmo assim, `DLL` é a pior entrada nos outros
   cenários.
5. **Entre os grupos do arquivo inteiro, a entropia rende mais** (0,975 no interno). Os opcodes, que exigem desmontar o
   executável, ficam no mesmo nível no interno e abaixo com famílias novas e em 2024.

**Para o texto.** "Com características do arquivo inteiro (entropia das seções, DLLs importadas e n-gramas de opcodes), o Random
Forest não superou o que obteve só com os campos do cabeçalho; com famílias novas e no conjunto de 2024, ficou abaixo em média. Para
esse conjunto de dados, olhar só o cabeçalho não custa desempenho." Não usar como prova geral: vale para estas amostras e estas
características.

**Limitações.** As características foram calculadas pelos autores, com ferramentas e versões que não conferimos. O vocabulário
de seções e DLLs e a escolha dos 1.000 n-gramas usaram as 2.675 amostras, incluindo as de teste; não se sabe se a escolha dos
n-gramas usou os rótulos, o que favoreceria `OPCODES` e `TUDO`. Mesmo com essa possível vantagem, eles não superaram o cabeçalho.
Só o Random Forest foi testado, sem ajuste; com 3.814 colunas, seleção de características ou outro modelo poderiam render mais.
Nenhuma rede neural usou essas colunas, porque as redes do TCC leem a sequência de bytes.

**Reproduzir:** `python analises/features_arquivo_2024.py`, depois de A5, A6, A9 e A11 (ambiente `torch`; cerca de 35 minutos).

### A18. Um atacante escapa da detecção editando o cabeçalho?

**Motivação.** Vários campos do cabeçalho PE são ignorados pelo Windows ao carregar um programa comum, e em A12 parte deles
pesa na decisão dos modelos. Quem distribui um ransomware pode trocá-los sem mudar o que ele faz.

**Como foi testado.** `experimento/analises/adulteracao_cabecalho.py`. Os modelos são treinados normalmente (seeds 42–61) e avaliados nos
ransomwares do teste interno e do conjunto de 2024 com os campos adulterados, só em memória. Grupos, ataques e métricas foram
fixados no script antes de rodar. Saídas em `results/analises/adulteracao_cabecalho/`.

- **Grupos:** data de compilação, versão do *linker*, *checksum*, cabeçalho DOS (menos `MZ` e `e_lfanew`), *stub* DOS com *Rich
  header*, nomes das seções, e todos juntos.
- **Ataques:** zerar o grupo; copiá-lo de um goodware do treino sorteado; e, com todos os grupos, tentar 20 goodwares e ficar
  com o que mais reduz a nota (atacante que consegue consultar o modelo).

**Ransomwares detectados no teste interno** (recall, limiar 0,5, média de 20 seeds)

| Adulteração | Random Forest, bytes | Random Forest, campos | RNN | GRU |
|---|---|---|---|---|
| Nenhuma | 0,951 | 0,987 | 0,940 | 0,939 |
| Copiar só o *stub* e o *Rich header* | 0,857 | 0,989 | 0,891 | 0,772 |
| Copiar todos os grupos | 0,817 | 0,955 | 0,821 | 0,610 |
| Melhor de 20 tentativas | **0,625** | **0,826** | **0,533** | **0,167** |
| Zerar todos os grupos | 0,999 | 0,986 | 0,989 | 0,967 |

**No conjunto de 2024**

| Adulteração | Random Forest, bytes | Random Forest, campos | RNN | GRU |
|---|---|---|---|---|
| Nenhuma | 0,901 | 0,995 | 0,842 | 0,843 |
| Copiar todos os grupos | 0,703 | 0,933 | 0,756 | 0,580 |
| Melhor de 20 tentativas | 0,498 | 0,790 | 0,499 | 0,181 |

**Leitura.**

1. **A evasão é fácil para um atacante que consulta o modelo.** Com 20 tentativas, a GRU deixa de detectar 82% dos ransomwares
   que detectava no teste interno; a RNN, 43%; o Random Forest com bytes, 34%; com campos, 16%.
2. **Mesmo sem consultar o modelo há perda.** Uma única cópia de um goodware sorteado derruba o recall da GRU em 33 pontos e o
   do Random Forest com campos em 3.
3. **O *stub* e o *Rich header* são o grupo mais explorável**, coerente com A12. Os demais, sozinhos, mudam pouco o teste interno.
4. **Zerar não serve como ataque:** em geral os modelos passam a acusar mais. O que engana é parecer um programa legítimo.
5. **Os campos interpretados resistem mais**, mas não são imunes.

**Para o texto.** "Copiar de programas legítimos campos do cabeçalho que o sistema operacional ignora reduziu a detecção de
todos os modelos. Com 20 tentativas por arquivo, a GRU passou de 93,9% para 16,7% dos ransomwares detectados." Evitar "o
ransomware adulterado continua funcionando": isso não foi verificado.

**Limitações.**

- Nenhum executável foi gravado ou executado. A premissa de que os campos podem ser trocados vem do formato PE; programas que
  conferem o próprio cabeçalho, alguns empacotadores e arquivos assinados podem se comportar de outro modo.
- O ataque é simples, sem otimização byte a byte. Um atacante mais sofisticado provavelmente teria mais sucesso.
- Não foi testada nenhuma defesa, como treinar sem esses campos ou com exemplos adulterados.
- Análise descritiva, sem teste estatístico.

**Reproduzir:** `python analises/adulteracao_cabecalho.py` (ambiente `torch`).

### A19. Quanto se detecta com poucos falsos positivos? As probabilidades são confiáveis?

**Motivação.** Um antivírus que acusa muitos programas legítimos não é utilizável, e o limiar 0,5 não controla isso.

**Como foi testado.** `experimento/analises/falsos_positivos.py`, nas seeds 42–61. O limiar de cada modelo é escolhido na validação para
acusar no máximo 1% ou 5% dos goodwares e aplicado no teste interno e no conjunto de 2024. A calibração é medida pelo erro de
calibração esperado (ECE, 10 faixas), antes e depois de recalibrar com Platt na validação. Regras fixadas antes de rodar; no
limiar 0,5, o teste interno e o de 2024 repetem A9 e A11. Saídas em `results/analises/falsos_positivos/`.

**Ransomwares detectados (recall) e falsos positivos obtidos**

| Teste | Limiar | Random Forest, bytes | Random Forest, campos | RNN | GRU |
|---|---|---|---|---|---|
| Interno | 0,5 | 95,1% (FP 4,9%) | 98,7% (FP 1,4%) | 94,0% (FP 5,9%) | 93,9% (FP 4,6%) |
| Interno | meta de FP 5% | 96,7% (FP 5,9%) | 100% (FP 5,8%) | 91,9% (FP 5,9%) | 95,3% (FP 6,5%) |
| Interno | meta de FP 1% | 80,2% (FP 0,7%) | **97,9% (FP 1,1%)** | 51,0% (FP 1,2%) | 76,5% (FP 1,3%) |
| 2024 | 0,5 | 90,1% (FP 16,9%) | 99,5% (FP 10,6%) | 84,2% (FP 24,7%) | 84,3% (FP 18,3%) |
| 2024 | meta de FP 5% | 92,9% (FP 23,2%) | 100% (FP 44,6%) | 82,3% (FP 23,3%) | 89,1% (FP 25,3%) |
| 2024 | meta de FP 1% | 51,9% (FP 3,0%) | 96,0% (FP 8,6%) | 37,5% (FP 3,3%) | 58,4% (FP 5,5%) |

**Erro de calibração (ECE; menor é melhor)**

| | Random Forest, bytes | Random Forest, campos | RNN | GRU |
|---|---|---|---|---|
| Interno, original | 6,6% | 2,5% | 3,8% | 3,6% |
| Interno, com Platt | 3,1% | 1,5% | 3,1% | 3,1% |
| 2024, original | 13,9% | 11,7% | 14,5% | 12,7% |
| 2024, com Platt | 8,6% | 4,4% | 13,0% | 10,9% |

**Leitura.**

1. **Com 1% de falsos positivos, as redes perdem muito:** a RNN detecta cerca de metade dos ransomwares e a GRU, três quartos.
   O Random Forest com campos quase não perde.
2. **O limiar não se transfere para dados de outra coleta.** Ajustado para 5% na validação, ele acusa de 23% a 45% dos goodwares
   de 2024.
3. **A calibração é razoável no teste interno e piora em 2024.** Recalibrar ajuda os Random Forests mais que as redes.

**Para o texto.** "Limitando os falsos positivos a cerca de 1%, a RNN detectou 51% dos ransomwares e a GRU, 77%. No conjunto de
2024, os limiares escolhidos na validação não mantiveram a taxa de falsos positivos desejada."

**Limitações.** São cerca de 169 goodwares na validação e no teste: 1% corresponde a 1 ou 2 arquivos, e o limiar é instável.
Taxas menores, como as exigidas de um antivírus real, não podem ser medidas com estes dados. Análise descritiva.

**Reproduzir:** `python analises/falsos_positivos.py` (ambiente `torch`).

### A20. Quanto do desempenho vem de arquivos quase iguais no treino e no teste?

**Motivação.** D1 remove só cópias idênticas. Com até 16 posições diferentes entre 1.024, 51% dos ransomwares e 14% dos
goodwares ainda têm um arquivo quase igual no conjunto.

**Como foi testado.** `experimento/analises/quase_duplicatas.py`. Amostras ligadas por uma cadeia de diferenças de até *k* posições formam um
grupo, com *k* = 16 e 32 (escolhidos olhando só o tamanho dos grupos; nenhum mistura as duas classes). Validação cruzada de 5
partes, 5 repetições, em três protocolos: divisão aleatória; cada grupo inteiro numa parte; e só uma amostra por grupo. Teste
pareado de A4 (agrupado × aleatório), com Holm sobre 8 hipóteses por *k*. Saídas em `results/analises/quase_duplicatas/`.

**Acurácia balanceada** (média das 25 rodadas)

| Protocolo | Amostras | Random Forest, bytes | Random Forest, campos | RNN | GRU |
|---|---|---|---|---|---|
| Aleatório | 1.849 | 0,950 | 0,988 | 0,929 | 0,940 |
| Grupos juntos, k = 16 | 1.849 | 0,934 | 0,981 | 0,899 | 0,907 |
| Grupos juntos, k = 32 | 1.849 | 0,859 | 0,972 | 0,837 | 0,872 |
| Uma por grupo, k = 16 | 1.429 | 0,924 | 0,983 | 0,899 | 0,913 |
| Uma por grupo, k = 32 | 1.340 | 0,897 | 0,981 | 0,883 | 0,895 |

**Leitura.**

1. **As quase-duplicatas inflam as médias**, de 0,7 a 3,3 pontos com *k* = 16 e de 1,6 a 9,1 com *k* = 32.
2. **Nenhuma queda é significativa após o ajuste** (p ≥ 0,39): os resultados variam muito conforme os grupos que caem no teste.
3. **Na divisão aleatória, amostras com um arquivo quase igual no treino são quase sempre acertadas.** Com *k* = 16, o Random
   Forest acerta 100% dos ransomwares com vizinho e 90% dos sem vizinho; a GRU, 99% e 88%. Parte da diferença pode vir de essas
   amostras serem mais fáceis.
4. **Os campos interpretados são os menos afetados** (queda máxima de 1,6 ponto).

**Para o texto.** "Mantendo arquivos quase idênticos do mesmo lado da divisão, as médias de todos os modelos caíram, embora as
diferenças não tenham sido estatisticamente significativas."

**Limitações.** A distância por posição não reconhece arquivos parecidos com o cabeçalho deslocado. O agrupamento em cadeia pode
juntar amostras que, entre si, diferem em mais que *k* posições. Só dois valores de *k*.

**Reproduzir:** `python analises/quase_duplicatas.py` (ambiente `torch`).

### A21. Os modelos funcionam em dados coletados por outros grupos? (P12)

**Motivação.** Todos os testes anteriores usam dados do próprio grupo de pesquisa. O conjunto de 2024 (A9) é pequeno
(518 amostras). Três bases públicas de outros autores permitem testar com dezenas de milhares de arquivos.

**Fontes**

| Base | O que foi usado | Arquivos mantidos |
|---|---|---|
| RanDS (artigo em *Computers & Security*, 2026; uso só em pesquisa) | ransomware e programas legítimos | 12.526 + 34.087 |
| MarauderMap (ICSE 2024; uso só em pesquisa) | ransomware | 934 |
| Goodware Dataset (Mendeley Data, CC BY 4.0) | programas legítimos | 1.240 |

Formam dois testes: **RanDS** (ransomware e legítimos do próprio RanDS) e **outras fontes** (ransomware do MarauderMap com
legítimos do Goodware Dataset). No segundo, cada classe vem de uma fonte, então parte do acerto pode refletir a fonte.

**Filtros** (`experimento/analises/extrair_testes_externos.py`; contagens por motivo em `data/processed/externos_filtros.csv`)

- Só executáveis PE válidos, x86 ou x64, com o cabeçalho PE dentro dos 1.024 bytes. No Goodware Dataset, 645 arquivos não
  são executáveis (sem a assinatura MZ).
- Só EXE. DLLs são menos de 1% do dataset de treino.
- No RanDS, o rótulo de família vem de antivírus e mistura outros tipos de malware. Entraram como ransomware só as 144
  famílias confirmadas em páginas de fornecedores de segurança (`experimento/analises/familias_rands.csv`, com a fonte de cada uma).
  Ficaram de fora *Blocker*, *LockScreen*, *Birele* e *CashCrypt* (classificação duvidosa) e os rótulos genéricos ou
  ambíguos.
- Saíram os cabeçalhos iguais aos do dataset original ou do conjunto de 2024, os repetidos e os que apareciam com dois
  rótulos diferentes. A maior perda é no MarauderMap: de 7.755 arquivos sobram 934, porque a maioria repete o cabeçalho.

**Conferência dos dados, antes de treinar.** Nenhuma linha repetida entre as 58.471; nenhum cabeçalho igual a um do treino
ou do conjunto de 2024; nenhum valor inválido nos campos decodificados. Os arquivos que aparecem também no dataset original
(mesmo SHA-256) têm bytes idênticos aos do CSV (20 de 20 no MarauderMap, 284 de 284 no RanDS), o que confirma a extração.
Menos de 1,5% das amostras difere em até 32 bytes de alguma do treino (6% no Goodware Dataset), e tirá-las não muda o
resultado em mais de 1 ponto.

**Como foi testado.** `experimento/analises/testes_externos.py`. Mesmo treino do experimento principal (só o dataset original sem
duplicatas, seeds 42–61, critério de parada de D5); nada foi ajustado nos dados externos. Modelos, métricas, recortes e
comparações foram fixados no script antes de rodar. No teste interno, os modelos que também estão em A9 ou A14 repetiram
exatamente os resultados das 20 seeds. Intervalos de 95% por *bootstrap* pareado (2.000 sorteios), sorteando famílias inteiras de ransomware no RanDS.
Saídas em `results/analises/testes_externos/tabelas/`.

Não entraram as configurações ajustadas de A8, a janela de 704 bytes (A10), as variantes de *embedding* (A13), as
características do arquivo inteiro (A17), a defesa de A23 nem o critério de parada do artigo da CNN (A14).

**Acurácia balanceada** (média de 20 seeds)

| Modelo | Interno | RanDS | Outras fontes | AUC RanDS | AUC outras |
|---|---|---|---|---|---|
| Random Forest, campos | 0,986 | 0,832 | 0,866 | 0,950 | 0,943 |
| Random Forest, campos sem origem | 0,979 | 0,825 | 0,882 | 0,912 | 0,950 |
| Random Forest, bytes | 0,951 | 0,663 | 0,813 | 0,687 | 0,885 |
| Regressão logística | 0,927 | 0,611 | 0,791 | 0,656 | 0,875 |
| CNN Xception | 0,967 | 0,770 | 0,838 | 0,854 | 0,921 |
| CNN pequena | 0,960 | 0,741 | 0,817 | 0,812 | 0,910 |
| Média CNN + RNN | 0,971 | 0,795 | 0,830 | 0,868 | 0,898 |
| Média CNN + LSTM | 0,967 | 0,777 | 0,833 | 0,841 | 0,903 |
| Média CNN + GRU | 0,969 | 0,780 | 0,836 | 0,849 | 0,912 |
| Conv + RNN | 0,955 | 0,744 | 0,744 | 0,794 | 0,820 |
| Conv + LSTM | 0,964 | 0,753 | 0,804 | 0,803 | 0,842 |
| Conv + GRU | 0,960 | 0,733 | 0,757 | 0,802 | 0,836 |
| RNN | 0,941 | 0,748 | 0,698 | 0,795 | 0,755 |
| LSTM | 0,933 | 0,697 | 0,746 | 0,747 | 0,782 |
| GRU | 0,946 | 0,717 | 0,766 | 0,775 | 0,821 |
| IRNN | 0,895 | 0,659 | 0,716 | 0,716 | 0,775 |
| BiLSTM | 0,941 | 0,707 | 0,715 | 0,782 | 0,828 |
| BiGRU | 0,944 | 0,707 | 0,706 | 0,786 | 0,835 |
| Transformer | 0,929 | 0,672 | 0,728 | 0,738 | 0,822 |

**Onde estão os erros** (limiar 0,5)

| Modelo | RanDS: ransomware detectado | RanDS: legítimo acusado | Outras: ransomware detectado | Outras: legítimo acusado | RanDS: média por família |
|---|---|---|---|---|---|
| Random Forest, campos | 94% | 28% | 82% | 9% | 81% |
| Random Forest, campos sem origem | 87% | 22% | 83% | 7% | 83% |
| Random Forest, bytes | 77% | 44% | 82% | 20% | 82% |
| Regressão logística | 64% | 42% | 78% | 20% | 75% |
| CNN Xception | 83% | 29% | 78% | 10% | 78% |
| CNN pequena | 80% | 32% | 75% | 12% | 73% |
| Média CNN + RNN | 87% | 28% | 77% | 11% | 78% |
| Média CNN + LSTM | 83% | 28% | 77% | 11% | 77% |
| Média CNN + GRU | 84% | 27% | 77% | 9% | 76% |
| Conv + RNN | 83% | 34% | 70% | 21% | 74% |
| Conv + LSTM | 85% | 34% | 83% | 22% | 80% |
| Conv + GRU | 82% | 35% | 73% | 22% | 76% |
| RNN | 84% | 34% | 66% | 26% | 72% |
| LSTM | 72% | 33% | 73% | 24% | 70% |
| GRU | 76% | 32% | 70% | 17% | 71% |
| IRNN | 65% | 33% | 73% | 29% | 68% |
| BiLSTM | 72% | 30% | 63% | 20% | 64% |
| BiGRU | 73% | 32% | 59% | 18% | 64% |
| Transformer | 71% | 36% | 66% | 20% | 65% |

**Ransomware detectado quando se aceita acusar 5% dos programas legítimos**

| Modelo | RanDS | Outras fontes |
|---|---|---|
| Random Forest, campos | 82% | 75% |
| Random Forest, campos sem origem | 53% | 79% |
| CNN Xception | 37% | 68% |
| Random Forest, bytes | 8% | 42% |
| GRU | 19% | 30% |
| RNN | 15% | 21% |

**Diferenças em pontos de acurácia balanceada, com intervalo de 95%**

| Comparação (primeiro − segundo) | RanDS | Outras fontes |
|---|---|---|
| Random Forest, campos − Random Forest, bytes | +16,8 [+8,3; +23,3] | +5,3 [+3,7; +6,8] |
| Random Forest, campos − GRU | +11,5 [+7,4; +13,5] | +10,0 [+8,8; +11,1] |
| Random Forest, campos − CNN Xception | +6,2 [+2,3; +10,4] | +2,8 [+1,7; +3,9] |
| CNN Xception − GRU | +5,3 [-0,3; +9,3] | +7,2 [+6,3; +8,2] |
| CNN Xception − Random Forest, bytes | +10,7 [+6,0; +13,0] | +2,5 [+1,2; +3,8] |
| CNN pequena − CNN Xception | -2,8 [-3,5; -2,2] | -2,1 [-2,7; -1,6] |
| Transformer − GRU | -4,5 [-7,0; -2,6] | -3,8 [-4,5; -2,9] |
| Média CNN + GRU − CNN Xception | +1,1 [-0,2; +2,4] | -0,2 [-0,6; +0,2] |
| Conv + GRU − GRU | +1,6 [+0,6; +2,2] | -0,9 [-1,5; -0,2] |
| GRU − RNN | -3,1 [-4,6; +0,4] | +6,8 [+6,0; +7,6] |
| Random Forest, bytes − RNN | -8,5 [-15,6; -0,2] | +11,5 [+9,7; +13,3] |
| Random Forest, bytes − GRU | -5,4 [-12,7; +1,0] | +4,7 [+3,3; +6,2] |

**Maiores famílias do RanDS** (ransomware detectado)

| Família | Amostras | Random Forest, campos | Random Forest, campos sem origem | Random Forest, bytes | CNN Xception | GRU | RNN |
|---|---|---|---|---|---|---|---|
| stop | 3.052 | 100% | 90% | 85% | 93% | 80% | 89% |
| lockbit | 2.158 | 99% | 75% | 75% | 86% | 74% | 86% |
| gandcrab | 1.966 | 95% | 86% | 37% | 59% | 76% | 89% |
| zeppelin | 1.692 | 100% | 99% | 91% | 94% | 68% | 85% |
| prometheus | 661 | 100% | 100% | 100% | 100% | 100% | 86% |
| cerber | 256 | 59% | 71% | 81% | 70% | 69% | 74% |
| pornoasset | 119 | 70% | 77% | 74% | 45% | 55% | 54% |
| locky | 116 | 94% | 76% | 76% | 84% | 76% | 81% |
| xorist | 113 | 48% | 84% | 95% | 77% | 78% | 69% |

**32 × 64 bits**

| Recorte (ransomware detectado, RanDS) | Random Forest, campos | Random Forest, campos sem origem | Random Forest, bytes | CNN Xception | GRU | RNN |
|---|---|---|---|---|---|---|
| 32 bits (12.199) | 94% | 87% | 77% | 83% | 77% | 85% |
| 64 bits (327) | 85% | 74% | 69% | 69% | 42% | 41% |

**Leitura.**

1. **Todos os modelos perdem muito fora do dataset original:** de 15 a 32 pontos no RanDS e de 10 a 24 nas outras fontes.
2. **O Random Forest com campos interpretados é o melhor ou está empatado com a versão sem os campos de origem.** Supera o
   Random Forest com bytes, a GRU e a Xception nos dois testes, com intervalos acima de zero. Também é o que mais detecta
   com 5% de falsos positivos no RanDS.
3. **Sem os campos de origem, a acurácia balanceada se mantém** (0,825 × 0,832 no RanDS; 0,882 × 0,866 nas outras fontes).
   No RanDS, a versão sem eles acusa menos programas legítimos e detecta menos ransomware, e com 5% de falsos positivos a
   detecção cai de 82% para 53%.
4. **Entre os que leem bytes, a Xception e as médias com ela ficam na frente das recorrentes.** A média com a GRU não difere
   claramente da Xception sozinha. A Xception supera a CNN pequena por 2 a 3 pontos.
5. **A ordem entre RNN, GRU e Random Forest com bytes não é estável:** muda de um teste para o outro. Não há base para dizer
   qual dos três generaliza melhor.
6. **O Transformer fica abaixo da GRU nos dois testes**, como no teste interno de A7 em média.
7. **O tipo de erro muda com o teste.** No RanDS pesam os falsos positivos (de 22% a 44% dos programas legítimos são
   acusados); nas outras fontes, a maioria dos modelos erra mais deixando ransomware passar. Os falsos positivos são
   compatíveis com o viés de origem de A2: o treino tem muitos componentes do Windows e pouca variedade de programas
   legítimos.
8. **Ransomware de 64 bits continua menos detectado** (A1), principalmente pelas redes recorrentes.
9. **O resultado varia muito entre famílias.** Quatro famílias somam 71% das amostras do RanDS, e o Random Forest com bytes
   detecta só 37% da GandCrab. A média por família (52 famílias com 20 amostras ou mais) está na tabela de erros.

**Para o texto.** "Em dados coletados por outros grupos, todos os modelos perderam desempenho. O Random Forest sobre campos
interpretados do cabeçalho ficou entre os melhores, com acurácia balanceada de 0,83 no RanDS e 0,87 nas demais fontes,
contra 0,99 no teste interno." Evitar "o modelo detecta ransomware no mundo real": as bases são
coleções, não o tráfego de uma máquina.

**Limitações.** Os rótulos vêm dos autores das bases e, no RanDS, de antivírus; não foram verificados arquivo a arquivo. A
contagem da família *Prometheus* (661) parece alta para o número conhecido de vítimas. O mesmo ransomware aparece com mais de
um nome (STOP/Djvu, Crysis/Dharma), e só parte desses nomes foi unificada. No MarauderMap o *bootstrap* sorteia amostras, não
famílias, e por isso os intervalos podem estar estreitos. Os intervalos não incluem a variação entre seeds e não foram
ajustados para comparações múltiplas: a análise é descritiva. Não foi possível conferir o SHA-256 do arquivo completo do
RanDS; o tamanho confere com o do site.

**Cuidado com os arquivos.** As três bases contêm malware ativo. Os scripts leem só os 1.024 primeiros bytes em memória;
nada é extraído nem executado.

**Reproduzir** (ambiente `torch`; cerca de 2 horas numa RTX 4070 de notebook):
`python analises/extrair_testes_externos.py <pasta com os ZIPs>` e depois `python analises/testes_externos.py`.

### A22. Os modelos também acusam outros tipos de malware?

**Motivação.** O treino só opõe ransomware a programas legítimos. A pergunta é se os modelos aprenderam algo específico de
ransomware ou algo comum a vários tipos de malware.

**Como foi testado.** Os mesmos modelos de A21, sem treinar de novo, em 9.684 malwares do RanDS que não são ransomware, de 17
famílias com o tipo confirmado em páginas de fornecedores de segurança (`experimento/analises/familias_outros_malwares.csv`). *Nanobot*
ficou de fora (não confirmado). A comparação usa o ransomware e os programas legítimos do mesmo RanDS.

**Quanto cada modelo acusa em cada grupo** (limiar 0,5)

| Modelo | Ransomware | Outro malware | Programa legítimo | AUC ransomware × outro malware |
|---|---|---|---|---|
| Random Forest, campos | 94% | 80% | 28% | 0,616 |
| Random Forest, campos sem origem | 87% | 85% | 22% | 0,457 |
| Random Forest, bytes | 77% | 86% | 44% | 0,376 |
| Regressão logística | 64% | 77% | 42% | 0,393 |
| CNN Xception | 83% | 74% | 29% | 0,597 |
| CNN pequena | 80% | 71% | 32% | 0,559 |
| Média CNN + RNN | 87% | 73% | 28% | 0,644 |
| Média CNN + LSTM | 83% | 74% | 28% | 0,592 |
| Média CNN + GRU | 84% | 74% | 27% | 0,595 |
| Conv + RNN | 83% | 73% | 34% | 0,609 |
| Conv + LSTM | 85% | 81% | 34% | 0,610 |
| Conv + GRU | 82% | 76% | 35% | 0,626 |
| RNN | 84% | 68% | 34% | 0,638 |
| LSTM | 72% | 71% | 33% | 0,594 |
| GRU | 76% | 74% | 32% | 0,607 |
| IRNN | 65% | 74% | 33% | 0,497 |
| BiLSTM | 72% | 55% | 30% | 0,633 |
| BiGRU | 73% | 57% | 32% | 0,605 |
| Transformer | 71% | 63% | 36% | 0,582 |

A última coluna mede se o modelo dá nota mais alta ao ransomware que ao outro malware: 1,0 separa perfeitamente e 0,5 é
sorteio.

**Por tipo** (fração acusada)

| Tipo | Amostras | Random Forest, campos | Random Forest, campos sem origem | Random Forest, bytes | CNN Xception | GRU | RNN |
|---|---|---|---|---|---|---|---|
| Acesso remoto (RAT) | 5.422 | 92% | 93% | 96% | 80% | 86% | 74% |
| Ladrão de informações | 1.706 | 76% | 67% | 80% | 80% | 67% | 64% |
| Vírus que infecta arquivos | 1.276 | 38% | 76% | 61% | 50% | 42% | 51% |
| Adware / *downloader* | 306 | 57% | 66% | 50% | 44% | 51% | 57% |
| Trojan bancário | 297 | 87% | 84% | 74% | 64% | 63% | 65% |
| Ferramenta de ataque | 140 | 73% | 82% | 67% | 62% | 43% | 44% |
| Worm | 54 | 47% | 80% | 87% | 70% | 50% | 51% |

**Leitura.**

1. **Os modelos acusam outros malwares bem mais que programas legítimos** (por exemplo, 80% × 28% no Random Forest com campos
   e 86% × 44% no Random Forest com bytes).
2. **Eles não separam ransomware de outro malware.** A AUC entre os dois vai de 0,38 a 0,64: pouco acima do sorteio ou abaixo dele. O
   Random Forest com bytes acusa mais os outros malwares (86%) que o ransomware (77%).
3. **Logo, o que foi aprendido não é específico de ransomware.** A explicação mais provável é que os modelos distinguem o
   perfil dos programas legítimos do treino (muitos componentes do Windows) de todo o resto. Essa explicação é uma
   interpretação, não foi testada diretamente.
4. **A detecção depende do tipo.** Ferramentas de acesso remoto estão entre as mais acusadas; adware e vírus que infectam
   arquivos, entre as menos. Um arquivo infectado pode ser um programa legítimo com código acrescentado, e o
   cabeçalho continua parecendo o do original.

**Para o texto.** "Os modelos, treinados apenas com ransomware e programas legítimos, também sinalizaram a maior parte de
outros tipos de malware, mas não os distinguiram de ransomware. Os resultados devem ser lidos como detecção de executáveis
suspeitos, não como identificação de ransomware." Evitar "o modelo generaliza para vírus em geral": a taxa de falsos
positivos no mesmo conjunto é alta.

**Limitações.** Rótulos de antivírus. Algumas famílias entregam ransomware ou têm um módulo opcional de ransomware (TrickBot,
Dridex, XWorm). Os tipos têm tamanhos muito diferentes (de 54 a 5.422 amostras). Análise descritiva.

**Reproduzir:** os comandos de A21 geram também as tabelas `a22_*.csv`.

### A23. Treinar sem os campos editáveis protege contra a adulteração? (P17)

**Motivação.** Em A18, copiar de programas legítimos campos que o Windows ignora derrubou a detecção de todos os modelos.

**Como foi testado.** `experimento/analises/defesa_adulteracao.py`. Os mesmos grupos de bytes que o ataque altera são zerados em toda
entrada (treino, validação e teste). Como o ataque só mexe neles, o arquivo adulterado e o original ficam idênticos para o
modelo (o script confere isso): **o ataque de A18 deixa de ter efeito por construção**, e o que se mede é o preço. Seeds 42–61,
mesmas divisões nas duas condições, treino na CPU. Métricas e teste fixados antes de rodar: t pareado de A4 no teste interno,
com Holm sobre 8 hipóteses. Saídas em `results/analises/defesa_adulteracao/`.

**Acurácia balanceada** (média de 20 seeds)

| Modelo | Interno: com os campos | Interno: sem | 2024: com os campos | 2024: sem |
|---|---|---|---|---|
| Random Forest, bytes | 0,951 | 0,958 | 0,866 | 0,867 |
| Random Forest, campos | 0,986 | 0,985 | 0,944 | 0,918 |
| RNN | 0,940 | 0,950 | 0,807 | 0,802 |
| GRU | 0,946 | 0,964 | 0,827 | 0,841 |

**Ransomwares detectados no teste interno com cerca de 1% de falsos positivos**

| Modelo | Com os campos | Sem |
|---|---|---|
| Random Forest, bytes | 80,2% | 84,0% |
| Random Forest, campos | 97,9% | 96,9% |
| RNN | 48,6% | 66,9% |
| GRU | 77,2% | 76,3% |

**Leitura.**

1. **A defesa sai praticamente de graça no teste interno.** Nenhum modelo perde de forma significativa; os que leem bytes têm
   média um pouco maior sem os campos (0,7 a 1,8 ponto, não significativo).
2. **A GRU, o caso mais frágil, passa a detectar 96,8% dos ransomwares mesmo adulterados**, contra 16,7% no pior ataque de A18.
3. **No conjunto de 2024 o único custo claro é no Random Forest com campos** (0,944 → 0,918). Nos demais, a mudança é de até
   1,4 ponto.

**Para o texto.** "Remover da entrada os campos que o atacante pode editar anulou o ataque testado sem perda significativa no
teste interno." Evitar "o modelo ficou robusto a adulteração": só esse ataque foi anulado.

**Limitações.** Um atacante que conheça a defesa pode alterar outros bytes que ficaram na entrada (tamanhos, versões,
preenchimento após a tabela de seções, conteúdo que o programa não usa); esse ataque adaptado não foi testado. A comparação no
conjunto de 2024 é descritiva.

**Reproduzir:** `python analises/defesa_adulteracao.py` (ambiente `torch`; roda na CPU).

### A24. Treinar com o RanDS melhora o desempenho fora do dataset?

**Motivação.** Em A21 quase todos os modelos pioraram em dados de outros grupos, treinados com cerca de 1.300 arquivos de uma
única origem. A pergunta é quanto disso se resolve com mais dados e mais variedade, e se as redes passam o Random Forest com
campos.

**Como foi testado.** `experimento/analises/treino_ampliado.py`, com protocolo fixado antes de rodar. O treino passa a ser o dataset
original mais os ransomwares e programas legítimos do RanDS (33.922 arquivos, 27% ransomware). Cada base é dividida 70/15/15
separadamente, então o teste do original é o mesmo de sempre. **O MarauderMap, o Goodware Dataset e o conjunto de 2024 nunca
entram em treino nem em validação.** Seeds 42 a 44. "Antes" são os mesmos modelos treinados só no original (A21), medidos nos
mesmos arquivos; o script confere que as previsões repetem as de A21.

**Acurácia balanceada, antes → depois**

| Modelo | RanDS (teste) | MarauderMap + Goodware | 2024 | Teste original |
|---|---|---|---|---|
| Random Forest, campos | 0,817 → 0,989 | 0,868 → 0,897 | 0,953 → 0,922 | 0,982 → 0,988 |
| Random Forest, campos sem origem | 0,825 → 0,984 | 0,880 → 0,884 | 0,937 → 0,886 | 0,978 → 0,970 |
| Random Forest, bytes | 0,668 → 0,967 | 0,810 → 0,838 | 0,880 → 0,810 | 0,939 → 0,944 |
| Regressão logística | 0,614 → 0,923 | 0,789 → 0,765 | 0,824 → 0,597 | 0,924 → 0,841 |
| CNN Xception | 0,743 → 0,984 | 0,795 → 0,872 | 0,884 → 0,884 | 0,943 → 0,977 |
| CNN pequena | 0,734 → 0,969 | 0,807 → 0,840 | 0,898 → 0,809 | 0,962 → 0,951 |
| Média CNN + RNN | 0,794 → 0,983 | 0,773 → 0,875 | 0,863 → 0,886 | 0,949 → 0,985 |
| Média CNN + LSTM | 0,765 → 0,983 | 0,793 → 0,875 | 0,877 → 0,883 | 0,946 → 0,971 |
| Média CNN + GRU | 0,779 → 0,984 | 0,801 → 0,874 | 0,864 → 0,904 | 0,951 → 0,978 |
| Conv + RNN | 0,767 → 0,968 | 0,719 → 0,856 | 0,833 → 0,869 | 0,955 → 0,968 |
| Conv + LSTM | 0,750 → 0,974 | 0,786 → 0,855 | 0,853 → 0,888 | 0,961 → 0,965 |
| Conv + GRU | 0,735 → 0,968 | 0,724 → 0,847 | 0,849 → 0,923 | 0,948 → 0,961 |
| RNN | 0,753 → 0,968 | 0,646 → 0,842 | 0,772 → 0,851 | 0,934 → 0,953 |
| LSTM | 0,716 → 0,970 | 0,711 → 0,866 | 0,834 → 0,889 | 0,931 → 0,958 |
| GRU | 0,728 → 0,975 | 0,750 → 0,861 | 0,828 → 0,889 | 0,943 → 0,954 |
| IRNN | 0,706 → 0,965 | 0,723 → 0,828 | 0,745 → 0,775 | 0,908 → 0,949 |
| BiLSTM | 0,735 → 0,965 | 0,734 → 0,842 | 0,854 → 0,880 | 0,940 → 0,949 |
| BiGRU | 0,720 → 0,968 | 0,695 → 0,844 | 0,841 → 0,832 | 0,947 → 0,947 |
| Transformer | 0,676 → 0,962 | 0,664 → 0,829 | 0,812 → 0,830 | 0,920 → 0,923 |

**MarauderMap + Goodware: de onde vem o ganho**

| Modelo | Ransomware detectado | Legítimo reconhecido | Diferença na acurácia balanceada, em pontos (IC 95%) |
|---|---|---|---|
| Random Forest, campos | 81% → 82% | 92% → 97% | +2,9 (+1,4 a +4,3) |
| Random Forest, campos sem origem | 83% → 81% | 93% → 96% | +0,4 (-1,0 a +1,6) |
| Random Forest, bytes | 80% → 71% | 82% → 97% | +2,8 (+1,1 a +4,6) |
| CNN Xception | 71% → 80% | 88% → 94% | +7,7 (+6,1 a +8,9) |
| Média CNN + RNN | 71% → 80% | 83% → 95% | +10,2 (+8,7 a +11,5) |
| GRU | 74% → 78% | 76% → 94% | +11,1 (+9,5 a +12,6) |
| RNN | 72% → 75% | 58% → 93% | +19,6 (+17,9 a +21,2) |

**Conjunto de 2024**

| Modelo | 2024 inteiro (394) | Diferença, em pontos (IC 95%) | Sem quase-duplicatas do RanDS (299) |
|---|---|---|---|
| Random Forest, campos | 0,953 → 0,922 | -3,2 (-6,1 a -0,2) | 0,926 → 0,924 |
| Random Forest, campos sem origem | 0,937 → 0,886 | -5,0 (-8,1 a -2,2) | 0,906 → 0,893 |
| Random Forest, bytes | 0,880 → 0,810 | -7,0 (-11,2 a -2,8) | 0,749 → 0,797 |
| CNN Xception | 0,884 → 0,884 | -0,0 (-3,5 a +3,5) | 0,831 → 0,903 |
| Média CNN + RNN | 0,863 → 0,886 | +2,3 (-0,8 a +5,4) | 0,781 → 0,889 |
| GRU | 0,828 → 0,889 | +6,1 (+2,8 a +9,5) | 0,720 → 0,855 |
| RNN | 0,772 → 0,851 | +7,9 (+4,3 a +11,3) | 0,699 → 0,846 |

**Leitura.**

1. **No teste do próprio RanDS o salto é grande** (de 0,61–0,83 para 0,92–0,99). É esperado: agora o modelo viu arquivos da
   mesma coleta. Esse número não vale como generalização.
2. **Nas fontes que ficaram fora do treino também há ganho, principalmente nas redes** (RNN +19,6 pontos, Transformer +16,5,
   LSTM +15,5). O ganho vem sobretudo de reconhecer melhor os programas legítimos.
3. **O Random Forest com campos continua na frente** (0,897), mas a vantagem sobre a melhor combinação das redes caiu para
   cerca de 2 pontos.
4. **No conjunto de 2024 o resultado é misto:** várias redes melhoram, os Random Forests e a CNN pequena pioram. Parte do
   conjunto de 2024 tem arquivos quase iguais a arquivos do RanDS; sem eles (e com apenas 57 programas legítimos restantes), o
   "antes" é pior e quase todas as redes melhoram.
5. **No teste original quase nada se perde** (no máximo cerca de 1 ponto), exceto na regressão logística, que cai 8 pontos.

**Para o texto.** "Ampliar o treino com uma segunda coleta melhorou o desempenho em dados de terceiros que não participaram do
treino, sobretudo nas redes neurais; o Random Forest com campos interpretados permaneceu com o melhor resultado."

**Limitações.** Três seeds. Os intervalos são por bootstrap pareado das amostras e não incluem a variação entre treinos. O
ganho em fontes novas foi medido numa única combinação de bases.

**Reproduzir:** `python analises/treino_ampliado.py` e `python analises/treino_ampliado_resumo.py` (ambiente `torch`, depois
dos comandos de A21). Saídas em `results/analises/treino_ampliado/`.

### A25. O cabeçalho permite separar ransomware de outro malware?

**Motivação.** Em A22 os modelos não distinguiam ransomware de outro malware, mas nunca tinham visto outro malware no treino.

**Como foi testado.** O mesmo treino de A24, acrescentando os outros malwares do RanDS (70/15/15) na classe "não é
ransomware" (40.700 arquivos, 23% ransomware). Mesmas divisões de A24, para comparar sem × com. Seeds 42 a 44. O teste usa os
arquivos do RanDS fora do treino.

**No teste do RanDS, sem → com outro malware no treino** (limiar 0,5)

| Modelo | Ransomware detectado | Outro malware acusado | Legítimo acusado | AUC ransomware × outro malware |
|---|---|---|---|---|
| Random Forest, campos | 98% → 93% | 82% → 3% | 0% → 0% | 0,897 → 0,988 |
| Random Forest, campos sem origem | 97% → 93% | 74% → 4% | 1% → 0% | 0,896 → 0,981 |
| Random Forest, bytes | 94% → 89% | 43% → 2% | 0% → 0% | 0,928 → 0,983 |
| CNN pequena | 95% → 90% | 71% → 6% | 1% → 1% | 0,828 → 0,969 |
| Conv + LSTM | 96% → 90% | 70% → 6% | 1% → 0% | 0,858 → 0,971 |
| GRU | 96% → 89% | 74% → 5% | 1% → 0% | 0,874 → 0,967 |
| RNN | 95% → 87% | 65% → 5% | 1% → 1% | 0,860 → 0,963 |

**Nas fontes fora do treino, sem → com**

| Modelo | MarauderMap: ransomware detectado | 2024: ransomware detectado | MarauderMap + Goodware: acurácia balanceada |
|---|---|---|---|
| Random Forest, campos | 82% → 41% | 92% → 85% | 0,897 → 0,700 |
| Random Forest, campos sem origem | 81% → 46% | 85% → 73% | 0,884 → 0,725 |
| Random Forest, bytes | 71% → 32% | 70% → 41% | 0,838 → 0,659 |
| CNN pequena | 75% → 54% | 80% → 58% | 0,840 → 0,762 |
| Conv + LSTM | 76% → 57% | 85% → 70% | 0,855 → 0,777 |
| GRU | 78% → 50% | 87% → 62% | 0,861 → 0,743 |
| RNN | 75% → 42% | 84% → 59% | 0,842 → 0,701 |

**Leitura.**

1. **Sim, dentro da mesma coleta.** O alarme em outro malware cai de 43–82% para 2–7%, e a AUC entre os dois sobe para
   0,96–0,99, ao custo de 5 a 8 pontos na detecção de ransomware.
2. **Fora da coleta, não se sustenta.** Nos ransomwares do MarauderMap a detecção cai muito (no Random Forest com campos, de
   82% para 41%). Parte do que o modelo aprendeu como "ransomware" é específico das famílias e da coleta do RanDS.
3. Trojan bancário e worm são os tipos mais confundidos com ransomware (até 26% e 31% acusados).

**Para o texto.** "Quando outros tipos de malware são incluídos no treino, o cabeçalho permite separá-los de ransomware nos
dados da mesma coleta, mas o modelo resultante detecta bem menos ransomware de outras fontes." Evitar afirmar que o modelo
identifica ransomware entre malwares em geral.

**Limitações.** Treino e teste dividem as mesmas famílias de outro malware, o que favorece o resultado dentro da coleta. Três
seeds, análise descritiva.

**Reproduzir:** os comandos de A24.

### A26. Os modelos reconhecem famílias de ransomware que nunca viram, com 131 famílias?

**Motivação.** A5 fez essa pergunta com as famílias do dataset original. O RanDS tem muito mais famílias e amostras.

**Como foi testado.** Só o RanDS (o original repete famílias com outros nomes). Validação cruzada de 5 partes em que cada
família de ransomware fica inteira numa parte; o controle são 5 partes aleatórias. Os programas legítimos são divididos ao
acaso nos dois casos. Seed 42.

**Partes aleatórias → famílias fora do treino**

| Modelo | Ransomware detectado | Média por família | Famílias com menos de 50% (de 52) | AUC por parte |
|---|---|---|---|---|
| Random Forest, campos | 98% → 91% | 91% → 75% | 0 → 9 | 1,000 → 0,998 |
| Random Forest, campos sem origem | 97% → 83% | 88% → 70% | 0 → 10 | 0,998 → 0,995 |
| Random Forest, bytes | 93% → 67% | 76% → 37% | 5 → 38 | 0,997 → 0,991 |
| CNN pequena | 95% → 86% | 82% → 65% | 2 → 13 | 0,995 → 0,978 |
| Conv + LSTM | 96% → 88% | 84% → 68% | 1 → 12 | 0,997 → 0,990 |
| GRU | 96% → 89% | 84% → 66% | 1 → 10 | 0,996 → 0,985 |
| RNN | 95% → 83% | 83% → 60% | 0 → 16 | 0,992 → 0,982 |

"Média por família" dá o mesmo peso a cada uma das 52 famílias com pelo menos 20 amostras.

**Leitura.**

1. **Família nova é bem mais difícil.** No Random Forest com campos a detecção cai de 98% para 91%, e a média por família, de
   91% para 75%: as famílias grandes escondem as que falham.
2. **O Random Forest com bytes é o que mais sofre** (38 das 52 famílias abaixo de 50%): ele reconhece principalmente o que já
   viu.
3. **Algumas famílias quase passam despercebidas** quando são novas. No Random Forest com campos: Qilin (8%), LockFile (23%) e
   WannaCry (23%).
4. A AUC continua alta: o modelo ainda tende a dar nota maior ao ransomware novo que aos programas legítimos, mas muitas
   notas ficam abaixo de 0,5.

**Para o texto.** "Com famílias inteiras fora do treino, a detecção média por família caiu de 91% para 75% no melhor modelo."

**Limitações.** Uma seed. Nomes de família vêm de antivírus, e famílias diferentes podem compartilhar código ou
empacotador, o que facilita o teste.

**Reproduzir:** os comandos de A24.

### A27. Um modelo treinado no passado funciona no futuro?

**Motivação.** Num uso real o modelo é treinado com arquivos antigos e recebe arquivos que apareceram depois. A divisão
aleatória não mede isso.

**Como foi testado.** Só o RanDS. Treino e validação com arquivos até 2022 (26.390 de treino, 19% ransomware). Teste no
passado (15% do mesmo período, fora do treino) e no futuro (2023 a 2025, 5.494 ransomwares e 3.418 programas legítimos).
Seeds 42 a 44.

**Passado → futuro**

| Modelo | Acurácia balanceada | Ransomware detectado | No futuro: famílias já vistas | No futuro: famílias novas |
|---|---|---|---|---|
| Random Forest, campos | 0,983 → 0,967 | 97% → 95% | 97% | 55% |
| Random Forest, campos sem origem | 0,977 → 0,952 | 96% → 91% | 94% | 30% |
| Random Forest, bytes | 0,948 → 0,911 | 90% → 85% | 87% | 19% |
| CNN pequena | 0,952 → 0,935 | 91% → 89% | 91% | 32% |
| Conv + LSTM | 0,969 → 0,948 | 95% → 92% | 94% | 41% |
| GRU | 0,962 → 0,943 | 94% → 91% | 93% | 23% |
| RNN | 0,957 → 0,931 | 93% → 89% | 91% | 22% |

**Leitura.**

1. **A queda geral é pequena** (1,6 a 3,7 pontos de acurácia balanceada).
2. **Ela é pequena porque quase todo o ransomware do futuro é de famílias já vistas.** Nos 191 de famílias novas, a detecção
   cai para 19–55%. Confirma A26.

**Para o texto.** "O modelo envelhece pouco enquanto as famílias continuam as mesmas; o risco está nas famílias novas."

**Limitações.** O RanDS não documenta o significado da coluna `Year`. Ela é compatível com a data em que o arquivo apareceu:
fica a até um ano da data de compilação do cabeçalho em 67–73% dos casos, e raramente é anterior a ela. Mas isso não está
confirmado. Os programas legítimos são em maioria antigos, então o passado e o futuro também diferem neles. Três seeds.

**Reproduzir:** os comandos de A24.

### A28. Dá para reduzir o alarme falso fora do dataset só mudando o limiar?

**Motivação.** Em A21 muitos programas legítimos de fora foram acusados. Mudar o limiar é muito mais barato que treinar de
novo.

**Como foi testado.** `experimento/analises/limiar_externo.py`, sobre as previsões salvas de A21 (20 seeds), sem treinar nada. Supõe que
quem usa o modelo tem uma amostra dos programas legítimos do próprio ambiente: o limiar é o menor que acusa no máximo 10%
deles, e é medido no restante. 20 sorteios por seed.

**Alarme falso / ransomware detectado** (ajuste com 500 programas legítimos, alvo de 10%)

| Modelo | RanDS: limiar 0,5 | RanDS: ajustado | MarauderMap + Goodware: limiar 0,5 | MarauderMap + Goodware: ajustado |
|---|---|---|---|---|
| Random Forest, campos | 28% / 94% | 10% / 87% | 9% / 82% | 10% / 84% |
| Random Forest, campos sem origem | 22% / 87% | 10% / 73% | 7% / 83% | 10% / 87% |
| Random Forest, bytes | 44% / 77% | 10% / 13% | 20% / 82% | 10% / 60% |
| CNN Xception | 29% / 83% | 10% / 56% | 10% / 78% | 10% / 78% |
| Média CNN + RNN | 28% / 87% | 10% / 60% | 11% / 77% | 10% / 74% |
| GRU | 32% / 76% | 10% / 36% | 17% / 70% | 10% / 46% |
| RNN | 34% / 84% | 10% / 32% | 26% / 66% | 10% / 36% |

**Tamanho da amostra** (Random Forest com campos, RanDS)

| Programas legítimos usados no ajuste | Alarme falso | Ransomware detectado |
|---|---|---|
| 50 | 12% | 88% |
| 100 | 11% | 88% |
| 500 | 10% | 87% |

**Leitura.**

1. **Funciona no Random Forest com campos:** no RanDS o alarme falso cai de 28% para 10% e a detecção continua em 87%.
2. **Nos modelos que leem bytes o preço é alto:** no RanDS, para chegar a 10% de alarme falso eles deixam de detectar de
   40% a 87% do ransomware. O problema deles é a ordem das notas, que o limiar não muda.
3. **Cinquenta programas legítimos já dão um resultado parecido** com o de quinhentos.

**Para o texto.** "No modelo com campos interpretados, calibrar o limiar com poucas dezenas de programas legítimos do ambiente
de uso reduziu os falsos positivos sem grande perda de detecção."

**Limitações.** O alvo é cumprido em média; numa amostra pequena o alarme falso real varia. Análise descritiva.

**Reproduzir:** `python analises/limiar_externo.py` (depois dos comandos de A21).

### A29. Quantos dados de treino bastam? (curva de aprendizado)

**Motivação.** A24 comparou só dois tamanhos de treino. Falta saber se o desempenho ainda subiria com mais arquivos.

**Como foi testado.** `experimento/analises/curva_aprendizado.py`. Subconjuntos de 1.000, 5.000 e 15.000 arquivos do treino de A24,
com a mesma proporção de cada base e classe; o menor está contido no maior. O ponto de 33.922 são os modelos de A24.
Validação de A24 inteira, seeds 42 a 44. Saídas em `results/analises/curva_aprendizado/`.

**Acurácia balanceada nas outras fontes (MarauderMap e Goodware Dataset, fora do treino)**

| Modelo | 1.000 | 5.000 | 15.000 | 33.922 |
|---|---|---|---|---|
| Random Forest, campos | 0,772 | 0,866 | 0,884 | 0,897 |
| Random Forest, campos sem origem | 0,824 | 0,860 | 0,875 | 0,884 |
| CNN Xception | 0,810 | 0,841 | 0,855 | 0,872 |
| GRU | 0,729 | 0,808 | 0,820 | 0,861 |
| Convoluções + LSTM | 0,681 | 0,849 | 0,844 | 0,855 |
| RNN | 0,636 | 0,791 | 0,813 | 0,842 |
| CNN pequena | 0,786 | 0,824 | 0,843 | 0,840 |
| Random Forest, bytes | 0,696 | 0,782 | 0,821 | 0,838 |

**Acurácia balanceada no conjunto de 2024 (fora do treino)**

| Modelo | 1.000 | 5.000 | 15.000 | 33.922 |
|---|---|---|---|---|
| Random Forest, campos | 0,844 | 0,888 | 0,917 | 0,922 |
| Random Forest, campos sem origem | 0,794 | 0,836 | 0,869 | 0,886 |
| CNN Xception | 0,768 | 0,831 | 0,883 | 0,884 |
| GRU | 0,643 | 0,789 | 0,831 | 0,889 |
| Convoluções + LSTM | 0,660 | 0,820 | 0,884 | 0,888 |
| RNN | 0,570 | 0,764 | 0,837 | 0,851 |
| CNN pequena | 0,657 | 0,777 | 0,821 | 0,809 |
| Random Forest, bytes | 0,632 | 0,635 | 0,729 | 0,810 |

**Leitura.**

1. **O maior ganho vem no começo.** Nas outras fontes, passar de 1.000 para 5.000 arquivos rende de 3 a 17 pontos.
2. **Depois o ganho fica pequeno.** De 15.000 para 33.922 (mais que o dobro), nas outras fontes ele é de no máximo 4
   pontos. No conjunto de 2024, a GRU (6 pontos) e o Random Forest com bytes (8) ainda subiam.
3. **O Random Forest com campos precisa de menos dados.** Com 5.000 arquivos (0,866 nas outras fontes), supera todos os
   modelos que leem bytes treinados com 33.922, menos a Xception (0,872).

**Para o texto.** "O benefício de ampliar o treino diminuiu rapidamente: nas fontes mantidas fora do treino, mais que dobrar
o número de arquivos, de 15 mil para 34 mil, acrescentou no máximo 4 pontos de acurácia balanceada."

**Limitações.** São 3 seeds, sem teste estatístico: diferenças de 1 ou 2 pontos podem ser ruído. A curva vale para mais
arquivos das mesmas coletas (original e RanDS); não diz o que aconteceria com dados de fontes novas no treino.

**Reproduzir:** `python analises/curva_aprendizado.py` (depois de `treino_ampliado.py`).

### A30. Treinar com mais dados torna o modelo mais difícil de enganar?

**Motivação.** Em A18, copiar para o ransomware campos de programas legítimos derrubou a detecção. A pergunta é se o treino
ampliado de A24 resolve isso sozinho ou se a defesa de A23 continua necessária.

**Como foi testado.** `experimento/analises/adulteracao_ampliado.py`. O ataque mais forte de A18 (melhor de 20 programas legítimos, com
todos os campos) contra os modelos já treinados antes (só o original) e depois (original + RanDS), com os mesmos doadores.
Alvos: ransomwares do teste interno e do MarauderMap. Seeds 42 a 44. Nenhum arquivo é gravado ou executado.

**Ransomwares detectados, antes → depois de treinar com o RanDS**

| Modelo | Teste interno: sem ataque | Teste interno: atacado | MarauderMap: sem ataque | MarauderMap: atacado |
|---|---|---|---|---|
| Random Forest, campos | 98% → 98% | 86% → 53% | 81% → 82% | 68% → 69% |
| Random Forest, bytes | 93% → 90% | 66% → 42% | 80% → 71% | 63% → 54% |
| CNN Xception | 92% → 98% | 59% → 56% | 71% → 80% | 49% → 64% |
| RNN | 94% → 94% | 68% → 43% | 72% → 75% | 40% → 38% |
| GRU | 94% → 94% | 27% → 27% | 74% → 78% | 15% → 35% |

**Leitura.**

1. **Mais dados não protegem.** No teste interno, três dos cinco modelos ficam mais fáceis de enganar, inclusive o Random
   Forest com campos.
2. **No MarauderMap o efeito é misto:** a GRU e a Xception melhoram, os outros ficam parecidos ou pioram.
3. **A defesa de A23 continua necessária.**

**Para o texto.** "Ampliar os dados de treino não tornou os modelos resistentes à adulteração do cabeçalho."

**Limitações.** Três seeds. A defesa de A23 não foi repetida com o treino ampliado.

**Reproduzir:** `python analises/adulteracao_ampliado.py` (ambiente `torch`, depois de A24).

### A31. Treinar com o RanDS corrige o ponto fraco em 64 bits e em arquivos compactados?

**Motivação.** Ransomware de 64 bits é menos detectado desde A1 e A21.

**Como foi testado.** `experimento/analises/recortes_e_combinacao.py`, sobre as previsões salvas. Antes × depois do RanDS nos mesmos
arquivos, seeds 42 a 44. O MarauderMap fica fora do treino nos dois casos; a coluna do RanDS usa os 15% de teste.

**Ransomwares detectados, antes → depois**

| Modelo | MarauderMap, 32 bits (870) | MarauderMap, 64 bits (64) | MarauderMap, com UPX (84) | RanDS, 64 bits (cerca de 49) |
|---|---|---|---|---|
| Random Forest, campos | 82% → 84% | 70% → 62% | 60% → 79% | 82% → 91% |
| Random Forest, campos sem origem | 84% → 83% | 68% → 56% | 64% → 79% | 66% → 88% |
| Random Forest, bytes | 81% → 73% | 67% → 42% | 65% → 74% | 75% → 77% |
| CNN Xception | 72% → 82% | 52% → 57% | 50% → 77% | 60% → 89% |
| GRU | 76% → 79% | 55% → 60% | 77% → 76% | 43% → 74% |
| RNN | 73% → 76% | 47% → 59% | 69% → 71% | 37% → 73% |

**Leitura.**

1. **Dentro do RanDS, a detecção em 64 bits sobe bastante** nas redes.
2. **Fora dele, não há melhora consistente:** no MarauderMap alguns modelos melhoram e outros pioram, e os 64 bits continuam
   de 17 a 31 pontos abaixo dos 32 bits.
3. **Em arquivos compactados com UPX há melhora** nos Random Forests e na Xception; na RNN e na GRU quase nada muda.

**Para o texto.** "A menor detecção de ransomware de 64 bits persistiu em dados de outra fonte, mesmo com o treino ampliado."

**Limitações.** São só 64 arquivos de 64 bits no MarauderMap. O RanDS tem muito mais programas legítimos de 64 bits (12.938)
que ransomwares de 64 bits (327), o que pode explicar parte do resultado, mas isso não foi testado.

**Reproduzir:** `python analises/recortes_e_combinacao.py`.

### A32. Juntar o Random Forest com campos e a CNN melhora o resultado?

**Motivação.** Os dois melhores modelos olham o cabeçalho de formas diferentes (campos interpretados × imagem) e poderiam se
complementar.

**Como foi testado.** `experimento/analises/recortes_e_combinacao.py`. Média simples das notas dos dois, limiar 0,5. "Só o original" usa
20 seeds (A21); "com o RanDS", 3 (A24). Intervalos por *bootstrap* pareado das amostras.

**Acurácia balanceada**

| Treino e teste | Random Forest, campos | CNN Xception | Média dos dois | Média − Random Forest, em pontos (IC 95%) |
|---|---|---|---|---|
| Só o original: RanDS | 0,832 | 0,770 | 0,799 | -3,3 (-3,6 a -3,0) |
| Só o original: MarauderMap + Goodware | 0,866 | 0,838 | 0,854 | -1,2 (-2,2 a -0,2) |
| Com o RanDS: MarauderMap + Goodware | 0,897 | 0,872 | 0,883 | -1,4 (-2,1 a -0,7) |
| Com o RanDS: 2024 | 0,922 | 0,884 | 0,904 | -1,8 (-3,8 a +0,1) |

**Leitura.**

1. **Não melhora.** A média fica abaixo do Random Forest com campos sozinho em todos os testes de fora.
2. A Xception acerta parte dos erros do Random Forest, mas erra em muitos casos que ele acertava, e a média não compensa.

**Para o texto.** "A combinação por média das notas do Random Forest com campos e da CNN não superou o Random Forest sozinho."

**Limitações.** Só a média simples foi testada. Um combinador treinado na validação não foi avaliado.

**Reproduzir:** `python analises/recortes_e_combinacao.py`.

### Figuras para a monografia (P5)

`experimento/analises/resultados_TCC_ransomwares.ipynb` desenha as figuras a partir das métricas e previsões salvas, com matplotlib e seaborn (ambiente
`base`). Para gravá-las em PDF e PNG em `docs/figuras/`, mude `EXPORTAR` para `True` na primeira célula de código e
execute o notebook. Ainda não foram exportadas. Os títulos ficam para a legenda do LaTeX, que precisa dizer:

| Figura | O que mostra | O que a legenda deve informar |
|---|---|---|
| `curva_aprendizado` | Acurácia balanceada conforme o tamanho do treino, em dois testes fora dele | Média de 3 divisões; escala logarítmica no eixo do tamanho |
| `matriz_confusao` | Acertos e erros por classe | Teste interno, limiar 0,5; média de 20 divisões, com 169 goodwares e 109 ransomwares em cada |
| `curva_roc` | ROC no teste interno e no conjunto de 2024 | Média vertical das 20 curvas; a AUC é a média das 20 |
| `curvas_loss` | Treino e validação por época | Linha: mediana das divisões; faixa: percentis 10 a 90; só épocas em que ao menos metade delas ainda treinava |
| `comparacao_protocolos` | Acurácia balanceada nos três testes | Pontos claros: rodadas (20, 25 e 20); barra: desvio-padrão |
| `importancia_bytes` | Regiões do PE e importância (A12) | Queda média da AUC em 20 divisões |
| `embedding_capacidade` | Representação × parâmetros (A13) | Pontos claros: as 20 divisões; barra: desvio-padrão |
| `comparacao_cnn` | CNN, CNN pequena e híbridos contra as recorrentes nos três testes (A14 a A16) | Critério de parada do TCC; pontos claros: rodadas (20, 25 e 20); barra: desvio-padrão |
| `adulteracao` | Ransomwares detectados sem ataque e com o cabeçalho adulterado (A18) | Teste interno, limiar 0,5; média de 20 divisões; nenhum arquivo executado |
| `testes_externos` | Acurácia balanceada no teste interno, no RanDS e nas outras fontes (A21) | Treino só no dataset original; pontos claros: as 20 divisões; barra: desvio-padrão |
| `treino_ampliado` | Antes e depois de treinar com o RanDS, em dados fora do treino (A24) | Círculo vazio: só o dataset original; cheio: com o RanDS; média de 3 divisões |

O notebook também resume a A14 à A17 nas seções 7 (CNN do grupo) e 8 (arquivo inteiro), com tabelas e testes, as A21, A22 e
A24 a A28 nas seções 9 (dados de outros grupos) e 10 (treino ampliado), e as A18 a A20 e A23 na seção 11 (uso mais exigente).

As barras de desvio-padrão descrevem a variação entre rodadas e não servem para julgar significância; para isso, ver os testes
pareados.

---

## Melhorias propostas

**P1. Divisão por família de ransomware.** Na divisão principal, variantes da mesma família aparecem no
treino e no teste. Separar famílias inteiras mede a capacidade de reconhecer **famílias nunca vistas** —
o cenário relevante para *zero-day*, discutido no artigo de 2025 em *Applied Sciences*.
**Executado em 2026-12-03: ver A5.**

**P2. Validação cruzada estratificada (k = 5 ou 10)** em vez de cinco divisões aleatórias,
para que cada amostra seja testada exatamente uma vez e os desvios sejam comparáveis aos
de Moreira et al. (2023).

**P3. Busca de hiperparâmetros na validação** (tamanho do bloco, `hidden_size`,
`embedding_dim`, taxa de aprendizado, dropout), com o teste usado só no fim. Um *grid*
pequeno é suficiente para um TCC; registrar o espaço buscado. **Executado em parte em 2026-12-03 (A8):** Transformer,
IRNN, GRU e RNN, variando taxa de aprendizado, dropout, camadas, clipping e escala da identidade.

**P4. Teste estatístico entre modelos.** Com as cinco seeds pareadas, um teste de Wilcoxon
ou t pareado (ou McNemar numa única divisão) diz se a diferença RNN × GRU × Random Forest
é maior que o ruído. **Executado em 2026-12-02 para as ablações da RNN (A4)
e em 2026-12-03 entre os modelos (A6).**

**P5. Figuras para a monografia.** Matriz de confusão, curva ROC dos modelos e curvas de
loss por época (já salvas em `training_history.csv`); requer `matplotlib`.
**Executado em 2026-12-04: ver "Figuras para a monografia".**

**P6. Interpretação.** Importância por posição de byte (Random Forest) e mapeamento das
posições mais importantes para os campos do cabeçalho PE (lembrando que o deslocamento do
cabeçalho PE varia com o campo `e_lfanew`, byte 60, que aparece entre os mais importantes).
**Executado em 2026-12-04, também com RNN e GRU: ver A12.**

**P6b. Separar capacidade de representação.** Repetir a ablação sem *embedding* com
`hidden_size` maior, até igualar o número de parâmetros, para saber se o ganho da D2 vem da
representação categórica ou só de ter mais parâmetros. **Executado em 2026-12-04: ver A13.**

**P7. Desbalanceamento.** Se o recall de ransomware ficar baixo, testar `pos_weight` na
`BCEWithLogitsLoss` em vez de reamostrar os dados.

**P9. Vieses de arquitetura e de origem nas redes.** Executado em 2026-12-02: ver A3.

**P10. Viés de origem dos goodwares.** A exploração dos dados (`experimento/analises/exploracao_dados.ipynb`,
seção 8.2) mostrou que cerca de 60% dos goodwares são componentes do próprio Windows, com a mesma
"marca de fábrica" (linker 14.13, que nenhum ransomware tem, além de data de compilação
reprodutível e Control Flow Guard, raros em ransomware). O viés de 64 bits (A1) é parte disso. **Executado em 2026-11-08 (baselines, A2)
e 2026-12-02 (redes, A3).**

**P11. Baseline com campos decodificados.** Na mesma exploração (seção 7.2), um Random Forest sobre
41 campos interpretados do cabeçalho chegou a 0,990 de acurácia balanceada, contra 0,953 com os
1.024 bytes crus (validação cruzada de 5 partes). Incluir esse baseline no protocolo principal sustenta
a discussão sobre representação (bytes crus × campos), lembrando que os campos mais úteis também
registram a origem das amostras (P10). **Executado em 2026-12-04: ver A11.**

**P12. Validação externa com dados de outros grupos.** Registrado em 2026-12-03. **Executado em 2026-12-10, com o RanDS
além das duas bases abaixo: ver A21 e A22.** Em vez de limitar as amostras por família, a análise informa também a média
por família. O plano original era:

- **Opção preferida:** ransomwares do [MarauderMap](https://github.com/THU-WingTecher/MarauderMap) (ICSE 2024; 7.796 amostras
  de 95 famílias, distribuídas pelos autores) com goodwares do
  [Goodware Dataset](https://data.mendeley.com/datasets/cv3v9szdn7/3) (2.000 programas). Antes de usar: confirmar que o link
  do Google Drive funciona, remover as amostras repetidas dos nossos dois conjuntos e limitar as amostras por família
  (LockBit é 29% do total).
- **Descartado por ora:** [MLRan](https://github.com/faithfulco/mlran). Publica hashes e features de comportamento, não os
  executáveis; obter os arquivos depende de convite do VirusShare ou de buscar hash por hash.
- **Cuidado:** são ransomwares ativos. Não extrair; ler só os 1.024 bytes em memória, como em `experimento/analises/extrair_teste_2024.py`.

**P13. Comparação com a CNN do grupo.** **Executado em 2026-12-04: ver A14.**
Registrado em 2026-12-03 e atualizado após a leitura do artigo. O *Xception ColSeq*
(Moreira, Moreira e Sales Jr., 2023, DOI [10.1016/j.cose.2023.103265](https://doi.org/10.1016/j.cose.2023.103265)) converte
o cabeçalho em imagem colorida e a classifica com uma Xception treinada do zero. Pergunta: **para os mesmos bytes, é
melhor tratá-los como sequência (RNN) ou como imagem (CNN)?**

- **Resultados publicados (%):** acurácia 98,20, precisão 97,50, *recall* 98,76 e F1 98,12 neste dataset. Com famílias fora
  do treino, 93,84, 97,50, 89,77 e 92,27, em médias ponderadas. O Random Forest deles (100 árvores; o nosso usa 500) teve
  acurácia 96,51 e F1 96,35 neste dataset.
- **Imagem:** os 1.024 bytes formam uma matriz 32 × 32, em ordem sequencial. Cada valor recebe uma cor da paleta *spectral*
  invertida do Seaborn e ocupa 8 × 8 pixels. A entrada final é 256 × 256 × 3.
- **Modelo e treino:** Xception do Keras com pesos aleatórios e uma saída sigmoide; entropia cruzada binária; Adamax com
  taxa de 0,001; lotes de 32; até 35 épocas. A parada antecipada monitora a acurácia **de treino** (paciência de 10,
  variação mínima de 0,001).
- **Avaliação:** validação cruzada estratificada de 10 partes, repetida 10 vezes. Para famílias novas, uma família fica fora
  do treino por vez, com goodwares sorteados em igual número no teste (famílias com menos de 15 amostras são completadas
  até 30) e 10 repetições. Makop, MountLocker e Thanos tiveram *recall* abaixo de 50%.
- **Duplicatas:** o artigo não menciona remoção, e as tabelas usam as 1.023 amostras de ransomware completas. Aqui saíram
  308 (D1), dos quais 301 de ransomware.
- **Por que não comparar direto com esses números:** a divisão e as métricas são diferentes, e o tratamento das duplicatas
  pode não ser o mesmo.
- **Plano:** treinar a CNN no nosso protocolo (mesmas amostras, seeds 42–61 e teste pareado) em três cenários: divisão
  aleatória, famílias fora do treino (A5) e conjunto de 2024 (A9). Repetir com as duplicatas, para medir o efeito delas.
  Parada antecipada: a nossa (validação) na comparação principal e a do artigo (acurácia de treino) como verificação.
- **Cuidado:** o artigo não informa, por exemplo, a normalização dos pixels e as versões das bibliotecas. Sem o código, o
  texto deve falar em "reimplementação a partir do artigo", não em reprodução exata.

**P14. Combinar a CNN com as redes recorrentes.** Proposta em 2026-12-05, depois de A14: média das previsões e híbrido com
convoluções na entrada da rede recorrente. **Executado em 2026-12-05: ver A15.**

**P15. Separar o efeito da imagem do efeito do tamanho da CNN.** Proposta em 2026-12-05, depois de A14: uma CNN com tamanho
parecido com o das redes recorrentes. **Executado em 2026-12-05: ver A16.**

**P16. Usar as características do arquivo inteiro do conjunto de 2024.** Proposta em 2026-12-05: entropia, DLLs importadas e
n-gramas de opcodes, como referência do que o cabeçalho deixa de fora. **Executado em 2026-12-05: ver A17.**

**P17. Adulteração de campos do cabeçalho.** Proposta em 2026-12-10. **Executado: ver A18.** Defesa de treinar sem esses campos
testada em A23; falta um ataque adaptado a ela.

**P18. Desempenho com poucos falsos positivos e calibração.** Proposta em 2026-12-10. **Executado: ver A19.**

**P19. Remover também as quase-duplicatas.** Proposta em 2026-12-10. **Executado: ver A20.**

**P20 a P24. O que fazer com as bases novas.** Propostas e executadas em 2026-12-10: treinar com o RanDS (A24), ensinar o
que é outro malware (A25), deixar famílias fora do treino (A26), treinar no passado e testar no futuro (A27) e ajustar só
o limiar (A28).

**P25 a P28. Últimos testes com as bases novas.** Propostas em 2026-12-10: ataque ao cabeçalho com o treino ampliado (A30),
curva de aprendizado (A29), 64 bits e compactados (A31) e combinação do Random Forest com a CNN (A32).

**P8. Confirmar a versão do dataset** (`.1` ou `.2` no Mendeley Data) e citar a mesma na
monografia — pendência já registrada em `data/README.md`.

---

## Referências citadas neste arquivo

- BENGIO, Y.; SIMARD, P.; FRASCONI, P. Learning long-term dependencies with gradient descent
  is difficult. *IEEE Transactions on Neural Networks*, v. 5, n. 2, p. 157–166, 1994.
- PASCANU, R.; MIKOLOV, T.; BENGIO, Y. On the difficulty of training recurrent neural
  networks. In: *ICML*, 2013.
- NADEAU, C.; BENGIO, Y. Inference for the generalization error. *Machine Learning*, v. 52, n. 3,
  p. 239–281, 2003.
- LE, Q. V.; JAITLY, N.; HINTON, G. E. A simple way to initialize recurrent networks of rectified
  linear units. *arXiv:1504.00941*, 2015.
- VASWANI, A. et al. Attention is all you need. In: *NeurIPS*, 2017.
- RAFF, E. et al. Malware detection by eating a whole EXE. In: *AAAI Workshops*, 2018.
- MOREIRA, C. C.; MOREIRA, D. C.; SALES JR., C. S. Ransomware PE Header Feature Dataset.
  Mendeley Data, 2023. DOI 10.17632/p3v94dft2y.1.
- ALZAHRANI, S.; XIAO, Y.; ASIRI, S. RanDS: a large-scale open dataset of raw binaries and extracted features for
  ransomware research. *Computers & Security*, v. 167, 104909, 2026. DOI 10.1016/j.cose.2026.104909.
- HOU, Y.; GUO, L.; ZHOU, C.; XU, Y.; YIN, Z.; LI, S.; SUN, C.; JIANG, Y. An empirical study of data disruption by
  ransomware attacks. In: *ICSE*, 2024. DOI 10.1145/3597503.3639090. (Base MarauderMap:
  github.com/THU-WingTecher/MarauderMap.)
- FASCÌ, FISICHELLA, LAX, QIAN. Goodware Dataset. Mendeley Data. DOI 10.17632/cv3v9szdn7.3. Artigo associado em
  *Computers & Security*, v. 126, 103062, 2023.
