# Experimento — RNN para detecção de ransomware (análise estática de PE)

Classificação binária (goodware × ransomware) a partir dos 1.024 primeiros bytes de executáveis PE,
tratando a sequência de bytes como entrada de uma rede recorrente (RNN, LSTM, GRU), com modelos
convencionais como referência.

**Todas as decisões metodológicas, com justificativa e ablações, estão em [DECISOES.md](../docs/DECISOES.md).**

## Como rodar

Ambiente conda `torch` (PyTorch com CUDA). Dependências em `requirements.txt`.

```bash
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
├── analises/          scripts e notebooks das análises A1 a A32 (índice abaixo)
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
└── results/           saídas geradas (fora do Git)
    ├── ablacoes/                    rodada final de ablações
    ├── analises/                    saídas de cada análise, uma pasta por script
    └── ablacoes_v1_pooling_last/    primeira rodada (base com último estado)
```

## Índice das análises

Detalhes, testes e limitações de cada uma em [DECISOES.md](../docs/DECISOES.md), seção "Análises de robustez".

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
| — | Resultados reunidos | Tabelas e figuras | `resultados_TCC_ransomwares.ipynb` |

Ordem de execução: A4, A5 e A6 antes de A7; A9 antes de A10; A5, A6 e A9 antes de A11; A6 antes de A12; A5 e A9 antes de A14; A14 antes de A15 e A16; A11 antes de A17; A21 gera também a A22; A21 antes de A24 a A28; A24 antes de A29 a A32; `resultados_TCC_ransomwares.ipynb` por
último, no ambiente `base` (matplotlib e seaborn). Os demais são independentes.

## Experimento principal (2026-11-07, 5 seeds, teste, acurácia balanceada)

| Modelo | Acurácia balanceada | AUC-ROC |
|---|---|---|
| Classe majoritária | 0,500 | 0,500 |
| Regressão logística | 0,925 ± 0,018 | 0,972 ± 0,010 |
| Random Forest | 0,947 ± 0,016 | 0,991 ± 0,004 |
| RNN | 0,929 ± 0,022 | 0,962 ± 0,015 |
| LSTM | 0,939 ± 0,013 | 0,978 ± 0,008 |
| GRU | 0,947 ± 0,016 | 0,983 ± 0,006 |

A configuração original dava ≈ 0,63 de acurácia balanceada. Detalhes e ablações em [DECISOES.md](../docs/DECISOES.md).
