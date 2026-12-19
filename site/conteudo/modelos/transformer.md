---
titulo: Transformer e variações
subtitulo: Em vez de passar a memória adiante, cada bloco consulta todos os outros.
modelos: TRANSFORMER, BILSTM, BIGRU, IRNN
---

## funciona: Como funciona

O **Transformer** recebe os mesmos 64 blocos de 16 bytes da RNN, mas não guarda memória. Ele olha todos os blocos de uma vez, e cada um
**consulta os outros** para decidir a quais dar atenção. A decisão sai da média dos 64 resultados.

{{funciona}}

As outras três são variações das redes recorrentes:

- **BiLSTM e BiGRU** leem o arquivo nos dois sentidos, do começo para o fim e do fim para o começo, e juntam as duas leituras.
- **IRNN** é uma RNN simples que começa o treino copiando a própria memória de um bloco para o outro, para não esquecer tão cedo.

## desempenho: Como eles se saem

São cinco testes, os mesmos para todos os modelos, e o primeiro é o mais fácil. Cada ponto claro é uma rodada de treino e teste; o
ponto maior é a média. A medida é a **acurácia balanceada**: 0,5 é sorteio e 1,0 é acertar tudo.

{{desempenho}}

## experimentos: Os experimentos com eles

Cada item traz a pergunta, a resposta para este modelo e o caminho para os dados na versão completa.

### 1. A RNN funciona, e por quê?
- TRANSFORMER | Ele supera as redes recorrentes? | Não. Na mesma coleta tem 0,929, abaixo da RNN (0,941) e da GRU (0,944). | outras-arquiteturas-bilstm-bigru-irnn-e-transformer
- BIGRU | Ler o arquivo nos dois sentidos ajuda? | Não. Ela empata com a GRU: 0,944 na mesma coleta. | outras-arquiteturas-bilstm-bigru-irnn-e-transformer
- BILSTM | Ler o arquivo nos dois sentidos ajuda? | Quase nada: 0,940 na mesma coleta, contra 0,938 da LSTM. | outras-arquiteturas-bilstm-bigru-irnn-e-transformer
- IRNN | Começar copiando a memória ajuda? | Não. Ela tem a menor média entre as sete redes: 0,895 na mesma coleta. | outras-arquiteturas-bilstm-bigru-irnn-e-transformer
- TRANSFORMER, IRNN | E com os parâmetros ajustados? | As médias sobem, mas nenhuma supera de forma significativa a rede com que foi comparada. | outras-arquiteturas-bilstm-bigru-irnn-e-transformer

### 2. O que pesa mais: o modelo ou a representação?
- BILSTM, BIGRU | Alinhar os bytes pelo cabeçalho PE ajuda? | Pouco. Só é significativo no MarauderMap + Goodware: a BiLSTM vai de 0,715 a 0,773 e a BiGRU, de 0,706 a 0,745. Análise posterior ao TCC. | o-alinhamento-ajuda-os-outros-modelos
- TRANSFORMER, IRNN | E no Transformer e na IRNN? | Nenhuma diferença é significativa. No MarauderMap + Goodware, o Transformer cai de 0,728 para 0,691. Análise posterior ao TCC. | o-alinhamento-ajuda-os-outros-modelos

### 3. O resultado vale fora da coleta?
- TRANSFORMER, BILSTM, BIGRU, IRNN | Reconhecem famílias que nunca viram? | Em parte. O Transformer e a BiGRU caem para 0,830, a BiLSTM, para 0,826, e a IRNN, para 0,775. A GRU fica em 0,864. | outras-arquiteturas-bilstm-bigru-irnn-e-transformer
