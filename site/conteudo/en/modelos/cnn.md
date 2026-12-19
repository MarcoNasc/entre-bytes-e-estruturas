---
titulo: CNN
subtitulo: Turns the bytes into an image and passes filters over it that look for local patterns.
modelos: XCEPTION, CNN_PEQUENA, CNN_1D
leitura: CNN_PEQUENA
ataque: XCEPTION
etapas:
  - the image | The color of each byte | Each byte becomes a colored dot, according to its value. The 1,024 bytes form 32 rows of 32. The stretches of a single color, at the end, are zeros.
  - the first filters | 16 filters, 16 maps | A filter is a small 3 × 3 window that travels over the image and lights up where it finds the pattern it learned. There are 16, and each makes its own map.
  - the first reduction | Another 16 filters, at half the size | More filters read the previous maps, and only the strongest value of each 2 × 2 square remains. A slightly shifted pattern now gives the same signal.
  - the second reduction | 32 maps of 8 × 8 | The same, once more. Each dot now summarizes a larger area of the file.
  - the last layer | 64 maps of 8 × 8 | Each dot in these maps sees a window of 24 × 24 bytes around it.
  - the vote | The decision | Each square is the vote of one position, for ransomware (red) or legitimate program (green), and the decision is the mean of the 64. Tap one of them to see its value.
---

## leitura: How the network reads a file

The CNN does not read in order. The same 1,024 bytes become a **32 × 32 image**, and the network passes small **filters** over it, which light
up where they find a pattern. Because the same filter travels over the whole image, the network tolerates a field appearing a little earlier
or later.

{{leitura}}

This is not a drawing: these are the maps of the saved **small CNN**, with the same two real files as on the other pages. It has five layers
and fits on the screen; the research group's CNN works with the same image but has 600 times more parameters. These are two files and one run:
they show **how** the network reads, not how often it is right.

## desempenho: How they do

There are three networks. The **group's CNN** (*Xception ColSeq*) was rebuilt from the paper published on this dataset. The **small** one uses
the same image, with five layers. The **small 1D** has the same size but reads the bytes in a line, without building the image.
The small one was trained in two analyses, so its means vary slightly between them.

There are five tests, the same for all models, and the first is the easiest. Each light dot is one train-and-test run; the larger dot is the
mean. The metric is **balanced accuracy**: 0.5 is a coin flip and 1.0 is getting everything right.

{{desempenho}}

## ataque: Under attack

The author of a ransomware can edit parts of the header that Windows ignores. Of every 100 ransomware samples that reach the group's CNN, how
many does it still detect?

{{ataque}}

This test uses only 3 splits, versus 20 on the pages of the other models, which is why the table shows slightly different numbers for them.
The edits were made only in memory, and nobody checked whether the edited ransomware still works. [The numbers in the full version →](../../completo.html#mais-dados-no-treino-protegem-contra-o-ataque)

## experimentos: The experiments with them

Each item gives the question, the answer for these networks and the way to the data in the full version.

### 2. What matters more: the model or the representation?
- XCEPTION | Does it beat the recurrent networks? | On average, yes: 0.967 on the same collection, versus 0.946 for the GRU and 0.941 for the RNN. The difference is significant only in AUC. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- XCEPTION | Does the paper's result reproduce? | Yes. With the duplicates in the dataset, accuracy is 98.10%, versus 98.20% in the paper. Without the duplicates, 97.71%. | cnn-comparacoes-estatisticas-e-reproducao-do-artigo
- XCEPTION, CNN_PEQUENA | Does the advantage come from the size of the network? | Hardly. The small one scores 0.960 on the same collection, versus 0.967. The group's stands out only on 2024: 0.904 versus 0.869. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- CNN_PEQUENA, CNN_1D | Does the advantage come from the image? | No. Reading the bytes in a line, the 1D ties with the one that uses the image on the same collection and is 4.9 points ahead on RanDS. | a-vantagem-da-cnn-vem-da-imagem
- CNN_PEQUENA, CNN_1D | Does aligning the bytes at the PE header help? | Little: on RanDS, 2.9 points with the image and nothing for the 1D. For the Random Forest, it is 13.5. The filter already tolerates the shift. | a-vantagem-da-cnn-vem-da-imagem
- XCEPTION | And in the group's CNN, does aligning help? | A little: on RanDS, it goes from 0.770 to 0.824, with a significant difference, and on the same collection it reaches 0.980. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos
- CNN_PEQUENA, CNN_1D | Do they depend on neighboring bytes staying together? | Yes. With the positions shuffled, the one that uses the image loses 10.3 points on RanDS and the 1D, 15.4; the Random Forest does not change. | a-vantagem-da-cnn-vem-da-imagem
- XCEPTION | Does combining it with the Random Forest on fields help? | No. On RanDS, the mean of the two scores 0.799, and the Random Forest alone, 0.832. | juntar-o-random-forest-com-campos-e-a-cnn-ajuda

### 3. Does the result hold outside the collection?
- XCEPTION, CNN_PEQUENA | Do they recognize families they have never seen? | In part, with means above the recurrent networks: 0.909 for the group's and 0.906 for the small one, versus 0.864 for the GRU. No difference tested is significant. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- CNN_PEQUENA, CNN_1D | With unseen families, does the image help? | No. The 1D scores 0.921 and the one that uses the image, 0.908 in this analysis, without a significant difference. | as-conclusoes-valem-com-familias-nunca-vistas
- XCEPTION, CNN_PEQUENA | Do they work on files from other groups? | Less. On RanDS, the group's detects 83% of the ransomware and flags 29% of the legitimate programs; the small one, 80% and 32%. | os-modelos-funcionam-em-dados-de-outros-grupos
- XCEPTION, CNN_PEQUENA | Does training on many more files solve it? | It improves on MarauderMap + Goodware: the group's goes from 0.795 to 0.872 and the small one from 0.807 to 0.840. On 2024, the small one gets worse. This is over 3 splits. | o-que-muda-com-mais-dados-no-treino
- XCEPTION, CNN_PEQUENA | How many training files are enough? | The largest gain comes early. On the other sources, the group's scores 0.810 with a thousand files and 0.872 with 34 thousand. | quantos-dados-bastam
- XCEPTION, CNN_PEQUENA | Do they separate ransomware from other malware? | Poorly. The group's flags 74% of other malware and 83% of ransomware; the small one, 71% and 80%. | os-modelos-acusam-tambem-outros-tipos-de-malware
- CNN_PEQUENA | What if it also trains on other malware? | It separates them within RanDS, but on MarauderMap ransomware detection falls from 75% to 54%. | da-para-separar-ransomware-de-outro-malware-se-o-modelo-aprender-o-que-e-outro-m
- XCEPTION | Can false alarms be reduced by changing the threshold? | Yes, but at a high price: on RanDS, going from 29% to 10% false alarms takes detection from 83% down to 56%. | da-para-reduzir-o-alarme-falso-so-mudando-o-limiar
- CNN_PEQUENA | Trained on the past, does it work in the future? | For known families, yes (91% detected). For new ones, poorly: 32%. | um-modelo-treinado-no-passado-funciona-no-futuro
- XCEPTION | Does more data fix the weak spot in 64-bit files? | Little outside the collection: on MarauderMap, detection in 64 bits goes from 52% to 57%. | o-ponto-fraco-em-64-bits-foi-corrigido
- XCEPTION, CNN_PEQUENA | Do they recognize the ransomware or the origin of the legitimate programs? | The origin as well. When the origin of the legitimate programs in the test is left out of training, the group's CNN drops from 0.914 to 0.557 and the small one, from 0.903 to 0.603. The group's CNN then flags 85% of the legitimate programs from a new origin. Analysis done after the thesis. | as-cnns-tambem-dependem-da-origem
- CNN_PEQUENA | And with more origins in training? | On RanDS, the drop is small: from 0.913 to 0.872, without a significant difference. Analysis done after the thesis. | as-cnns-tambem-dependem-da-origem

### 4. What are the limits?
- XCEPTION | Does editing the header fool the network? | Yes. With 20 attempts per file, detection falls from 92% to 59%, over 3 splits. | mais-dados-no-treino-protegem-contra-o-ataque
- XCEPTION | Does training on more data protect against the attack? | No. It then detects 98% with no attack, but only 56% of the attacked samples. | mais-dados-no-treino-protegem-contra-o-ataque
- XCEPTION | What if ransomware is rare? | With 1 ransomware sample per thousand RanDS programs, there would be 350 false alarms for each detection. | ransomware-raro
