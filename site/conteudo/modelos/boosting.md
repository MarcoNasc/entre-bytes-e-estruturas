---
titulo: Boosting
subtitulo: Árvores pequenas em fila: cada uma corrige os erros das anteriores.
modelos: XGBOOST, HIST_GB
ataque: XGBOOST, XGB_ALINHADO, XGB_CAMPOS, HIST_GB
---

## funciona: Como funciona

No Random Forest, as árvores são treinadas separadas e votam. No *boosting*, elas vêm **em fila**: a primeira dá um palpite, a segunda
aprende a corrigir o erro que sobrou, a terceira corrige o que ainda falta, e assim por diante. A nota final é a **soma** de todas.

{{funciona}}

Foram testadas duas implementações muito usadas, o **XGBoost** e o **HistGradientBoosting**, do scikit-learn.

## desempenho: Como eles se saem

São cinco testes, os mesmos para todos os modelos, e o primeiro é o mais fácil. Cada ponto claro é uma rodada de treino e teste; o
ponto maior é a média. A medida é a **acurácia balanceada**: 0,5 é sorteio e 1,0 é acertar tudo.

{{desempenho}}

## ataque: Sob ataque

O autor de um ransomware pode editar partes do cabeçalho que o Windows ignora. De cada 100 ransomwares, quantos o *boosting* ainda
detecta?

{{ataque}}

O XGBoost com campos é o único que piora de forma clara também quando os campos são apagados. As edições foram feitas só em memória, e não foi
verificado se o ransomware editado continua funcionando. [Os números na versão completa →](../completo.html#o-boosting-resiste-a-adulteracao-do-cabecalho)

## experimentos: Os experimentos com eles

Cada item traz a pergunta, a resposta para este algoritmo e o caminho para os dados na versão completa.

### 2. O que pesa mais: o modelo ou a representação?
- XGBOOST, HIST_GB | Com os mesmos bytes, o *boosting* supera os outros? | Em média, por pouco: 0,963 e 0,964 na mesma coleta, contra 0,951 do Random Forest, sem diferença significativa. | outros-algoritmos-sobre-os-bytes-boosting-e-vizinhos
- XGBOOST, HIST_GB | E fora da coleta? | Supera a GRU em 2024 e no MarauderMap + Goodware, por cerca de 5 pontos. Contra o Random Forest, só ganha no RanDS. | outros-algoritmos-sobre-os-bytes-boosting-e-vizinhos
- XGBOOST | Receber os campos ajuda? | Na mesma coleta, em 2024 e no RanDS, sim. No MarauderMap + Goodware, não: 0,809, contra 0,814 com os bytes. | outros-algoritmos-sobre-os-campos
- HIST_GB | Receber os campos ajuda? | Na mesma coleta e no RanDS, sim. Em 2024 quase não muda, e no MarauderMap + Goodware a média cai de 0,820 para 0,810. | outros-algoritmos-sobre-os-campos
- XGBOOST | Com os campos, ele alcança o Random Forest? | Na mesma coleta, sim. Fora dela, perde por 3,6 pontos em 2024 e por 5,7 no MarauderMap + Goodware. | outros-algoritmos-sobre-os-campos
- HIST_GB | Com os campos, ele alcança o Random Forest? | Na mesma coleta, sim. Fora dela, perde por 7,6 pontos no RanDS e por 5,6 no MarauderMap + Goodware. | outros-algoritmos-sobre-os-campos
- XGBOOST, HIST_GB | Por que ele aproveita menos os campos? | Em parte, porque se apoia mais nos campos que marcam a origem do arquivo: 62% da importância no XGBoost e 66% no HistGradientBoosting, contra 47% no Random Forest. | por-que-o-boosting-aproveita-menos-os-campos
- XGBOOST, HIST_GB | Ajustar os parâmetros resolve? | Não. Ajustado, ele continua abaixo do Random Forest com campos no MarauderMap + Goodware. | boosting-com-o-mesmo-orcamento-de-ajuste
- XGBOOST | Alinhar os bytes pelo cabeçalho PE ajuda? | Sim: 1,8 ponto na mesma coleta e 17,0 no RanDS. | por-que-os-campos-ganham-a-posicao-dos-bytes
- HIST_GB | Alinhar os bytes pelo cabeçalho PE ajuda? | Sim: vai de 0,964 a 0,985 na mesma coleta e de 0,720 a 0,901 no RanDS, a maior média desse teste. Análise posterior ao TCC. | o-alinhamento-ajuda-os-outros-modelos

### 3. O resultado vale fora da coleta?
- XGBOOST, HIST_GB | Ele reconhece famílias que nunca viu? | Com os campos, bem: 0,954 no XGBoost e 0,958 no HistGradientBoosting, sem diferença significativa para o Random Forest. | as-conclusoes-valem-com-familias-nunca-vistas
- XGBOOST | Ele reconhece ransomware ou a origem dos programas? | Parte é a origem. Diante de programas legítimos de origem nova, com campos, ele cai de 0,949 para 0,764, a menor queda entre os testados. | o-modelo-reconhece-ransomware-ou-a-origem-dos-programas
- XGBOOST, HIST_GB | Treinar com muito mais arquivos resolve? | Com campos, melhora bastante no MarauderMap + Goodware: de 0,794 a 0,889 no XGBoost e de 0,799 a 0,892 no HistGradientBoosting, em 3 divisões. | o-treino-ampliado-ajuda-os-modelos-que-faltavam

### 4. Quais são os limites?
- XGBOOST | Editar o cabeçalho engana o modelo? | Sim. Com 20 tentativas, a detecção cai de 97% para 57% com bytes crus. Com campos, de 98% para 62%, e o Random Forest fica em 83%. | o-boosting-resiste-a-adulteracao-do-cabecalho
- HIST_GB | Editar o cabeçalho engana o modelo? | Sim. Com 20 tentativas, a detecção cai de 97% para 74% com bytes crus. | o-boosting-resiste-a-adulteracao-do-cabecalho
- XGBOOST | Alinhar os bytes protege do ataque? | Sim. Com 20 tentativas, o XGBoost alinhado detecta 86%, contra 57% com bytes crus e 62% com campos. Análise posterior ao TCC. | alinhar-os-bytes-protege-contra-o-ataque
- XGBOOST, HIST_GB | E se ransomware for raro? | Com 1 ransomware em cada mil programas do RanDS, o XGBoost daria 473 alarmes falsos para cada detecção, e o HistGradientBoosting, 488. | ransomware-raro
- XGBOOST, HIST_GB | Dá para dizer que ele equivale ao Random Forest? | Com campos e na mesma coleta, sim, dentro de uma margem de 0,7 ponto no XGBoost e de 0,8 no HistGradientBoosting. | equivalencia-e-bootstrap-em-dois-niveis
