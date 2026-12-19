---
titulo: Logistic regression
subtitulo: Gives each value a weight and adds them up: ransomware on one side, legitimate program on the other.
modelos: LOGREG
---

## funciona: How it works

It is the **linear** model, the simplest reference among those that learn. Each byte or field gets a fixed **weight**, which pushes the score
toward ransomware or toward legitimate program, and the decision comes from the **sum**. It does not notice combinations, such as "this value
is suspicious only if that other one also appears".

{{funciona}}

## desempenho: How it does

There are five tests, the same for all models, and the first is the easiest. Each light dot is one train-and-test run; the larger dot is the
mean. The metric is **balanced accuracy**: 0.5 is a coin flip and 1.0 is getting everything right.

{{desempenho}}

## experimentos: The experiments with it

Each item gives the question, the answer for this model and the way to the data in the full version.

### 1. Does the RNN work, and why?
- LOGREG | With the same bytes, does it keep up with the RNN? | It is slightly below on average: 0.927 on the same collection, versus 0.941. | a-rnn-se-compara-aos-outros-modelos

### 2. What matters more: the model or the representation?
- LOGREG | Does receiving the fields help? | On the same collection, on 2024 and on RanDS, yes: on RanDS, it goes from 0.611 to 0.772. On MarauderMap + Goodware, it drops from 0.791 to 0.625. | outros-algoritmos-sobre-os-campos
- LOGREG | With the fields, does it match the Random Forest? | No. It loses by 6.0 points on RanDS and by 24.1 on MarauderMap + Goodware. | outros-algoritmos-sobre-os-campos
- LOGREG | Does aligning the bytes at the PE header help? | Yes, in all tests: it goes from 0.927 to 0.954 on the same collection and from 0.611 to 0.680 on RanDS. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos

### 3. Does the result hold outside the collection?
- LOGREG | Does it recognize families it has never seen? | In part. With fields, it scores 0.882, versus 0.960 for the Random Forest, without a significant difference. | as-conclusoes-valem-com-familias-nunca-vistas
- LOGREG | Does training on many more files solve it? | It depends on the test. With fields, it rises on MarauderMap + Goodware, from 0.625 to 0.758, and plunges on 2024, from 0.870 to 0.644. This is over 3 splits. | o-treino-ampliado-ajuda-os-modelos-que-faltavam

### 4. What are the limits?
- LOGREG | Can we say that it is equivalent to the Random Forest? | With fields and on the same collection, only within a margin of 5.9 points. | equivalencia-e-bootstrap-em-dois-niveis
