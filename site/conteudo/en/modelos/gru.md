---
titulo: GRU and LSTM
subtitulo: They read the file in blocks and, at each one, decide what to keep and what to forget.
modelos: GRU, LSTM
leitura: GRU, LSTM
foco: GRU
ataque: GRU, GRU_ALINHADO
---

## leitura: How the network reads a file

The 1,024 bytes arrive in **64 blocks of 16**. At each block, the network combines what it has just read with its **memory**, 64 numbers
that summarize everything that came before, and casts a **vote**: up for ransomware, down for legitimate program. The decision is the mean
of the 64 votes.

What sets them apart from a simple RNN are the **gates**, calculations that decide how much of the old memory stays and how much is
replaced. The GRU has two. The LSTM has three, plus a second memory.

{{leitura}}

This is not a drawing: it is the saved network reading two real files from the test, one from each class. They were chosen by a fixed rule,
the probability closest to the GRU's median. They show **how** the network reads, not how often it is right, which is the subject of the next
part. The vote of a block also depends on the earlier blocks, because of the memory.

## desempenho: How they do

There are five tests, the same for all models, and the first is the easiest. Each light dot is one train-and-test run; the larger dot is the
mean. The metric is **balanced accuracy**: 0.5 is a coin flip and 1.0 is getting everything right.

{{desempenho}}

## foco: Where it looks

Each bar is a block of 16 bytes. The height shows how much worse the GRU gets when that block is shuffled among the test files: the taller
the bar, the more it relied on the block.

{{foco}}

Most of the weight is in the optional header and in the region of the *stub* and the *Rich header*. No block decides on its own: the largest
drop is small, 1.4 points of AUC, the measure of how well the network's score separates the two classes. [How the other models compare →](../../completo.html#em-que-partes-do-arquivo-os-modelos-se-apoiam)

## ataque: Under attack

The author of a ransomware can edit parts of the header that Windows ignores. Of every 100 ransomware samples that reach the GRU, how many
does it still detect?

{{ataque}}

Of the models attacked, the GRU is the most fragile. The edits were made only in memory, and nobody checked whether the edited ransomware
still works. [The attack and the defense in the full version →](../../completo.html#da-para-enganar-os-modelos-editando-o-cabecalho)

## experimentos: The experiments with them

Each item gives the question, the answer for this network and the way to the data in the full version.

### 1. Does the RNN work, and why?
- GRU, LSTM | With the same bytes, do they beat the simple RNN? | No. On the same collection, the GRU scores 0.944, the RNN 0.941 and the LSTM 0.938, and no difference tested is significant. | a-rnn-se-compara-aos-outros-modelos
- GRU, LSTM | Does reading the file in both directions help? | No. The BiGRU ties with the GRU (0.944), and the BiLSTM scores 0.940, versus 0.938 for the LSTM. | outras-arquiteturas-bilstm-bigru-irnn-e-transformer

### 2. What matters more: the model or the representation?
- GRU | Does aligning the bytes at the PE header help? | Little. The gain is significant only on MarauderMap + Goodware: 2.8 points, or 5.0 if the network receives only the PE header part. | por-que-os-campos-ganham-a-posicao-dos-bytes
- LSTM | And in the LSTM, does aligning help? | Little. It is significant only on MarauderMap + Goodware, where it goes from 0.746 to 0.793. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos
- GRU | What about giving it the parsed fields, one per step? | It helps on the same collection (+2.8 points) and on RanDS (+10.3) but hurts on MarauderMap + Goodware (−7.3). The order of the fields hardly matters. | a-ordem-dos-campos-importa-para-uma-rede-recorrente
- GRU | Does a simple network on the fields beat it? | Yes, in three of the four tests, by 3.3 to 11.2 points. On MarauderMap + Goodware, the GRU is 7.9 points ahead. | uma-rede-neural-sobre-os-campos-alcanca-o-random-forest
- GRU, LSTM | Does the group's CNN do better? | On average, yes: 0.967 on the same collection, versus 0.946 for the GRU and 0.933 for the LSTM. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- GRU, LSTM | Does adding convolutions before the recurrent part help? | The means rise: with unseen families, the GRU goes from 0.864 to 0.893, and the LSTM from 0.827 to 0.871. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- GRU | Does it depend on neighboring bytes staying together? | Yes. With the positions shuffled, it loses 8.3 points on RanDS; the Random Forest does not change. | a-vantagem-da-cnn-vem-da-imagem
- GRU | Which parts of the file does it rely on? | Mostly the optional header. | em-que-partes-do-arquivo-os-modelos-se-apoiam

### 3. Does the result hold outside the collection?
- GRU, LSTM | Does it recognize families it has never seen? | In part. The GRU drops to 0.864, the highest mean among RNN, GRU, LSTM and Random Forest on the same bytes, but without a significant difference. The LSTM drops to 0.827. | os-modelos-generalizam
- GRU, LSTM | Does it work on files from other groups? | Much less. On RanDS, the GRU detects 76% of the ransomware and flags 32% of the legitimate programs; the LSTM, 72% and 33%. | os-modelos-funcionam-em-dados-de-outros-grupos
- GRU, LSTM | Does training on many more files solve it? | It improves. On MarauderMap + Goodware, the GRU goes from 0.750 to 0.861, and the LSTM from 0.711 to 0.866, over 3 splits. | o-que-muda-com-mais-dados-no-treino
- GRU, LSTM | Does it recognize ransomware or the origin of the programs? | Much of it is the origin. Faced with legitimate programs of a new origin, the GRU drops from 0.847 to 0.499, and the LSTM from 0.791 to 0.552. | o-modelo-reconhece-ransomware-ou-a-origem-dos-programas
- GRU | Does this lessen with more origins in training? | It seems so: on RanDS, it goes from 0.910 to 0.836, a drop without significance. | com-mais-origens-no-treino-a-dependencia-diminui
- GRU, LSTM | Does it separate ransomware from other malware? | No. The GRU flags 74% of other malware, almost the same as the 76% of ransomware. For the LSTM, 71% and 72%. | os-modelos-acusam-tambem-outros-tipos-de-malware
- GRU | Trained on the past, does it work in the future? | For known families, yes (93% detected). For new ones, poorly: 23%. | um-modelo-treinado-no-passado-funciona-no-futuro
- GRU | Does more data fix the weak spot in 64-bit files? | Little outside the collection: on MarauderMap, detection in 64 bits goes from 55% to 60%. | o-ponto-fraco-em-64-bits-foi-corrigido

### 4. What are the limits?
- GRU | Does editing the header fool the network? | Yes. With 20 attempts per file, detection falls from 94% to 17%. | um-atacante-consegue-escapar-editando-o-cabecalho
- GRU | Does aligning the bytes protect against the attack? | No. With 20 attempts, the aligned GRU detects 17%, as with raw bytes. Analysis done after the thesis. | alinhar-os-bytes-protege-contra-o-ataque
- GRU | Is there a defense? | Against this attack, yes. Trained without the editable fields, the GRU goes from 0.946 to 0.964 on the same collection. Against an attacker who knows the defense, it was not tested. | ha-defesa
- GRU | Does training on more data protect against the attack? | No. Over 3 splits, it detects 27% of the attacked samples before and 27% after. | mais-dados-no-treino-protegem-contra-o-ataque
- GRU | Would it do for an antivirus, with few false alarms? | With a target of 1% false alarms, detection falls from 94% to 76%. | quanto-se-detecta-com-poucos-falsos-positivos
- GRU | What if ransomware is rare? | With 1 ransomware sample per thousand RanDS programs, there would be 427 false alarms for each detection. | ransomware-raro
- GRU | Do near-identical files inflate the result? | On average, yes: 0.940 in the ordinary split and 0.872 with near-identical files kept on the same side, without significance. | arquivos-quase-iguais-no-treino-e-no-teste-inflam-o-resultado
- GRU | Can we say that the GRU and the RNN are equivalent? | Only within a margin of 2.3 points on the same collection and 10.2 with unseen families. | equivalencia-e-bootstrap-em-dois-niveis
