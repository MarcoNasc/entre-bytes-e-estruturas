---
titulo: RNN
subtitulo: Reads the file in blocks, in order, with a short memory of what it has seen.
modelos: RNN
leitura: RNN
foco: RNN
ataque: RNN, RNN_ALINHADO
---

## leitura: How the network reads a file

This is where the work began. The 1,024 bytes arrive in **64 blocks of 16**. At each block, the network mixes what it has just read with
its **memory**, 64 numbers that summarize everything that came before, and casts a **vote**: up for ransomware, down for legitimate
program. The decision is the mean of the 64 votes.

The memory is entirely rebuilt at each block, with the same calculation. That is why what was read long ago gradually fades, a problem that
the [GRU and the LSTM](gru.html) try to solve.

{{leitura}}

This is not a drawing: it is the saved network reading two real files from the test, one from each class, chosen by a fixed rule. They show
**how** the network reads, not how often it is right, which is the subject of the next part. Notice the end of the reading: in the stretches
with only zeros, the network moves to the same vote in both files, and the difference between them comes from what was read earlier.

## desempenho: How it does

There are five tests, the same for all models, and the first is the easiest. Each light dot is one train-and-test run; the larger dot is the
mean. The metric is **balanced accuracy**: 0.5 is a coin flip and 1.0 is getting everything right.

{{desempenho}}

## foco: Where it looks

Each bar is a block of 16 bytes. The height shows how much worse the RNN gets when that block is shuffled among the test files: the taller
the bar, the more it relied on the block.

{{foco}}

The weight is concentrated in the optional header, which holds versions, sizes and permissions. Of the three models analyzed, the RNN is the
one that relies most on a single stretch. [How the other models compare →](../../completo.html#em-que-partes-do-arquivo-os-modelos-se-apoiam)

## ataque: Under attack

The author of a ransomware can edit parts of the header that Windows ignores. Of every 100 ransomware samples that reach the RNN, how many
does it still detect?

{{ataque}}

The edits were made only in memory, and nobody checked whether the edited ransomware still works. [The attack and the defense in the full
version →](../../completo.html#da-para-enganar-os-modelos-editando-o-cabecalho)

## experimentos: The experiments with it

Each item gives the question, the answer for this network and the way to the data in the full version.

### 1. Does the RNN work, and why?
- RNN | Can it tell ransomware from legitimate programs? | Yes, after changing how it receives the bytes: the first version scored 0.634, and the final one reached 0.941 on the same collection. | como-a-pergunta-mudou
- RNN | With the same bytes, does it keep up with the other models? | Yes. The GRU scores 0.944 and the Random Forest 0.951, and no difference tested is significant. | a-rnn-se-compara-aos-outros-modelos
- RNN | Which decision mattered most? | Deciding by the mean of the steps rather than by the last one only: without it, the RNN loses 20.8 points. Without the blocks, it loses 12.1; without the *embedding*, 8.8. | o-que-fez-a-rnn-funcionar
- RNN | Does the gain from the *embedding* come only from a larger network? | No. Between networks of similar size, it adds 7.3 to 8.3 points. | o-ganho-do-embedding-vem-de-ter-mais-parametros

### 2. What matters more: the model or the representation?
- RNN | Does aligning the bytes at the PE header help? | Yes, outside the same collection: 5.1 points on 2024, 3.5 on RanDS and 7.6 on MarauderMap + Goodware. | por-que-os-campos-ganham-a-posicao-dos-bytes
- RNN | With the fields as a sequence, does the order matter? | No. With the fields in header order or shuffled, no difference is significant. | a-ordem-dos-campos-importa-para-uma-rede-recorrente
- RNN | Does the group's CNN do better? | On average, yes: 0.967 versus 0.941 on the same collection. The difference is significant only in AUC. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- RNN | Does adding convolutions before the recurrent part help? | The mean rises from 0.941 to 0.955 on the same collection, but without a significant difference. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- RNN | Which parts of the file does it rely on? | Mostly the optional header. | em-que-partes-do-arquivo-os-modelos-se-apoiam

### 3. Does the result hold outside the collection?
- RNN | Does it recognize families it has never seen? | In part. The mean drops to 0.838, with no significant difference from the GRU and the Random Forest on the same bytes. | os-modelos-generalizam
- RNN | Does it work on files from other groups? | Much less. On RanDS, it detects 84% of the ransomware and flags 34% of the legitimate programs; on MarauderMap + Goodware, 66% and 26%. | os-modelos-funcionam-em-dados-de-outros-grupos
- RNN | Does training on many more files solve it? | It gains the most: on MarauderMap + Goodware, it goes from 0.646 to 0.842, over 3 splits. | o-que-muda-com-mais-dados-no-treino
- RNN | Does it recognize ransomware or the origin of the programs? | Much of it is the origin. Faced with legitimate programs of a new origin, it drops from 0.838 to 0.544. | o-modelo-reconhece-ransomware-ou-a-origem-dos-programas
- RNN | Does this lessen with more origins in training? | It seems so: on RanDS, it goes from 0.902 to 0.801, a drop without significance. | com-mais-origens-no-treino-a-dependencia-diminui
- RNN | Does it separate ransomware from other malware? | Poorly. It flags 68% of other malware and 84% of ransomware. | os-modelos-acusam-tambem-outros-tipos-de-malware
- RNN | What if it also trains on other malware? | It separates them within RanDS but starts to miss outside ransomware: on MarauderMap, detection falls from 75% to 42%. | da-para-separar-ransomware-de-outro-malware-se-o-modelo-aprender-o-que-e-outro-m
- RNN | Trained on the past, does it work in the future? | For known families, yes (91% detected). For new ones, poorly: 22%. | um-modelo-treinado-no-passado-funciona-no-futuro
- RNN | Does more data fix the weak spot in 64-bit files? | Only in part: on MarauderMap, detection in 64 bits goes from 47% to 59%, and in 32 bits it stays at 76%. | o-ponto-fraco-em-64-bits-foi-corrigido

### 4. What are the limits?
- RNN | Does editing the header fool the network? | Yes. With 20 attempts per file, detection falls from 94% to 53%. | um-atacante-consegue-escapar-editando-o-cabecalho
- RNN | Does aligning the bytes protect against the attack? | A little. With 20 attempts, detection goes from 53% to 62%, without a significant difference. Analysis done after the thesis. | alinhar-os-bytes-protege-contra-o-ataque
- RNN | Is there a defense? | Against this attack, yes. Trained without the editable fields, it goes from 0.940 to 0.950 on the same collection. Against an attacker who knows the defense, it was not tested. | ha-defesa
- RNN | Does training on more data protect against the attack? | No. Over 3 splits, detection of the attacked samples falls from 68% to 43%. | mais-dados-no-treino-protegem-contra-o-ataque
- RNN | Would it do for an antivirus, with few false alarms? | No. With a target of 1% false alarms, detection falls from 94% to 51%. | quanto-se-detecta-com-poucos-falsos-positivos
- RNN | What if ransomware is rare? | With 1 ransomware sample per thousand RanDS programs, there would be 406 false alarms for each detection. | ransomware-raro
- RNN | Do near-identical files inflate the result? | On average, yes: 0.929 in the ordinary split and 0.837 with near-identical files kept on the same side, without significance. | arquivos-quase-iguais-no-treino-e-no-teste-inflam-o-resultado
- RNN | Can we say that the RNN and the GRU are equivalent? | Only within a margin of 2.3 points on the same collection and 10.2 with unseen families. | equivalencia-e-bootstrap-em-dois-niveis
