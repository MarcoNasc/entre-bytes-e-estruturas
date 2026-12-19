---
titulo: A régua de dificuldade
subtitulo: O modelo que vai melhor no teste fácil continua na frente quando o teste aperta?
chamada: Arraste do teste mais fácil ao mais difícil e veja os modelos trocarem de posição.
convite: Mude o teste e veja o ranking se reorganizar
testes:
  - mesma_coleta | Mesma coleta | Arquivos do mesmo dataset, fora do treino. É o teste mais comum, e o mais fácil.
  - familias | Famílias nunca vistas | Os ransomwares do teste são de famílias que ficaram fora do treino.
  - 2024 | Conjunto de 2024 | Arquivos mais novos, reunidos pelo mesmo grupo de pesquisa.
  - outras_fontes | MarauderMap + Goodware | Ransomwares e programas legítimos de duas bases de outros grupos.
  - rands | RanDS | Uma base grande de outro grupo, com ransomwares e programas legítimos.
principais: RANDOM_FOREST.campos, TABPFN.campos, MLP.campos, XCEPTION.bytes, RANDOM_FOREST.alinhados, XGBOOST.bytes, KNN_1.bytes, RANDOM_FOREST.bytes, GRU.bytes, RNN.bytes, LOGREG.bytes
---

Todos os modelos foram treinados com o mesmo dataset e testados de cinco jeitos. Mude o teste e acompanhe quem sobe e quem cai. A
cor mostra o que o modelo recebe.

{{painel}}

**O que observar.** No teste fácil, quase todos ficam juntos no alto, e a escolha do modelo parece não importar. À medida que o teste
aperta, as posições se espalham, e as cores contam mais que os nomes: vá até o RanDS e veja quais entradas ficam em cima.

**Cuidados.** A lista está em ordem de média, e diferenças pequenas entre vizinhos não são significativas. A ordem dos testes na régua
vai da maior para a menor média das combinações de modelo e entrada. Os intervalos e os testes estatísticos estão na
[versão completa](../completo.html#os-modelos-generalizam).
