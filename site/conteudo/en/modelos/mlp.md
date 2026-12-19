---
titulo: MLP
subtitulo: A simple neural network that receives the 41 fields all at once.
modelos: MLP
ataque: MLP_CAMPOS, MLP_ALINHADO, MLP_BYTES
---

## funciona: How it works

It is the most common neural network. The 41 fields go in all together, with no order, and pass through **layers** of neurons: each one adds up
what it receives, with learned weights, and passes the result on. It has no memory and no filters.

{{funciona}}

It is in this work to answer one question: did the networks' disadvantage come from being networks, or from receiving bytes? After the thesis, it also received the raw and the aligned bytes, to separate the effect of the model from the effect of the input.

## desempenho: How it does

There are five tests, the same for all models, and the first is the easiest. Each light dot is one train-and-test run; the larger dot is the
mean. The metric is **balanced accuracy**: 0.5 is a coin flip and 1.0 is getting everything right.

{{desempenho}}

## ataque: Under attack

The author of a ransomware can edit parts of the header that Windows ignores. Of every 100 ransomware files that reach the MLP, how
many does it still detect? It was attacked after the thesis, with the same attack as the other models.

{{ataque}}

With the 41 fields, it is the one that resists the most among the models attacked, but it loses too. The edits were made only in
memory, and nobody checked whether the edited ransomware still works. [The attack in the full version →](../../completo.html#alinhar-os-bytes-protege-contra-o-ataque)

## experimentos: The experiments with it

Each item gives the question, the answer for this network and the way to the data in the full version.

### 2. What matters more: the model or the representation?
- MLP | With the fields, does a network match the Random Forest? | For the most part, yes: 0.980 versus 0.986 on the same collection, 0.934 versus 0.944 on 2024 and 0.829 versus 0.832 on RanDS, without a significant difference. | uma-rede-neural-sobre-os-campos-alcanca-o-random-forest
- MLP | And on MarauderMap + Goodware? | It collapses: 0.687, versus 0.866 for the Random Forest. Without the fields that mark the origin of the file, it rises to 0.810. | uma-rede-neural-sobre-os-campos-alcanca-o-random-forest
- MLP | Does it beat a network that reads the bytes? | In three of the four tests, yes: it is 3.3 to 11.2 points above the GRU. On MarauderMap + Goodware, it is 7.9 below. | uma-rede-neural-sobre-os-campos-alcanca-o-random-forest
- MLP | And with the same raw bytes? | It is at the level of the GRU: 0.945 versus 0.946 on the same collection. The advantage comes from the input, not from being a different network. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos
- MLP | Does aligning the bytes help? | Yes, in all tests: on RanDS, it goes from 0.667 to 0.769. With the fields, it goes further on four tests. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos
- MLP | Would reading the fields as a sequence be better? | No. The GRU with the same fields does not significantly beat it in any test and is 6.0 points below on 2024. | a-ordem-dos-campos-importa-para-uma-rede-recorrente

### 3. Does the result hold outside the collection?
- MLP | Does it recognize families it has never seen? | Well, but with a lower mean than the Random Forest: 0.921 versus 0.960, without a significant difference. | as-conclusoes-valem-com-familias-nunca-vistas
- MLP | Does training on many more files solve it? | It helps a lot where it did worst: on MarauderMap + Goodware, it goes from 0.689 to 0.857, over 3 splits. | o-treino-ampliado-ajuda-os-modelos-que-faltavam

### 4. What are the limits?
- MLP | Does editing the header fool the network? | Yes, but with fields it resists better than any other model attacked: with 20 attempts, it detects 90%, versus 53% with raw bytes and 72% with aligned bytes. Analysis done after the thesis. | alinhar-os-bytes-protege-contra-o-ataque
