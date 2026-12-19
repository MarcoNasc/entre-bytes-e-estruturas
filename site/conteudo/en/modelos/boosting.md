---
titulo: Boosting
subtitulo: Small trees in a line: each one corrects the mistakes of those before it.
modelos: XGBOOST, HIST_GB
ataque: XGBOOST, XGB_ALINHADO, XGB_CAMPOS, HIST_GB
---

## funciona: How it works

In the Random Forest, the trees are trained separately and vote. In *boosting*, they come **in a line**: the first makes a guess, the second
learns to correct the error that is left, the third corrects what still remains, and so on. The final score is the **sum** of them all.

{{funciona}}

Two widely used implementations were tested: **XGBoost** and scikit-learn's **HistGradientBoosting**.

## desempenho: How they do

There are five tests, the same for all models, and the first is the easiest. Each light dot is one train-and-test run; the larger dot is the
mean. The metric is **balanced accuracy**: 0.5 is a coin flip and 1.0 is getting everything right.

{{desempenho}}

## ataque: Under attack

The author of a ransomware can edit parts of the header that Windows ignores. Of every 100 ransomware samples, how many does *boosting* still
detect?

{{ataque}}

XGBoost with fields is the only one that also gets clearly worse when the fields are blanked. The edits were made only in memory, and nobody
checked whether the edited ransomware still works. [The numbers in the full version →](../../completo.html#o-boosting-resiste-a-adulteracao-do-cabecalho)

## experimentos: The experiments with them

Each item gives the question, the answer for this algorithm and the way to the data in the full version.

### 2. What matters more: the model or the representation?
- XGBOOST, HIST_GB | With the same bytes, does *boosting* beat the others? | On average, by a little: 0.963 and 0.964 on the same collection, versus 0.951 for the Random Forest, without a significant difference. | outros-algoritmos-sobre-os-bytes-boosting-e-vizinhos
- XGBOOST, HIST_GB | And outside the collection? | It beats the GRU on 2024 and on MarauderMap + Goodware, by about 5 points. Against the Random Forest, it wins only on RanDS. | outros-algoritmos-sobre-os-bytes-boosting-e-vizinhos
- XGBOOST | Does receiving the fields help? | On the same collection, on 2024 and on RanDS, yes. On MarauderMap + Goodware, no: 0.809, versus 0.814 with the bytes. | outros-algoritmos-sobre-os-campos
- HIST_GB | Does receiving the fields help? | On the same collection and on RanDS, yes. On 2024 it hardly changes, and on MarauderMap + Goodware the mean drops from 0.820 to 0.810. | outros-algoritmos-sobre-os-campos
- XGBOOST | With the fields, does it match the Random Forest? | On the same collection, yes. Outside it, it loses by 3.6 points on 2024 and by 5.7 on MarauderMap + Goodware. | outros-algoritmos-sobre-os-campos
- HIST_GB | With the fields, does it match the Random Forest? | On the same collection, yes. Outside it, it loses by 7.6 points on RanDS and by 5.6 on MarauderMap + Goodware. | outros-algoritmos-sobre-os-campos
- XGBOOST, HIST_GB | Why does it make less of the fields? | In part, because it relies more on the fields that mark the origin of the file: 62% of the importance in XGBoost and 66% in HistGradientBoosting, versus 47% in the Random Forest. | por-que-o-boosting-aproveita-menos-os-campos
- XGBOOST, HIST_GB | Does tuning the parameters solve it? | No. Tuned, it remains below the Random Forest with fields on MarauderMap + Goodware. | boosting-com-o-mesmo-orcamento-de-ajuste
- XGBOOST | Does aligning the bytes at the PE header help? | Yes: 1.8 points on the same collection and 17.0 on RanDS. | por-que-os-campos-ganham-a-posicao-dos-bytes
- HIST_GB | Does aligning the bytes at the PE header help? | Yes: it goes from 0.964 to 0.985 on the same collection and from 0.720 to 0.901 on RanDS, the highest mean on that test. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos

### 3. Does the result hold outside the collection?
- XGBOOST, HIST_GB | Does it recognize families it has never seen? | With the fields, well: 0.954 for XGBoost and 0.958 for HistGradientBoosting, without a significant difference from the Random Forest. | as-conclusoes-valem-com-familias-nunca-vistas
- XGBOOST | Does it recognize ransomware or the origin of the programs? | Part of it is the origin. Faced with legitimate programs of a new origin, with fields, it drops from 0.949 to 0.764, the smallest drop among those tested. | o-modelo-reconhece-ransomware-ou-a-origem-dos-programas
- XGBOOST, HIST_GB | Does training on many more files solve it? | With fields, it improves a lot on MarauderMap + Goodware: from 0.794 to 0.889 for XGBoost and from 0.799 to 0.892 for HistGradientBoosting, over 3 splits. | o-treino-ampliado-ajuda-os-modelos-que-faltavam

### 4. What are the limits?
- XGBOOST | Does editing the header fool the model? | Yes. With 20 attempts, detection falls from 97% to 57% with raw bytes. With fields, from 98% to 62%, while the Random Forest stays at 83%. | o-boosting-resiste-a-adulteracao-do-cabecalho
- HIST_GB | Does editing the header fool the model? | Yes. With 20 attempts, detection falls from 97% to 74% with raw bytes. | o-boosting-resiste-a-adulteracao-do-cabecalho
- XGBOOST | Does aligning the bytes protect against the attack? | Yes. With 20 attempts, the aligned XGBoost detects 86%, versus 57% with raw bytes and 62% with fields. Analysis done after the thesis. | alinhar-os-bytes-protege-contra-o-ataque
- XGBOOST, HIST_GB | What if ransomware is rare? | With 1 ransomware sample per thousand RanDS programs, XGBoost would raise 473 false alarms for each detection, and HistGradientBoosting, 488. | ransomware-raro
- XGBOOST, HIST_GB | Can we say that it is equivalent to the Random Forest? | With fields and on the same collection, yes, within a margin of 0.7 points for XGBoost and 0.8 for HistGradientBoosting. | equivalencia-e-bootstrap-em-dois-niveis
