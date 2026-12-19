---
titulo: Random Forest
subtitulo: 500 trees ask questions about the header values, and each one casts a vote.
modelos: RANDOM_FOREST
leitura: RANDOM_FOREST
foco: RANDOM_FOREST
ataque: CAMPOS, RF_ALINHADO, RANDOM_FOREST
campos:
  - e_lfanew | Start of the PE header | num
  - machine | Processor code | num
  - n_secoes | Number of sections | num
  - timestamp | Compilation date | data
  - tam_cab_opcional | Size of the optional header | num
  - characteristics | File characteristics | num
  - magic | Optional header format | num
  - linker | Linker version | versao
  - linker_major | Major linker version | num
  - size_of_code | Size of the code | num
  - entry_point | Entry point | num
  - image_base | Load address | num
  - section_alignment | Section alignment in memory | num
  - file_alignment | Section alignment on disk | num
  - os_major | Minimum system version | num
  - subsystem_major | Subsystem version | num
  - size_of_image | Size in memory | num
  - size_of_headers | Size of the headers | num
  - checksum | Checksum | num
  - subsystem | Subsystem | num
  - dll_characteristics | Security permissions | num
  - rich | Rich header | sim
  - rich_entradas | Tools in the Rich header | num
  - secoes_exec_e_gravavel | Executable and writable sections | num
  - secoes_incomuns | Sections with unusual names | num
  - stub_borland | Borland stub | sim
  - dir_export | export table | sim
  - dir_import | import table | sim
  - dir_resource | resources | sim
  - dir_exception | exception table | sim
  - dir_security | digital signature | sim
  - dir_reloc | relocation table | sim
  - dir_debug | debug data | sim
  - dir_architecture | architecture data | sim
  - dir_globalptr | global pointer | sim
  - dir_tls | thread-local data (TLS) | sim
  - dir_load_config | load configuration | sim
  - dir_bound_import | bound import | sim
  - dir_iat | import address table | sim
  - dir_delay_import | delayed import | sim
  - dir_clr | .NET header | sim
---

## leitura: How the forest decides

Instead of the bytes, this Random Forest receives **41 values parsed from the header**: dates, versions, sizes, permissions. Each tree asks a
sequence of questions about them, and the answer to one determines the next. At the end of the path is the **vote**. The forest has 500 trees,
each trained on a different sample of the files, and the decision is the fraction of them that votes ransomware.

{{leitura}}

This is not a drawing: these are the 500 trees of one of the 20 runs, with the same two real files as on the other pages. The model was trained
again for this page, because it had not been saved, and it repeated the recorded predictions exactly. These are two files and one run: they show
**how** the forest decides, not how often it is right.

## desempenho: How it does

The same algorithm received three versions of the same information. Switch the input and watch the dots move: this is the central result of the
work. There are five tests, the same for all models, and the first is the easiest. Each light dot is one train-and-test run; the larger dot is
the mean. The metric is **balanced accuracy**: 0.5 is a coin flip and 1.0 is getting everything right.

{{desempenho}}

## foco: Where it looks

This analysis uses the Random Forest that receives the **raw bytes**. Each bar is a block of 16 bytes, and the height shows how much worse it
gets when that block is shuffled among the test files.

{{foco}}

Mind the scale: here the largest drop is 0.2 points of AUC, much less than for the [GRU](gru.html#foco) or the [RNN](rnn.html#foco). The Random
Forest spreads out its decision, and no single block is greatly missed. [How the models compare →](../../completo.html#em-que-partes-do-arquivo-os-modelos-se-apoiam)

## ataque: Under attack

The author of a ransomware can edit parts of the header that Windows ignores. Of every 100 ransomware samples, how many does the Random Forest
still detect?

{{ataque}}

With the 41 fields or with the aligned bytes, it resists much better than with the raw bytes, but it loses too. The edits were made only in memory, and nobody checked whether the
edited ransomware still works. [The attack and the defense in the full version →](../../completo.html#da-para-enganar-os-modelos-editando-o-cabecalho)

## experimentos: The experiments with it

Each item gives the question, the answer for this model and the way to the data in the full version.

### 1. Does the RNN work, and why?
- RANDOM_FOREST | With the same bytes, does it beat the RNN? | On average, by 1.0 point: 0.951 versus 0.941 on the same collection, without a significant difference. | a-rnn-se-compara-aos-outros-modelos

### 2. What matters more: the model or the representation?
- RANDOM_FOREST | Raw bytes or fields? | Fields. They add 3.5 points on the same collection and 14.8 with unseen families, both differences significant. | bytes-crus-ou-campos-interpretados
- RANDOM_FOREST | Why do the fields win? | Largely because of position. Just aligning the bytes adds 2.4 points on the same collection and 13.5 on RanDS. | por-que-os-campos-ganham-a-posicao-dos-bytes
- RANDOM_FOREST | Does the gain come from throwing away the bytes that alignment discards? | No. Zeroing those bytes without aligning changes at most 0.2 points. | o-ganho-do-alinhamento-vem-dos-bytes-que-ele-descarta
- RANDOM_FOREST | Does combining fields and aligned bytes help? | It depends on the test: on MarauderMap + Goodware, it goes from 0.866 to 0.885; on 2024, it drops from 0.944 to 0.922. | campos-e-bytes-alinhados-juntos
- RANDOM_FOREST | Do the other models that read each position as a column also gain from alignment? | Yes, all of them: on RanDS, from 2.9 points (5 neighbors) to 18.0 (HistGradientBoosting). In the networks, the gain is much smaller. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos
- RANDOM_FOREST | Does it depend on neighboring bytes staying together? | No. With the positions shuffled, the result is the same; the networks get worse. | a-vantagem-da-cnn-vem-da-imagem
- RANDOM_FOREST | Does looking at the whole file help? | No. With features of the whole file, it scores 0.983 on the same collection; with the 41 fields from the start, 0.986. | olhar-o-arquivo-inteiro-ajuda
- RANDOM_FOREST | Does another algorithm make better use of the fields? | Without pretraining, none. TabPFN and TabICL win on RanDS, by 4.9 and 3.9 points, and lose on MarauderMap + Goodware. | outros-algoritmos-sobre-os-campos
- RANDOM_FOREST | Does tuning the parameters change anything? | No: 0.984 tuned and 0.986 with the default parameters, on the same collection. | boosting-com-o-mesmo-orcamento-de-ajuste
- RANDOM_FOREST | Does combining it with the group's CNN help? | No. On RanDS, the mean of the two scores 0.799, and it alone, 0.832. | juntar-o-random-forest-com-campos-e-a-cnn-ajuda
- RANDOM_FOREST | Which parts of the file does it rely on? | With raw bytes, on several at once: no single block costs more than 0.2 points of AUC. | em-que-partes-do-arquivo-os-modelos-se-apoiam

### 3. Does the result hold outside the collection?
- RANDOM_FOREST | Does it recognize families it has never seen? | With the fields, well: 0.960. With the raw bytes, it drops to 0.812. | bytes-crus-ou-campos-interpretados
- RANDOM_FOREST | Does it work on files from other groups? | Less, but it is among the best. On RanDS, with fields, it detects 94% of the ransomware and flags 28% of the legitimate programs. | os-modelos-funcionam-em-dados-de-outros-grupos
- RANDOM_FOREST | Does training on many more files solve it? | In part. With fields, it goes from 0.868 to 0.897 on MarauderMap + Goodware but drops from 0.953 to 0.922 on 2024, over 3 splits. | o-que-muda-com-mais-dados-no-treino
- RANDOM_FOREST | How many training files are enough? | Few. With 5 thousand, the version with fields already scores 0.866 on the other sources, more than the GRU with 34 thousand. | quantos-dados-bastam
- RANDOM_FOREST | Does it recognize ransomware or the origin of the programs? | Part of it is the origin. Faced with legitimate programs of a new origin, the version with fields drops from 0.962 to 0.641. | o-modelo-reconhece-ransomware-ou-a-origem-dos-programas
- RANDOM_FOREST | Does this lessen with more origins in training? | It seems so: on RanDS, with fields, it goes from 0.942 to 0.881, a drop without significance. | com-mais-origens-no-treino-a-dependencia-diminui
- RANDOM_FOREST | Is it better to have many legitimate programs or many origins? | Many origins. With 500 programs, going from 1 to 8 origins takes it from 0.572 to 0.878. | com-mais-origens-no-treino-a-dependencia-diminui
- RANDOM_FOREST | And trained only on programs from Windows? | It flags almost all the others: with raw bytes, 92.6% of the legitimate programs from other sources. | o-vies-de-origem-dos-goodwares
- RANDOM_FOREST | Does it separate ransomware from other malware? | No. With fields, it flags 80% of other malware and 94% of ransomware. | os-modelos-acusam-tambem-outros-tipos-de-malware
- RANDOM_FOREST | What if it also trains on other malware? | It separates them within RanDS, but on MarauderMap ransomware detection falls from 82% to 41%. | da-para-separar-ransomware-de-outro-malware-se-o-modelo-aprender-o-que-e-outro-m
- RANDOM_FOREST | Can false alarms be reduced by changing the threshold? | With fields, yes: on RanDS, from 28% to 10%, with detection going from 94% to 87%. | da-para-reduzir-o-alarme-falso-so-mudando-o-limiar
- RANDOM_FOREST | Trained on the past, does it work in the future? | With fields, it detects 97% of the known families and 55% of the new ones, the highest rate among those tested. | um-modelo-treinado-no-passado-funciona-no-futuro
- RANDOM_FOREST | Does more data fix the weak spot in 64-bit files? | Not outside the collection: on MarauderMap, with fields, detection in 64 bits falls from 70% to 62%. | o-ponto-fraco-em-64-bits-foi-corrigido

### 4. What are the limits?
- RANDOM_FOREST | Does editing the header fool the model? | Yes. With 20 attempts per file, detection falls from 99% to 83% with fields, and from 95% to 63% with raw bytes. | um-atacante-consegue-escapar-editando-o-cabecalho
- RANDOM_FOREST | Does aligning the bytes protect against the attack? | Yes. With 20 attempts, detection goes from 63% with raw bytes to 81% with aligned bytes, close to the 83% with fields. Analysis done after the thesis. | alinhar-os-bytes-protege-contra-o-ataque
- RANDOM_FOREST | Is there a defense? | Against this attack, yes. Without the editable fields, the version with fields scores 0.985 on the same collection but loses on 2024: from 0.944 to 0.918. | ha-defesa
- RANDOM_FOREST | What if the attacker knows the defense? | They edit other bytes and bring the version with fields down to 69% detection. The version with raw bytes barely feels it. | um-atacante-que-conhece-a-defesa
- RANDOM_FOREST | Does training on more data protect against the attack? | No. Over 3 splits, detection of the attacked samples falls from 86% to 53% with fields. | mais-dados-no-treino-protegem-contra-o-ataque
- RANDOM_FOREST | Would it do for an antivirus, with few false alarms? | With fields, it loses the least: with a target of 1% false alarms, it goes from 99% to 98%. With raw bytes, from 95% to 80%. | quanto-se-detecta-com-poucos-falsos-positivos
- RANDOM_FOREST | What if ransomware is rare? | With 1 ransomware sample per thousand RanDS programs, the version with fields would raise 294 false alarms for each detection. | ransomware-raro
- RANDOM_FOREST | Do near-identical files inflate the result? | Little with fields: 0.988 in the ordinary split and 0.972 with near-identical files kept on the same side. With raw bytes, from 0.950 to 0.859. | arquivos-quase-iguais-no-treino-e-no-teste-inflam-o-resultado
