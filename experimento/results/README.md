# Resultados

Saídas das execuções que aparecem na monografia e em [DECISOES.md](../DECISOES.md): métricas por divisão e por rodada,
médias, testes estatísticos, configurações e logs. Os números das tabelas da monografia saem destes arquivos.

## Organização

```
results/
├── model_metrics.*, training_history.csv   execução padrão de main.py
├── ablacoes/                    rodada final das ablações da RNN (D2 a D7), uma pasta por configuração
├── ablacoes_v1_pooling_last/    primeira rodada, com o último estado em vez da média dos passos
└── analises/                    uma pasta por script de ../analises/ (A1 a A50)
```

## Arquivos mais comuns

| Arquivo | Conteúdo |
|---|---|
| `run_config.json` | argumentos e tamanho dos dados de cada execução de `main.py` |
| `model_metrics.csv`, `model_metrics_summary.csv` | uma linha por modelo e seed; média ± desvio-padrão |
| `training_history.csv` | perda e métricas de validação por época |
| `metricas_por_seed.csv`, `metricas_por_rodada.csv`, `mesma_coleta_por_seed.csv` | uma linha por modelo, divisão (seed) e conjunto de teste |
| `resumo.csv` | médias e desvios-padrão das rodadas |
| `testes.csv`, `comparacoes.csv` | testes pareados, com p ajustado por Holm |
| `intervalos_bootstrap*.csv`, `bootstrap_*.csv` | intervalos de 95% nos conjuntos fixos (2024, RanDS, MarauderMap + Goodware) |
| `execucao.log`, `*.log` | saída das execuções |

## O que não está aqui

As previsões por amostra (`previsoes.csv`, `.npy`, `.npz`) e os resultados parciais de cada seed (`parciais/`) somam
cerca de 500 MB e ficaram de fora. Rodar de novo o script da análise os recria. Os caminhos absolutos da máquina
original foram retirados dos arquivos; os que sobram são relativos a `experimento/`.
