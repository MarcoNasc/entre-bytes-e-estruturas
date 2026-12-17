---
titulo: Simulador de antivírus
subtitulo: Um modelo que acerta bastante no teste ainda pode ser inútil num computador de verdade.
chamada: Diga quão raro é o ransomware e veja quantos alarmes falsos aparecem para cada um detectado.
convite: Veja o que acontece quando ransomware é raro
modelos:
  - CAMPOS | Random Forest, 41 campos
  - CAMPOS_SEM_ORIGEM | Random Forest, campos sem os da origem
  - RANDOM_FOREST | Random Forest, bytes crus
  - XGBOOST | XGBoost, bytes crus
  - HIST_GB | HistGradientBoosting, bytes crus
  - XCEPTION | CNN do grupo, bytes crus
  - GRU | GRU, bytes crus
  - RNN | RNN, bytes crus
---

Nos testes, ransomwares e programas legítimos pesam igual. Num computador comum, quase tudo é legítimo. Cada quadrado abaixo é um
programa, de um total de mil. Diminua a presença de ransomware e veja o que sobra no meio dos alarmes.

{{painel}}

**O que observar.** A taxa de alarme falso não muda quando o ransomware fica raro, mas os alarmes certos viram uma minoria. Com 1 ransomware
em cada mil programas, todos os modelos dão mais de 80 alarmes falsos para cada detecção. No modo rígido, os alarmes falsos quase somem,
e a detecção some junto.

**Cuidados.** A conta usa a detecção e o alarme falso médios das 20 rodadas, medidos em arquivos de outros grupos. Os quadrados são
arredondados para programas inteiros; a razão entre alarmes usa os valores exatos. No modo rígido, o limiar foi escolhido nos programas
legítimos do RanDS para dar 0,1% de alarme falso. [Os números na versão completa →](../completo.html#ransomware-raro)
