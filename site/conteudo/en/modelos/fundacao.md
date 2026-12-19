---
titulo: TabPFN and TabICL
subtitulo: They arrive already trained and read this work's examples as context.
modelos: TABPFN, TABICL
---

## funciona: How it works

The other models learn from scratch, with the files of this work. These two arrive **ready**: they were trained beforehand on a huge number of
artificial tables. They receive the examples with the answer, plus one file without it, and fill in what is missing. No weight is adjusted.

{{funciona}}

The idea is similar to that of language models, which follow a pattern after seeing a few examples. The limit is the size of that context.

## desempenho: How they do

There are five tests, the same for all models, and the first is the easiest. Each light dot is one train-and-test run; the larger dot is the
mean. The metric is **balanced accuracy**: 0.5 is a coin flip and 1.0 is getting everything right.

{{desempenho}}

TabPFN with raw bytes was run on RanDS only 5 times, because each run takes hours.

## experimentos: The experiments with them

Each item gives the question, the answer for this model and the way to the data in the full version.

### 2. What matters more: the model or the representation?
- TABPFN | With the same bytes, does it beat the others? | On the same collection, it has a mean of 0.966, versus 0.951 for the Random Forest, but no difference tested is significant. | modelos-de-fundacao-tabulares-tabpfn-e-tabicl
- TABICL | With the same bytes, does it beat the others? | No. It scores 0.959 on the same collection, without a significant difference from the Random Forest or the GRU. | modelos-de-fundacao-tabulares-tabpfn-e-tabicl
- TABPFN | Does receiving the fields help? | On the same collection, on 2024 and on RanDS, yes: on RanDS, it goes from 0.720 to 0.881. On MarauderMap + Goodware, it does not change. | outros-algoritmos-sobre-os-campos
- TABICL | Does receiving the fields help? | Yes, in all tests: on RanDS, it goes from 0.722 to 0.871, and on MarauderMap + Goodware, from 0.802 to 0.850. | outros-algoritmos-sobre-os-campos
- TABPFN, TABICL | With the fields, do they beat the Random Forest? | Only on RanDS, by 4.9 points for TabPFN and 3.9 for TabICL. On MarauderMap + Goodware they lose, and on 2024 they tie. | outros-algoritmos-sobre-os-campos
- TABPFN, TABICL | And without the fields that mark the origin of the file? | They improve on MarauderMap + Goodware: TabPFN goes from 0.822 to 0.887 and TabICL from 0.850 to 0.884. | outros-algoritmos-sobre-os-campos
- TABPFN, TABICL | Does aligning the bytes at the PE header help? | Yes, as in the trees: on RanDS, TabPFN goes from 0.720 to 0.857 and TabICL, from 0.722 to 0.853. The aligned TabPFN has the second highest mean on three tests. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos

### 3. Does the result hold outside the collection?
- TABPFN | Does it recognize families it has never seen? | With fields, it has the highest mean of this work in this test, 0.975, without a significant difference from the Random Forest. With bytes, 0.866. | as-conclusoes-valem-com-familias-nunca-vistas
- TABICL | Does it recognize families it has never seen? | With fields, yes: 0.964. With bytes, 0.816: it ranks the files well, but the 0.5 threshold lets more ransomware through. | as-conclusoes-valem-com-familias-nunca-vistas
- TABPFN, TABICL | Does training on many more files solve it? | Not tested. The enlarged training set has 33,922 files, which do not fit in their context. | o-treino-ampliado-ajuda-os-modelos-que-faltavam
- TABPFN, TABICL | And with aligned bytes, on unseen families? | They improve a lot: TabPFN goes from 0.866 to 0.944 and TabICL, from 0.816 to 0.922. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos
