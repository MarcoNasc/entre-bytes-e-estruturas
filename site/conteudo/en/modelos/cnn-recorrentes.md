---
titulo: CNN with recurrent networks
subtitulo: Filters look for patterns in the bytes, and a network with memory reads what they found.
modelos: CONV_GRU, CONV_LSTM, CONV_RNN, CNN+GRU, CNN+LSTM, CNN+RNN
---

## funciona: How it works

There are two ways to combine the ideas. In the first, two layers of **filters** pass over the byte sequence before the recurrent part, which
reads the result block by block. It is a single network, trained in one go.

{{funciona}}

In the second, the networks remain separate: the group's CNN and a recurrent network each analyze the file, and the final score is the **mean**
of the two. Nothing is trained again.

## desempenho: How they do

There are five tests, the same for all models, and the first is the easiest. Each light dot is one train-and-test run; the larger dot is the
mean. The metric is **balanced accuracy**: 0.5 is a coin flip and 1.0 is getting everything right.

{{desempenho}}

## experimentos: The experiments with them

Each item gives the question, the answer for this combination and the way to the data in the full version.

### 2. What matters more: the model or the representation?
- CONV_GRU | Do filters at the input help the GRU? | The mean rises from 0.946 to 0.959 on the same collection, without a significant difference. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- CONV_LSTM | Do filters at the input help the LSTM? | Yes. On the same collection, the gain is 2.8 points, the only significant one among the three networks. | cnn-comparacoes-estatisticas-e-reproducao-do-artigo
- CONV_RNN | Do filters at the input help the RNN? | The mean rises from 0.941 to 0.955 on the same collection, without a significant difference. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- CONV_GRU, CONV_LSTM, CONV_RNN | Do they match the group's CNN? | On average, no. With unseen families, they range from 0.871 to 0.893, and the group's CNN scores 0.909. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- CNN+RNN, CNN+LSTM, CNN+GRU | Does averaging with a recurrent network improve the group's CNN? | Not significantly. The means change little, up in some tests and down in others. | cnn-comparacoes-estatisticas-e-reproducao-do-artigo
- CONV_GRU, CONV_LSTM, CONV_RNN | Does aligning the bytes at the PE header help? | Little, and no difference is significant. On MarauderMap + Goodware, the Conv + LSTM drops from 0.804 to 0.766. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos
- CNN+RNN, CNN+LSTM, CNN+GRU | And in the means with the group's CNN? | It helps a little: on RanDS, the mean with the RNN goes from 0.795 to 0.832 and the mean with the LSTM, from 0.777 to 0.817, with a significant difference. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos

### 3. Does the result hold outside the collection?
- CNN+RNN | Does it work on files from other groups? | Less. On RanDS, it detects 87% of the ransomware and flags 28% of the legitimate programs. | os-modelos-funcionam-em-dados-de-outros-grupos
- CNN+RNN | Does training on many more files solve it? | It improves: on MarauderMap + Goodware, it goes from 0.773 to 0.875, over 3 splits. | o-que-muda-com-mais-dados-no-treino
- CNN+RNN | Does it separate ransomware from other malware? | Poorly. It flags 73% of other malware and 87% of ransomware. | os-modelos-acusam-tambem-outros-tipos-de-malware
- CNN+RNN | Can false alarms be reduced by changing the threshold? | Yes, but at a high price: on RanDS, from 28% to 10% false alarms, with detection falling from 87% to 60%. | da-para-reduzir-o-alarme-falso-so-mudando-o-limiar
- CONV_LSTM | How many training files are enough? | The largest gain comes early. On the other sources, it scores 0.681 with a thousand files, 0.849 with 5 thousand and 0.855 with 34 thousand. | quantos-dados-bastam
- CONV_LSTM | What if it also trains on other malware? | It separates them within RanDS, but on MarauderMap ransomware detection falls from 76% to 57%. | da-para-separar-ransomware-de-outro-malware-se-o-modelo-aprender-o-que-e-outro-m
- CONV_LSTM | What about many more ransomware families? | On RanDS, detection falls from 96% to 88% when the family is left out of training. | familias-nunca-vistas-com-muito-mais-familias
- CONV_LSTM | Trained on the past, does it work in the future? | For known families, yes (94% detected). For new ones, poorly: 41%. | um-modelo-treinado-no-passado-funciona-no-futuro
