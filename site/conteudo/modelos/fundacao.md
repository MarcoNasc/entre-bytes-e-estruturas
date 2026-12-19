---
titulo: TabPFN e TabICL
subtitulo: Já chegam treinados e leem os exemplos do trabalho como contexto.
modelos: TABPFN, TABICL
---

## funciona: Como funciona

Os outros modelos aprendem do zero, com os arquivos do trabalho. Estes dois chegam **prontos**: foram treinados antes, em uma
enorme quantidade de tabelas artificiais. Recebem os exemplos com a resposta, mais um arquivo sem resposta, e completam o que falta.
Nenhum peso é ajustado.

{{funciona}}

A ideia é parecida com a dos modelos de linguagem, que seguem um padrão depois de ver alguns exemplos. O limite é o tamanho desse contexto.

## desempenho: Como eles se saem

São cinco testes, os mesmos para todos os modelos, e o primeiro é o mais fácil. Cada ponto claro é uma rodada de treino e teste; o
ponto maior é a média. A medida é a **acurácia balanceada**: 0,5 é sorteio e 1,0 é acertar tudo.

{{desempenho}}

O TabPFN com bytes crus rodou no RanDS em só 5 rodadas, porque cada uma leva horas.

## experimentos: Os experimentos com eles

Cada item traz a pergunta, a resposta para este modelo e o caminho para os dados na versão completa.

### 2. O que pesa mais: o modelo ou a representação?
- TABPFN | Com os mesmos bytes, ele supera os outros? | Na mesma coleta, tem média de 0,966, contra 0,951 do Random Forest, mas nenhuma diferença testada é significativa. | modelos-de-fundacao-tabulares-tabpfn-e-tabicl
- TABICL | Com os mesmos bytes, ele supera os outros? | Não. Tem 0,959 na mesma coleta, sem diferença significativa para o Random Forest ou a GRU. | modelos-de-fundacao-tabulares-tabpfn-e-tabicl
- TABPFN | Receber os campos ajuda? | Na mesma coleta, em 2024 e no RanDS, sim: no RanDS, vai de 0,720 a 0,881. No MarauderMap + Goodware, não muda. | outros-algoritmos-sobre-os-campos
- TABICL | Receber os campos ajuda? | Sim, em todos os testes: no RanDS, vai de 0,722 a 0,871, e no MarauderMap + Goodware, de 0,802 a 0,850. | outros-algoritmos-sobre-os-campos
- TABPFN, TABICL | Com os campos, superam o Random Forest? | Só no RanDS, por 4,9 pontos no TabPFN e 3,9 no TabICL. No MarauderMap + Goodware perdem, e em 2024 empatam. | outros-algoritmos-sobre-os-campos
- TABPFN, TABICL | E sem os campos que marcam a origem do arquivo? | Melhoram no MarauderMap + Goodware: o TabPFN vai de 0,822 a 0,887 e o TabICL, de 0,850 a 0,884. | outros-algoritmos-sobre-os-campos
- TABPFN, TABICL | Alinhar os bytes pelo cabeçalho PE ajuda? | Sim, como nas árvores: no RanDS, o TabPFN vai de 0,720 a 0,857 e o TabICL, de 0,722 a 0,853. O TabPFN alinhado fica com a segunda maior média em três testes. Análise posterior ao TCC. | o-alinhamento-ajuda-os-outros-modelos

### 3. O resultado vale fora da coleta?
- TABPFN | Ele reconhece famílias que nunca viu? | Com campos, tem a maior média do trabalho neste teste, 0,975, sem diferença significativa para o Random Forest. Com bytes, 0,866. | as-conclusoes-valem-com-familias-nunca-vistas
- TABICL | Ele reconhece famílias que nunca viu? | Com campos, sim: 0,964. Com bytes, 0,816: ele ordena bem os arquivos, mas o limiar de 0,5 deixa passar mais ransomware. | as-conclusoes-valem-com-familias-nunca-vistas
- TABPFN, TABICL | Treinar com muito mais arquivos resolve? | Não foi testado. O treino ampliado tem 33.922 arquivos, que não cabem no contexto deles. | o-treino-ampliado-ajuda-os-modelos-que-faltavam
- TABPFN, TABICL | E com bytes alinhados, nas famílias nunca vistas? | Melhoram bastante: o TabPFN vai de 0,866 a 0,944 e o TabICL, de 0,816 a 0,922. Análise posterior ao TCC. | o-alinhamento-ajuda-os-outros-modelos
