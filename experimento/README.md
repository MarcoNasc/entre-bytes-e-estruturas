# Experimento — RNN para detecção de ransomware (análise estática de PE)

Classificação binária (goodware × ransomware) a partir dos 1.024 primeiros bytes de executáveis PE,
tratando a sequência de bytes como entrada de uma rede recorrente (RNN, LSTM, GRU), com modelos
convencionais como referência.

**Todas as decisões metodológicas, com justificativa e ablações, estão em [DECISOES.md](DECISOES.md).**

## Como rodar

Ambiente conda `torch` (PyTorch com CUDA). Dependências em `requirements.txt`. As versões exatas, a GPU e o SHA-256 dos dados estão em `ambiente/`, gerados por `python registrar_ambiente.py`.

```bash
conda env create -f ambiente/conda_torch.yml   # recria o ambiente (pacotes do Windows; em outro sistema, use requirements.txt)
conda activate torch
python main.py                      # configuração proposta, 5 seeds, com baselines
python main.py --seeds 42 --quiet   # uma seed, sem imprimir cada época
python main.py --models irnn bilstm bigru transformer   # outras arquiteturas (A7)
python main.py --help               # todos os argumentos
```

Reproduzir a configuração original (antes das correções de 2026-11-07):

```bash
python main.py --no_dedup --representation scalar --chunk_size 1 --pooling mean --max_grad_norm 0 --epochs 20 --patience 0 --no_baselines
```

Os caminhos padrão são resolvidos a partir desta pasta:

- dados: `data/raw/pe_header_dataset/Ransomware_headers.csv`
- saídas: `results/` — `model_metrics.csv` (uma linha por modelo e seed),
  `model_metrics_summary.csv` (média ± desvio), `training_history.csv`, `run_config.json`

## Configuração proposta

| Item | Valor | Decisão |
|---|---|---|
| Duplicatas | removidas antes da divisão (2.157 → 1.849 amostras) | D1 |
| Representação do byte | `nn.Embedding(256, 8)` | D2 |
| Passo recorrente | blocos de 16 bytes (64 passos) | D3 |
| Pooling | média das saídas | D4 |
| Treino | Adam 1e-3, clipping 1,0, até 100 épocas, early stopping (15), melhor época restaurada | D5 |
| Referências | classe majoritária, regressão logística, Random Forest | D6 |
| Avaliação | 5 seeds, acurácia balanceada, F1, AUC-ROC, limiar 0,5 | D7 |

## Estrutura

```
experimento/
├── main.py            orquestra: dados, seeds, baselines, RNN/LSTM/GRU, resumo
├── DECISOES.md        decisões, justificativas, ablações e melhorias propostas
├── analises/          scripts e notebooks das análises A1 a A55 (índice abaixo)
├── src/
│   ├── dataset.py     leitura do CSV, deduplicação, divisão estratificada 70/15/15
│   ├── models.py      redes recorrentes, híbridos com convoluções e Transformer (embedding, blocos, pooling)
│   ├── cnn.py         CNN de Moreira et al. (2023), reimplementada a partir do artigo (A14), e CNN pequena (A16)
│   ├── train.py       treino com clipping, early stopping e melhor época
│   ├── evaluate.py    métricas (inclui AUC e acurácia balanceada) e limiar de Youden
│   ├── baselines.py   classe majoritária, regressão logística, Random Forest
│   ├── pe_fields.py   leitura dos campos do cabeçalho PE (A11, A12)
│   └── save_results.py
├── data/              ver data/README.md
└── results/           saídas geradas: no Git só os resumos (ver results/README.md)
    ├── ablacoes/                    rodada final de ablações
    ├── analises/                    saídas de cada análise, uma pasta por script
    └── ablacoes_v1_pooling_last/    primeira rodada (base com último estado)
```

## Índice das análises

Detalhes, testes e limitações de cada uma em [DECISOES.md](DECISOES.md), seção "Análises de robustez".

| Análise | Pergunta | Resposta curta | Script em `analises/` |
|---|---|---|---|
| — | Como são os dados? | 60% dos goodwares são componentes do Windows | `exploracao_dados.ipynb` |
| A1 | O acerto vem da arquitetura (32 × 64 bits)? | Não no geral, mas ransomware de 64 bits é menos detectado | `atalho_64bits.py` |
| A2 | O acerto vem da origem dos goodwares? | Em parte; goodware de origem nova gera falsos positivos em massa | `vies_origem.py` |
| A3 | As redes têm os mesmos vieses? | Sim | `vieses_redes.py` |
| A4 | Quais decisões melhoram a RNN? | *Embedding*, blocos e média dos passos; o clipping não foi demonstrado | `teste_estatistico.py` |
| A5 | Os modelos reconhecem famílias nunca vistas? | Com perda de 8 a 14 pontos | `divisao_por_familia.py` |
| A6 | RNN, GRU e Random Forest diferem além do ruído? | Nenhuma diferença significativa | `comparacao_modelos.py` |
| A7 | IRNN, bidirecionais ou Transformer são melhores? | Sem ganho significativo | `novas_arquiteturas.py` |
| A8 | Faltava ajuste ao Transformer e à IRNN? | O ajuste subiu as médias, mas não superaram GRU e RNN | `ajuste_hiperparametros.py` |
| A9 | Os modelos funcionam no conjunto de 2024? | Todos perdem de 8 a 21 pontos | `extrair_teste_2024.py`, `teste_externo_2024.py`, `exploracao_teste_2024.ipynb` |
| A10 | O fim da janela atrapalha as redes? | Sem evidência; mantidos os 1.024 bytes | `zeros_finais.py` |
| A11 | Campos interpretados valem mais que bytes crus? | Sim: 0,986 × 0,951 no interno e 0,944 × 0,866 em 2024; o viés de origem continua | `campos_decodificados.py` |
| A12 | Em que partes do cabeçalho os modelos se apoiam? | RNN e GRU, nos blocos do cabeçalho opcional; o Random Forest se espalha mais | `importancia_bytes.py` |
| A13 | O ganho do *embedding* vem de ter mais parâmetros? | Não: com parâmetros equivalentes, ele rende 7 a 8 pontos | `capacidade_embedding.py` |
| A14 | A CNN de Moreira et al. supera as redes recorrentes? | Maior média em todos os testes; no interno, significativa em AUC (RNN e GRU), não em acurácia balanceada | `comparacao_cnn.py` |
| A15 | Combinar a CNN com as redes recorrentes ajuda? | A média, não; convoluções na entrada melhoram as três recorrentes, que ainda ficam abaixo da CNN | `combinacoes_cnn_rnn.py` |
| A16 | A vantagem da CNN vem da imagem ou do tamanho? | Quase toda se mantém com 35 mil parâmetros; o tamanho pesa no conjunto de 2024 | `cnn_pequena.py` |
| A17 | Quanto se perde por olhar só o cabeçalho? | Nada: entropia, DLLs e opcodes do arquivo inteiro não superam os campos do cabeçalho, e o viés de origem continua | `features_arquivo_2024.py` |
| A18 | Dá para escapar editando o cabeçalho? | Sim: com 20 tentativas, a GRU cai de 94% para 17% de detecção | `adulteracao_cabecalho.py` |
| A19 | Quanto se detecta com 1% de falsos positivos? | RNN 51%, GRU 77%, campos 98%; o limiar não se mantém em 2024 | `falsos_positivos.py` |
| A20 | Arquivos quase iguais inflam o resultado? | Sim nas médias (até 9 pontos), sem significância | `quase_duplicatas.py` |
| A21 | Os modelos funcionam em dados de outros grupos? | Perdem de 10 a 32 pontos; o Random Forest com campos fica entre os melhores (0,83 e 0,87) | `extrair_testes_externos.py`, `testes_externos.py` |
| A22 | Os modelos também acusam outros malwares? | Sim, mas não os distinguem de ransomware | `testes_externos.py` |
| A23 | Treinar sem os campos editáveis resolve? | Anula o ataque de A18 sem perda significativa no teste interno | `defesa_adulteracao.py` |
| A24 | Treinar com o RanDS ajuda fora do dataset? | Sim, sobretudo nas redes (até +20 pontos); o Random Forest com campos segue na frente (0,90) | `treino_ampliado.py`, `treino_ampliado_resumo.py` |
| A25 | Dá para separar ransomware de outro malware? | Dentro da mesma coleta, sim; em outras fontes o modelo passa a deixar escapar ransomware | `treino_ampliado.py` |
| A26 | E famílias nunca vistas, com 131 famílias? | A média por família cai de 91% para 75% no melhor modelo | `treino_ampliado.py` |
| A27 | Treinado no passado, funciona no futuro? | Perde pouco no geral, mas detecta só 19 a 55% das famílias novas | `treino_ampliado.py` |
| A28 | Ajustar só o limiar reduz o alarme falso? | No Random Forest com campos, sim (28% → 10%); nos modelos de bytes custa muita detecção | `limiar_externo.py` |
| A29 | Quantos dados de treino bastam? | O maior ganho vem até 5 mil arquivos; de 15 mil para 34 mil, no máximo 4 pontos nas outras fontes | `curva_aprendizado.py` |
| A30 | Treinar com mais dados protege contra o ataque de A18? | Não | `adulteracao_ampliado.py` |
| A31 | O RanDS corrige a fraqueza em 64 bits? | Não em dados de outra fonte | `recortes_e_combinacao.py` |
| A32 | Juntar o Random Forest com campos e a CNN ajuda? | Não: a média fica abaixo do Random Forest sozinho | `recortes_e_combinacao.py` |
| A33 | Boosting ou vizinho mais próximo superam o Random Forest? | Maiores médias sobre bytes, sem significância; o 1-NN chega a 0,959 | `modelos_classicos.py` |
| A34 | O boosting resiste à incerteza do teste, aos campos e ao ataque? | Supera a GRU fora da coleta, mas não o Random Forest em 2024; com campos não supera o Random Forest; também cai sob ataque | `boosting_robustez.py` |
| A35 | Outros algoritmos ganham com os campos interpretados? | Nenhum supera o Random Forest com campos; o boosting se apoia mais nos campos de origem, o que explica parte da diferença | `algoritmos_campos.py` |
| A36 | O que os números valem com ransomware raro? | Com 0,1% de ransomware, de 83 a 574 alarmes falsos por detecção; com 0,1% de falsos positivos, o melhor modelo detecta 27% (mesma fonte) e 9,5% (outra) | `prevalencia.py` |
| A37 | Os modelos são equivalentes? O bootstrap muda se as seeds também variarem? | Equivalência só dentro de 2,3 a 3,0 pontos (mesma coleta) e 10 a 14 (famílias); 3 de 57 conclusões mudam, todas em 2024 | `equivalencia.py` |
| A38 | Com o mesmo orçamento de ajuste, o boosting alcança o Random Forest? | Não: com campos, continua 3,7 a 4,9 pontos abaixo no MarauderMap + Goodware; o ajuste não muda o Random Forest | `boosting_regularizado.py` |
| A39 | Alinhar os bytes pela assinatura PE aproxima os bytes dos campos? | Sim: +13 a +18 pontos no RanDS e +2 a +3 na mesma coleta; a maior parte da distância para os campos fecha | `alinhamento_pe.py` |
| A40 | Uma MLP sobre os campos alcança o Random Forest? | Sim, exceto no MarauderMap + Goodware (−17,9, viés de origem); supera a GRU sobre bytes por 3 a 11 pontos | `mlp_campos.py` |
| A41 | Um atacante que conhece a defesa da A23 ainda escapa? | Sim: copiando versões e tamanhos, o Random Forest com campos defendido cai para 69% de detecção | `ataque_adaptado.py` |
| A42 | Os bytes alinhados complementam os 41 campos? | Em parte: ajudam no MarauderMap + Goodware e pioram em 2024; nenhuma representação vence em todos os conjuntos | `campos_e_alinhado.py` |
| A43 | As redes recorrentes também ganham com os bytes alinhados? | Ganham, sobretudo no MarauderMap + Goodware (+2,8 a +8,8), mas bem menos que as árvores; a GRU alinhada fica de 3 a 12 pontos abaixo do Random Forest com campos | `recorrentes_alinhadas.py` |
| A44 | Uma rede recorrente sobre os campos acrescenta algo além da MLP? | Não: não difere da ordem embaralhada nem da MLP na mesma coleta; em 2024 a ordem real fica 3,5 pontos abaixo da embaralhada | `recorrentes_campos.py` |
| A45 | O que muda nos modelos que faltavam quando o treino inclui o RanDS? | O ganho em outras fontes é quase geral e maior nas redes; em 2024 é misto (o Random Forest com bytes perde 7 pontos) | `treino_ampliado_faltantes.py` |
| A46 | A vantagem da CNN vem da imagem, da convolução ou do formato dos dados? | Não vem da imagem (CNN 1D = 2D); o alinhamento ajuda a CNN menos que as árvores; permutar as posições derruba as redes e não o Random Forest | `cnn_formato.py` |
| A47 | Os resultados com campos, alinhamento e CNN valem com famílias nunca vistas? | Na direção, sim; com 25 rodadas e Holm só a vantagem dos campos no TabICL é significativa (+14,8) | `familias_restantes.py` |
| A48 | O ganho do alinhamento vem dos bytes que ele descarta? | Não: zerar só esses bytes, sem alinhar, muda de -0,4 a 0,0 ponto | `alinhamento_descarte.py` |
| A49 | Quanto depende de o modelo já conhecer a origem dos legítimos? | Muito: com famílias e linkers novos, o Random Forest com campos cai de 0,962 para 0,641 e os modelos sobre bytes ficam perto do acaso | `origem_legitimos.py` |
| A50 | A dependência da origem se repete no RanDS, que tem 89 linkers? | Não pelo critério fixado: 0,2 ponto a mais no Random Forest com bytes e 6,0 a menos no com campos, sem significância; os falsos positivos sobem, bem menos que na A49; no modelo com campos, variedade de linkers pesa mais que quantidade | `origem_rands.py` |
| A51 | O alinhamento ajuda qualquer modelo que lê por coluna? E a MLP com bytes? | Sim, em todos os 5 modelos e testes (no RanDS, HistGradientBoosting +18,0); a MLP com bytes fica no nível da GRU, e com campos sobe 3,5 pontos (análise posterior à monografia) | `alinhamento_restantes.py` |
| A52 | O alinhamento ajuda as demais redes? | Pouco: de 0,6 a 5,4 pontos no RanDS, contra 13,5 a 18,0 nas árvores; quase nada significativo (análise posterior à monografia) | `alinhamento_redes.py` |
| A53 | O alinhamento ajuda o TabPFN e o TabICL? | Sim, como nas árvores: +13 pontos no RanDS e +8 a +11 com famílias nunca vistas (análise posterior à monografia) | `alinhamento_fundacao.py` |
| A54 | Alinhar os bytes protege contra a adulteração do cabeçalho? | Nas árvores e na MLP, sim (+18 a +28 pontos de detecção sob ataque); na GRU, não (17%); a MLP com campos é a mais resistente (90%) (análise posterior à monografia) | `adulteracao_restantes.py` |
| A55 | A CNN também depende de conhecer a origem dos legítimos? | Sim: no dataset original cai 30 a 36 pontos, como os demais; no RanDS, 4,1 pontos, sem significância (análise posterior à monografia) | `origem_cnn.py` |
| — | Resultados reunidos | Resumo, tabelas e figuras | `resultados_TCC_ransomwares.ipynb` |

## Ordem de execução

Algumas análises reaproveitam previsões ou resultados de outras. Rodando por etapas, cada uma encontra o que precisa;
dentro de uma etapa, a ordem não importa. Os scripts rodam a partir de `experimento/`, no ambiente `torch`
(`python analises/<script>.py`); o notebook de resultados roda no ambiente `base` (matplotlib e seaborn).

**Antes de tudo, os dados.** O que usa o conjunto de 2024 precisa de `extrair_teste_2024.py`, e o que usa o RanDS, o
MarauderMap ou o Goodware Dataset precisa de `extrair_testes_externos.py`. Os dois leem os ZIPs em memória, sem gravar
executáveis (ver [data/README.md](data/README.md)).

| Etapa | Análises | Dependem de |
|---|---|---|
| 1 | A1 a A6, A8, A9, A13, A18 a A20, A21 (gera também a A22), A23, A33, A40, A41 | só dos dados |
| 2 | A7 · A10 · A11 · A12 · A14 · A24 a A28 · A50 · A53 | A4 a A6 · A9 · A5, A6 e A9 · A6 · A5 e A9 · A21 · A21 · A33 |
| 3 | A15 e A16 · A17 · A29 a A32 · A45 · A34 · A47 | A14 · A11 · A24 · A24 · A9, A21 e A33 · A11 e A33 |
| 4 | A35 · A36 · A39 · A49 · A51 | A34 · A21 e A34 · A34 · A34 · A21, A33, A34, A40 e A47 |
| 5 | A37 e A38 · A42 e A43 · A44 · A46 · A48 · A55 | A33 a A35 · A39 · A21, A35 e A40 · A21, A34, A35 e A39 · A34 e A39 · A49 e A50 |
| 6 | A52 · A54 | A15, A21, A43 e A47 · A18, A34, A43 e A51 |
| 7 | `resultados_TCC_ransomwares.ipynb` | todas |

## Experimento principal (2026-11-07, 5 seeds, teste, acurácia balanceada)

| Modelo | Acurácia balanceada | AUC-ROC |
|---|---|---|
| Classe majoritária | 0,500 | 0,500 |
| Regressão logística | 0,925 ± 0,018 | 0,972 ± 0,010 |
| Random Forest | 0,947 ± 0,016 | 0,991 ± 0,004 |
| RNN | 0,929 ± 0,022 | 0,962 ± 0,015 |
| LSTM | 0,939 ± 0,013 | 0,978 ± 0,008 |
| GRU | 0,947 ± 0,016 | 0,983 ± 0,006 |

A configuração original dava ≈ 0,63 de acurácia balanceada. Detalhes e ablações em [DECISOES.md](DECISOES.md).
