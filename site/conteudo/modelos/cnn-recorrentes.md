---
titulo: CNN com recorrentes
subtitulo: Filtros procuram padrões nos bytes, e uma rede com memória lê o que eles encontraram.
modelos: CONV_GRU, CONV_LSTM, CONV_RNN, CNN+GRU, CNN+LSTM, CNN+RNN
---

## funciona: Como funciona

São duas formas de juntar as ideias. Na primeira, duas camadas de **filtros** passam pela sequência de bytes antes da parte recorrente,
que lê o resultado bloco a bloco. É uma rede só, treinada de uma vez.

{{funciona}}

Na segunda, as redes continuam separadas: a CNN do grupo e uma rede recorrente analisam o arquivo, e a nota final é a **média** das duas.
Nada é treinado de novo.

## desempenho: Como elas se saem

São cinco testes, os mesmos para todos os modelos, e o primeiro é o mais fácil. Cada ponto claro é uma rodada de treino e teste; o
ponto maior é a média. A medida é a **acurácia balanceada**: 0,5 é sorteio e 1,0 é acertar tudo.

{{desempenho}}

## experimentos: Os experimentos com elas

Cada item traz a pergunta, a resposta para esta combinação e o caminho para os dados na versão completa.

### 2. O que pesa mais: o modelo ou a representação?
- CONV_GRU | Os filtros na entrada ajudam a GRU? | A média sobe, de 0,946 para 0,959 na mesma coleta, sem diferença significativa. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- CONV_LSTM | Os filtros na entrada ajudam a LSTM? | Sim. Na mesma coleta, o ganho é de 2,8 pontos, o único significativo entre as três redes. | cnn-comparacoes-estatisticas-e-reproducao-do-artigo
- CONV_RNN | Os filtros na entrada ajudam a RNN? | A média sobe, de 0,941 para 0,955 na mesma coleta, sem diferença significativa. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- CONV_GRU, CONV_LSTM, CONV_RNN | Elas alcançam a CNN do grupo? | Em média, não. Com famílias nunca vistas, vão de 0,871 a 0,893, e a CNN do grupo tem 0,909. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- CNN+RNN, CNN+LSTM, CNN+GRU | Tirar a média com uma recorrente melhora a CNN do grupo? | Não de forma significativa. As médias mudam pouco, para cima em alguns testes e para baixo em outros. | cnn-comparacoes-estatisticas-e-reproducao-do-artigo
- CONV_GRU, CONV_LSTM, CONV_RNN | Alinhar os bytes pelo cabeçalho PE ajuda? | Pouco, e nenhuma diferença é significativa. No MarauderMap + Goodware, a Conv + LSTM cai de 0,804 para 0,766. Análise posterior ao TCC. | o-alinhamento-ajuda-os-outros-modelos
- CNN+RNN, CNN+LSTM, CNN+GRU | E nas médias com a CNN do grupo? | Ajuda um pouco: no RanDS, a média com a RNN vai de 0,795 a 0,832 e a média com a LSTM, de 0,777 a 0,817, com diferença significativa. Análise posterior ao TCC. | o-alinhamento-ajuda-os-outros-modelos

### 3. O resultado vale fora da coleta?
- CNN+RNN | Funciona em arquivos de outros grupos? | Menos. No RanDS, detecta 87% dos ransomwares e acusa 28% dos programas legítimos. | os-modelos-funcionam-em-dados-de-outros-grupos
- CNN+RNN | Treinar com muito mais arquivos resolve? | Melhora: no MarauderMap + Goodware, vai de 0,773 a 0,875, em 3 divisões. | o-que-muda-com-mais-dados-no-treino
- CNN+RNN | Ela separa ransomware de outros malwares? | Mal. Acusa 73% dos outros malwares e 87% dos ransomwares. | os-modelos-acusam-tambem-outros-tipos-de-malware
- CNN+RNN | Dá para reduzir o alarme falso mudando o limiar? | Dá, mas custa caro: no RanDS, de 28% para 10% de alarme falso, com a detecção caindo de 87% para 60%. | da-para-reduzir-o-alarme-falso-so-mudando-o-limiar
- CONV_LSTM | Quantos arquivos de treino bastam? | O maior ganho vem cedo. Nas outras fontes, ela tem 0,681 com mil arquivos, 0,849 com 5 mil e 0,855 com 34 mil. | quantos-dados-bastam
- CONV_LSTM | E se ela treinar também com outros malwares? | Separa dentro do RanDS, mas no MarauderMap a detecção de ransomware cai de 76% para 57%. | da-para-separar-ransomware-de-outro-malware-se-o-modelo-aprender-o-que-e-outro-m
- CONV_LSTM | E com muito mais famílias de ransomware? | No RanDS, a detecção cai de 96% para 88% quando a família fica fora do treino. | familias-nunca-vistas-com-muito-mais-familias
- CONV_LSTM | Treinada no passado, ela funciona no futuro? | Para famílias conhecidas, sim (94% detectados). Para as novas, mal: 41%. | um-modelo-treinado-no-passado-funciona-no-futuro
