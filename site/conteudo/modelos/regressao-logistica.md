---
titulo: Regressão logística
subtitulo: Dá um peso a cada valor e soma: de um lado, ransomware; do outro, programa legítimo.
modelos: LOGREG
---

## funciona: Como funciona

É o modelo **linear**, a referência mais simples entre os que aprendem. Cada byte ou campo recebe um **peso** fixo, que empurra a nota
para ransomware ou para programa legítimo, e a decisão sai da **soma**. Ele não percebe combinações, como "este valor só é suspeito se
aquele outro também aparecer".

{{funciona}}

## desempenho: Como ela se sai

São cinco testes, os mesmos para todos os modelos, e o primeiro é o mais fácil. Cada ponto claro é uma rodada de treino e teste; o
ponto maior é a média. A medida é a **acurácia balanceada**: 0,5 é sorteio e 1,0 é acertar tudo.

{{desempenho}}

## experimentos: Os experimentos com ela

Cada item traz a pergunta, a resposta para este modelo e o caminho para os dados na versão completa.

### 1. A RNN funciona, e por quê?
- LOGREG | Com os mesmos bytes, ela acompanha a RNN? | Fica um pouco abaixo em média: 0,927 na mesma coleta, contra 0,941. | a-rnn-se-compara-aos-outros-modelos

### 2. O que pesa mais: o modelo ou a representação?
- LOGREG | Receber os campos ajuda? | Na mesma coleta, em 2024 e no RanDS, sim: no RanDS, vai de 0,611 a 0,772. No MarauderMap + Goodware, cai de 0,791 para 0,625. | outros-algoritmos-sobre-os-campos
- LOGREG | Com os campos, ela alcança o Random Forest? | Não. Perde por 6,0 pontos no RanDS e por 24,1 no MarauderMap + Goodware. | outros-algoritmos-sobre-os-campos
- LOGREG | Alinhar os bytes pelo cabeçalho PE ajuda? | Sim, em todos os testes: vai de 0,927 a 0,954 na mesma coleta e de 0,611 a 0,680 no RanDS. Análise posterior ao TCC. | o-alinhamento-ajuda-os-outros-modelos

### 3. O resultado vale fora da coleta?
- LOGREG | Ela reconhece famílias que nunca viu? | Em parte. Com campos, tem 0,882, contra 0,960 do Random Forest, sem diferença significativa. | as-conclusoes-valem-com-familias-nunca-vistas
- LOGREG | Treinar com muito mais arquivos resolve? | Depende do teste. Com campos, sobe no MarauderMap + Goodware, de 0,625 a 0,758, e despenca em 2024, de 0,870 para 0,644. São 3 divisões. | o-treino-ampliado-ajuda-os-modelos-que-faltavam

### 4. Quais são os limites?
- LOGREG | Dá para dizer que ela equivale ao Random Forest? | Com campos e na mesma coleta, só dentro de uma margem de 5,9 pontos. | equivalencia-e-bootstrap-em-dois-niveis
