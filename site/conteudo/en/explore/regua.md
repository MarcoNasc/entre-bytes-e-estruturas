---
titulo: The difficulty scale
subtitulo: Does the model that does best in the easy test stay ahead when the test gets harder?
chamada: Drag from the easiest test to the hardest and watch the models trade places.
convite: Change the test and watch the ranking rearrange itself
testes:
  - mesma_coleta | Same collection | Files from the same dataset, kept out of training. It is the most common test, and the easiest.
  - familias | Unseen families | The ransomware in the test comes from families that were left out of training.
  - 2024 | 2024 dataset | Newer files, collected by the same research group.
  - outras_fontes | MarauderMap + Goodware | Ransomware and legitimate programs from two datasets by other groups.
  - rands | RanDS | A large dataset from another group, with ransomware and legitimate programs.
principais: RANDOM_FOREST.campos, TABPFN.campos, MLP.campos, XCEPTION.bytes, RANDOM_FOREST.alinhados, XGBOOST.bytes, KNN_1.bytes, RANDOM_FOREST.bytes, GRU.bytes, RNN.bytes, LOGREG.bytes
---

All models were trained on the same dataset and tested in five ways. Change the test and see who rises and who falls. The color shows what
the model receives.

{{painel}}

**What to look for.** In the easy test, almost all of them sit together at the top, and the choice of model seems not to matter. As the
test gets harder, the positions spread out, and the colors tell more than the names: go to RanDS and see which inputs come out on top.

**Caveats.** The list is ordered by mean, and small differences between neighbors are not significant. The tests on the scale go from the
highest to the lowest mean over the combinations of model and input. The intervals and the statistical tests are in the
[full version](../../completo.html#os-modelos-generalizam).
