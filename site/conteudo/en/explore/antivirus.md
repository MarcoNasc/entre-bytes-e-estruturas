---
titulo: Antivirus simulator
subtitulo: A model that does well in the test can still be useless on a real computer.
chamada: Say how rare ransomware is and see how many false alarms come with each detection.
convite: See what happens when ransomware is rare
modelos:
  - CAMPOS | Random Forest, 41 fields
  - CAMPOS_SEM_ORIGEM | Random Forest, fields without those of origin
  - RANDOM_FOREST | Random Forest, raw bytes
  - XGBOOST | XGBoost, raw bytes
  - HIST_GB | HistGradientBoosting, raw bytes
  - XCEPTION | Group's CNN, raw bytes
  - GRU | GRU, raw bytes
  - RNN | RNN, raw bytes
---

In the tests, ransomware and legitimate programs weigh the same. On an ordinary computer, almost everything is legitimate. Each square below
is a program, out of a thousand. Lower the share of ransomware and see what is left among the alarms.

{{painel}}

**What to look for.** The false alarm rate does not change when ransomware becomes rare, but the correct alarms become a minority. With 1
ransomware sample per thousand programs, every model raises more than 80 false alarms for each detection. In strict mode, the false alarms
almost vanish, and detection vanishes with them.

**Caveats.** The calculation uses the mean detection and false alarm rates of the 20 runs, measured on files from other groups. The squares
are rounded to whole programs; the ratio between alarms uses the exact values. In strict mode, the threshold was chosen on the legitimate
programs of RanDS to give a 0.1% false alarm rate.
[The numbers in the full version (Portuguese) →](../../completo.html#ransomware-raro)
