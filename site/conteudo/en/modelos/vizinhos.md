---
titulo: Nearest neighbors
subtitulo: Looks in the training set for the most similar file and copies its class.
modelos: KNN_1, KNN_5
---

## funciona: How it works

It is the simplest algorithm in this work: it learns no rule at all. To classify a file, it looks in the training set for the **most similar**
ones and copies their class. Similar, here, means having more positions with the same value.

{{funciona}}

Two versions were tested: with **1 neighbor**, which copies the class of the most similar file, and with **5 neighbors**, which decides by
majority.

## desempenho: How they do

There are five tests, the same for all models, and the first is the easiest. Each light dot is one train-and-test run; the larger dot is the
mean. The metric is **balanced accuracy**: 0.5 is a coin flip and 1.0 is getting everything right.

{{desempenho}}

## experimentos: The experiments with them

Each item gives the question, the answer for this algorithm and the way to the data in the full version.

### 2. What matters more: the model or the representation?
- KNN_1, KNN_5 | Does copying the most similar file work? | On the same collection, yes: 0.959 with 1 neighbor and 0.943 with 5, without a significant difference from the Random Forest (0.951). It is a sign that the dataset is easy by similarity. | outros-algoritmos-sobre-os-bytes-boosting-e-vizinhos
- KNN_1 | And outside the collection? | It cannot be told apart from the Random Forest on bytes in any of the datasets, and it beats the GRU on MarauderMap + Goodware by 5.9 points. | outros-algoritmos-sobre-os-bytes-boosting-e-vizinhos
- KNN_5 | And outside the collection? | On MarauderMap + Goodware, it beats the Random Forest on bytes by 1.7 points and the GRU by 6.4. On the others, it cannot be told apart from them. | outros-algoritmos-sobre-os-bytes-boosting-e-vizinhos
- KNN_1, KNN_5 | Does receiving the fields help? | On the same collection, on 2024 and on RanDS, yes. On MarauderMap + Goodware, no: with 1 neighbor, the mean drops from 0.825 to 0.786, and with 5, from 0.830 to 0.762. | outros-algoritmos-sobre-os-campos
- KNN_1, KNN_5 | With the fields, do they match the Random Forest? | On the same collection, they come close. On RanDS, they lose by 5.2 and 7.9 points, and on MarauderMap + Goodware, by 8.0 and 10.3. | outros-algoritmos-sobre-os-campos
- KNN_1, KNN_5 | Does aligning the bytes at the PE header help? | Yes, in all tests, but less than in the trees: on RanDS, from 0.688 to 0.718 with 1 neighbor and from 0.689 to 0.718 with 5. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos

### 3. Does the result hold outside the collection?
- KNN_1, KNN_5 | With bytes, do they recognize families they have never seen? | In part: 0.843 with 1 neighbor and 0.858 with 5, without a significant difference from the Random Forest and the GRU. | outros-algoritmos-sobre-os-bytes-boosting-e-vizinhos
- KNN_1, KNN_5 | And with the fields? | Almost the same: 0.876 and 0.854. The Random Forest with fields scores 0.960. | as-conclusoes-valem-com-familias-nunca-vistas
- KNN_1 | Does training on many more files solve it? | With fields, it improves on MarauderMap + Goodware, from 0.774 to 0.859. With raw bytes, it gets worse: from 0.829 to 0.794. This is over 3 splits. | o-treino-ampliado-ajuda-os-modelos-que-faltavam
- KNN_5 | Does training on many more files solve it? | With fields, it improves on MarauderMap + Goodware, from 0.735 to 0.860. With raw bytes, it gets worse: from 0.833 to 0.764. This is over 3 splits. | o-treino-ampliado-ajuda-os-modelos-que-faltavam

### 4. What are the limits?
- KNN_1, KNN_5 | Can we say that they are equivalent to the Random Forest? | With fields and on the same collection, yes, within a margin of 0.7 points with 1 neighbor and 1.4 with 5. | equivalencia-e-bootstrap-em-dois-niveis
