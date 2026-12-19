---
titulo: Transformer and variations
subtitulo: Instead of passing a memory along, each block consults all the others.
modelos: TRANSFORMER, BILSTM, BIGRU, IRNN
---

## funciona: How it works

The **Transformer** receives the same 64 blocks of 16 bytes as the RNN but keeps no memory. It looks at all the blocks at once, and each one
**consults the others** to decide which to pay attention to. The decision comes from the mean of the 64 results.

{{funciona}}

The other three are variations of the recurrent networks:

- **BiLSTM and BiGRU** read the file in both directions, from start to end and from end to start, and combine the two readings.
- **IRNN** is a simple RNN that starts training by copying its own memory from one block to the next, so as not to forget so soon.

## desempenho: How they do

There are five tests, the same for all models, and the first is the easiest. Each light dot is one train-and-test run; the larger dot is the
mean. The metric is **balanced accuracy**: 0.5 is a coin flip and 1.0 is getting everything right.

{{desempenho}}

## experimentos: The experiments with them

Each item gives the question, the answer for this model and the way to the data in the full version.

### 1. Does the RNN work, and why?
- TRANSFORMER | Does it beat the recurrent networks? | No. On the same collection it scores 0.929, below the RNN (0.941) and the GRU (0.944). | outras-arquiteturas-bilstm-bigru-irnn-e-transformer
- BIGRU | Does reading the file in both directions help? | No. It ties with the GRU: 0.944 on the same collection. | outras-arquiteturas-bilstm-bigru-irnn-e-transformer
- BILSTM | Does reading the file in both directions help? | Hardly at all: 0.940 on the same collection, versus 0.938 for the LSTM. | outras-arquiteturas-bilstm-bigru-irnn-e-transformer
- IRNN | Does starting by copying the memory help? | No. It has the lowest mean among the seven networks: 0.895 on the same collection. | outras-arquiteturas-bilstm-bigru-irnn-e-transformer
- TRANSFORMER, IRNN | And with tuned parameters? | The means rise, but neither significantly beats the network it was compared with. | outras-arquiteturas-bilstm-bigru-irnn-e-transformer

### 2. What matters more: the model or the representation?
- BILSTM, BIGRU | Does aligning the bytes at the PE header help? | Little. It is significant only on MarauderMap + Goodware: the BiLSTM goes from 0.715 to 0.773 and the BiGRU, from 0.706 to 0.745. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos
- TRANSFORMER, IRNN | And in the Transformer and the IRNN? | No difference is significant. On MarauderMap + Goodware, the Transformer drops from 0.728 to 0.691. Analysis done after the thesis. | o-alinhamento-ajuda-os-outros-modelos

### 3. Does the result hold outside the collection?
- TRANSFORMER, BILSTM, BIGRU, IRNN | Do they recognize families they have never seen? | In part. The Transformer and the BiGRU drop to 0.830, the BiLSTM to 0.826 and the IRNN to 0.775. The GRU scores 0.864. | outras-arquiteturas-bilstm-bigru-irnn-e-transformer
