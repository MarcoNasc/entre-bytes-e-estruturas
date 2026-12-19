---
titulo: Vizinhos mais próximos
subtitulo: Procura no treino o arquivo mais parecido e copia a classe dele.
modelos: KNN_1, KNN_5
---

## funciona: Como funciona

É o algoritmo mais simples do trabalho: não aprende regra nenhuma. Para classificar um arquivo, ele procura no treino os **mais
parecidos** e copia a classe deles. Parecido, aqui, é o que tem mais posições com o mesmo valor.

{{funciona}}

Foram testadas duas versões: com **1 vizinho**, que copia a classe do mais parecido, e com **5 vizinhos**, que decide pela maioria.

## desempenho: Como eles se saem

São cinco testes, os mesmos para todos os modelos, e o primeiro é o mais fácil. Cada ponto claro é uma rodada de treino e teste; o
ponto maior é a média. A medida é a **acurácia balanceada**: 0,5 é sorteio e 1,0 é acertar tudo.

{{desempenho}}

## experimentos: Os experimentos com eles

Cada item traz a pergunta, a resposta para este algoritmo e o caminho para os dados na versão completa.

### 2. O que pesa mais: o modelo ou a representação?
- KNN_1, KNN_5 | Copiar o mais parecido funciona? | Na mesma coleta, sim: 0,959 com 1 vizinho e 0,943 com 5, sem diferença significativa para o Random Forest (0,951). É sinal de que o dataset é fácil por semelhança. | outros-algoritmos-sobre-os-bytes-boosting-e-vizinhos
- KNN_1 | E fora da coleta? | Ele não se distingue do Random Forest com bytes em nenhum dos conjuntos, e supera a GRU no MarauderMap + Goodware por 5,9 pontos. | outros-algoritmos-sobre-os-bytes-boosting-e-vizinhos
- KNN_5 | E fora da coleta? | No MarauderMap + Goodware, ele supera o Random Forest com bytes por 1,7 ponto e a GRU por 6,4. Nos outros, não se distingue deles. | outros-algoritmos-sobre-os-bytes-boosting-e-vizinhos
- KNN_1, KNN_5 | Receber os campos ajuda? | Na mesma coleta, em 2024 e no RanDS, sim. No MarauderMap + Goodware, não: com 1 vizinho, a média cai de 0,825 para 0,786, e com 5, de 0,830 para 0,762. | outros-algoritmos-sobre-os-campos
- KNN_1, KNN_5 | Com os campos, eles alcançam o Random Forest? | Na mesma coleta, ficam perto. No RanDS, perdem por 5,2 e 7,9 pontos, e no MarauderMap + Goodware, por 8,0 e 10,3. | outros-algoritmos-sobre-os-campos
- KNN_1, KNN_5 | Alinhar os bytes pelo cabeçalho PE ajuda? | Sim, em todos os testes, mas menos que nas árvores: no RanDS, de 0,688 a 0,718 com 1 vizinho e de 0,689 a 0,718 com 5. Análise posterior ao TCC. | o-alinhamento-ajuda-os-outros-modelos

### 3. O resultado vale fora da coleta?
- KNN_1, KNN_5 | Com bytes, eles reconhecem famílias que nunca viram? | Em parte: 0,843 com 1 vizinho e 0,858 com 5, sem diferença significativa para o Random Forest e a GRU. | outros-algoritmos-sobre-os-bytes-boosting-e-vizinhos
- KNN_1, KNN_5 | E com os campos? | Quase o mesmo: 0,876 e 0,854. O Random Forest com campos tem 0,960. | as-conclusoes-valem-com-familias-nunca-vistas
- KNN_1 | Treinar com muito mais arquivos resolve? | Com campos, melhora no MarauderMap + Goodware, de 0,774 a 0,859. Com bytes crus, piora: de 0,829 para 0,794. São 3 divisões. | o-treino-ampliado-ajuda-os-modelos-que-faltavam
- KNN_5 | Treinar com muito mais arquivos resolve? | Com campos, melhora no MarauderMap + Goodware, de 0,735 a 0,860. Com bytes crus, piora: de 0,833 para 0,764. São 3 divisões. | o-treino-ampliado-ajuda-os-modelos-que-faltavam

### 4. Quais são os limites?
- KNN_1, KNN_5 | Dá para dizer que eles equivalem ao Random Forest? | Com campos e na mesma coleta, sim, dentro de uma margem de 0,7 ponto com 1 vizinho e de 1,4 com 5. | equivalencia-e-bootstrap-em-dois-niveis
