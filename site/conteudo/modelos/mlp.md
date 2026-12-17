---
titulo: MLP
subtitulo: Uma rede neural simples, que recebe os 41 campos de uma vez.
modelos: MLP
---

## funciona: Como funciona

É a rede neural mais comum. Os 41 campos entram todos juntos, sem ordem, e atravessam **camadas** de neurônios: cada um soma o que recebe,
com pesos aprendidos, e passa o resultado adiante. Ela não tem memória nem filtros.

{{funciona}}

Ela está no trabalho para responder a uma pergunta: a desvantagem das redes vinha de serem redes, ou de receberem bytes?

## desempenho: Como ela se sai

São cinco testes, os mesmos para todos os modelos, e o primeiro é o mais fácil. Cada ponto claro é uma rodada de treino e teste; o
ponto maior é a média. A medida é a **acurácia balanceada**: 0,5 é sorteio e 1,0 é acertar tudo.

{{desempenho}}

## experimentos: Os experimentos com ela

Cada item traz a pergunta, a resposta para esta rede e o caminho para os dados na versão completa.

### 2. O que pesa mais: o modelo ou a representação?
- MLP | Com os campos, uma rede alcança o Random Forest? | Na maior parte, sim: 0,980 contra 0,986 na mesma coleta, 0,934 contra 0,944 em 2024 e 0,829 contra 0,832 no RanDS, sem diferença significativa. | uma-rede-neural-sobre-os-campos-alcanca-o-random-forest
- MLP | E no MarauderMap + Goodware? | Ela desaba: 0,687, contra 0,866 do Random Forest. Sem os campos que marcam a origem do arquivo, sobe para 0,810. | uma-rede-neural-sobre-os-campos-alcanca-o-random-forest
- MLP | Ela supera uma rede que lê os bytes? | Em três dos quatro testes, sim: fica de 3,3 a 11,2 pontos acima da GRU. No MarauderMap + Goodware, fica 7,9 abaixo. | uma-rede-neural-sobre-os-campos-alcanca-o-random-forest
- MLP | Ler os campos em sequência seria melhor? | Não. A GRU com os mesmos campos não a supera de forma significativa em nenhum teste e fica 6,0 pontos abaixo em 2024. | a-ordem-dos-campos-importa-para-uma-rede-recorrente

### 3. O resultado vale fora da coleta?
- MLP | Ela reconhece famílias que nunca viu? | Bem, mas com média menor que a do Random Forest: 0,921 contra 0,960, sem diferença significativa. | as-conclusoes-valem-com-familias-nunca-vistas
- MLP | Treinar com muito mais arquivos resolve? | Ajuda bastante onde ela ia pior: no MarauderMap + Goodware, vai de 0,689 a 0,857, em 3 divisões. | o-treino-ampliado-ajuda-os-modelos-que-faltavam
