# Between bytes and structures: an experimental investigation of representations for static ransomware detection

[🇧🇷 Português](README.md) · 🇬🇧 English

Code, results and decision log of my undergraduate thesis in Computer Science at the Federal University of Pará (UFPA),
Brazil, advised by Prof. Claudomiro de Souza de Sales Júnior. The original title is *Entre bytes e estruturas: uma
investigação experimental sobre representações para detecção estática de ransomwares*.

Can you tell whether a program is ransomware **without running it**, looking only at the first 1,024 bytes of the file?

> 📖 **To read the results without code:** the [short version in English](https://marconasc.github.io/entre-bytes-e-estruturas/en/)
> covers the four questions of the work and their answers in a few minutes of reading. The
> [full version](https://marconasc.github.io/entre-bytes-e-estruturas/completo.html), in Portuguese, organizes all 50
> analyses around those questions.

## Scope

The work started as a study of recurrent neural networks: the idea was to read the first 1,024 bytes of Windows
executables (PE format) as a sequence and check whether an RNN, an LSTM or a GRU can separate ransomware from legitimate
programs. The first version of the RNN was close to chance (0.634 balanced accuracy). What brought it to 0.941 were choices
about how to feed the bytes to the network: representing each byte with an *embedding*, reading them in blocks of 16 and
deciding by the mean of the outputs of all steps.

![Path of a file through the recurrent network, with the size of the data after each step](docs/imagens/en/pipeline.png)

*Path of a file through the recurrent network. Below each step, the size of the data after it.*

Even so, neither the RNN nor the other networks outperformed a Random Forest trained on the same bytes. While
investigating why, the question shifted. What weighed most on the result was not the model but the way the header was
presented: as raw bytes, as an image, as bytes aligned at the PE signature or as parsed fields. The work then compared these
representations across several algorithms (recurrent networks, convolutional networks, a Transformer, trees, *boosting*,
nearest neighbors and tabular foundation models) and measured how much of the performance holds outside laboratory
conditions: with ransomware families and origins of legitimate programs not seen in training, with data from other
research groups and with a tampered header.

| Representation | What the model receives |
|---|---|
| Raw bytes | the 1,024 bytes as they are in the file, one after the other |
| Bytes as an image | the same bytes laid out as 32 × 32 pixels |
| Aligned bytes | the bytes shifted so that the PE header always starts at the same position |
| Parsed fields | 41 values read from the header: versions, sizes, dates, permissions |
| Fields as a sequence | the same 41 fields, one per step of a recurrent network |

The whole analysis is **static**: no file was executed, and the order of the bytes is their position in the file, not the
passage of time.

**Short answer:** yes, with caveats. On the same collection, the models exceed 94% balanced accuracy, and the way the
header is represented matters more than the architecture. But performance drops considerably on data from other sources,
part of what the models learn is where the programs came from, and editing the header fools the models.

*Python · PyTorch · scikit-learn*

## What I found

*Balanced accuracy is the mean of the fraction of ransomware detected and the fraction of legitimate programs recognized:
0.5 is chance and 1.0 is getting everything right. The figures are the ones on the
[results page](https://marconasc.github.io/entre-bytes-e-estruturas/en/), where you can hover to see each number.*

### 1. Can it be detected from the header alone?

Yes. The RNN reaches 0.941 balanced accuracy, with no significant difference from the GRU (0.944) or the Random Forest
(0.951). The best result came from a Random Forest that receives 41 fields parsed from the header instead of the raw bytes:
**0.986**. Looking at the whole file (entropy, imported DLLs, instructions) added nothing.

### 2. What matters more: the model or the representation?

The representation. With the same algorithm, switching from raw bytes to fields gained more than switching algorithms
with the same bytes. A series of tests showed where this advantage comes from:

- **Much of it is position.** The PE header does not always start at the same byte, so the same field lands at different
  positions from one file to another. Aligning the bytes at the PE signature closes most of the gap to the fields for
  tree models. The gain comes from aligning, not from the bytes the alignment discards.
- **The networks need decoded values.** Alignment helps the recurrent networks little, but a simple network (MLP) on the
  fields matches the Random Forest in most tests.
- **Order does not matter.** An RNN that reads the fields one per step does not beat the MLP, and shuffling the order of
  the fields does not change the result.
- **Neither does the image.** The advantage of the CNN that treats the bytes as an image does not come from the image: the
  same network in one dimension performs the same. What helps is the convolution, which tolerates the shifting of the
  fields.

![Position of the same field in two files, before and after alignment](docs/imagens/en/alinhamento.png)

*The red mark is the same field in two files. In the raw bytes, it lands at position 168 in one and 280 in the other;
after alignment, at 552 in both.*

### 3. Is the result reliable?

In part. There were 308 duplicate samples, which leaked from training into the test set and were removed. And about 60% of
the legitimate programs in the dataset are Windows components: faced with programs from other origins, the models raise
many false alarms. With ransomware families that did not appear in training, all models lose performance.

The hardest test also leaves the origin of the legitimate programs out of training, approximated by the toolchain that
compiled them. In it, the Random Forest on fields drops from 0.962 to 0.641, and the models on bytes come close to chance:
part of what the models learn is the toolchain's fingerprint, not what makes a program ransomware. On a dataset with many
more origins of legitimate programs, the drop is smaller and not significant, and the variety of origins in training
matters more than the number of files.

![Accuracy on the same collection, with unseen families and on the 2024 dataset](docs/imagens/en/comparacao_protocolos.png)

*Each light dot is one run; the solid dot and the bar are the mean and the standard deviation.*

### 4. Does it work on data from other groups?

Worse. On three datasets from other authors, all models lose performance. The Random Forest on fields is among the best,
with 0.83 and 0.87. The models also flag other types of malware and do not separate them from ransomware: they describe
"suspicious executable" better than "ransomware".

![Accuracy on data from other groups](docs/imagens/en/testes_externos.png)

### 5. Does more data solve it?

It helps, but does not solve it. Also training on RanDS takes the RNN from 0.65 to 0.84 on sources outside training. New
families remain much harder.

![Effect of training with more data](docs/imagens/en/treino_ampliado.png)

*In gray, training on the original dataset only; in orange, with RanDS as well.*

The gain from adding files shrinks quickly: from 15 thousand to 34 thousand files, it is at most 4 points on sources outside
training.

![Accuracy as a function of training size](docs/imagens/en/curva_aprendizado.png)

### 6. Can the model be fooled?

Yes. Windows ignores several header fields; by copying them from a legitimate program, the GRU's detection drops from 94%
to 17%. Blanking these fields in the input cancels the attack at almost no cost, but not an attacker who knows about this
defense: by copying versions and sizes, the detection of the defended Random Forest on fields drops to 69%. Training with
more data does not protect against it.

![Detection before and after the header attack](docs/imagens/en/adulteracao.png)

## Where to find more

| What | Where |
|---|---|
| The four questions and their answers, in a few minutes | [short version in English](https://marconasc.github.io/entre-bytes-e-estruturas/en/) ([`docs/en/index.html`](docs/en/index.html)) |
| All analyses, organized by the four questions, with tables and charts, no code (Portuguese) | [full version](https://marconasc.github.io/entre-bytes-e-estruturas/completo.html) ([`docs/completo.html`](docs/completo.html)) |
| Code, how to run it, index of the analyses and order of execution (Portuguese) | [experimento/](experimento/README.md) |
| Metrics per split and per run, configurations and logs of each execution | [experimento/results/](experimento/results/README.md) |

The thesis is the concise, formal version of the work; this repository keeps the full path, with the analyses that did not
fit in it. The code comments and the documentation inside `experimento/` are in Portuguese.

**Record.** The [results notebook](experimento/analises/resultados_TCC_ransomwares.ipynb) contains the code that produces
each table and figure on the pages, and [DECISOES.md](experimento/DECISOES.md) records the decisions and the 50 analyses in
the order they were made (both in Portuguese). They are there to check where a number comes from; to read the results, the
pages above are clearer. The notebook is saved already executed, with all outputs. To run it again, you first need to
recreate the per-file predictions (`previsoes.csv`), which were not published because of their size; see
[experimento/results/README.md](experimento/results/README.md#o-que-não-está-aqui).

## How to run

```bash
cd experimento
pip install -r requirements.txt
python main.py
```

The command trains the recurrent networks and the baseline models from the CSV included in the repository. The analyses
with data from other groups require downloading those datasets (see [experimento/data/README.md](experimento/data/README.md)).
The exact versions of the libraries and the GPU used are in `experimento/ambiente/`.

> **Warning.** The original datasets contain live ransomware and other malware. **No executable is distributed here**, only
> the first bytes of each file, as numbers. If you download the datasets, do not extract the files outside an isolated
> environment.

## Data

- *Ransomware PE Header Feature Dataset* — Moreira, Moreira and Sales Jr. (2023),
  [10.17632/p3v94dft2y.1](https://doi.org/10.17632/p3v94dft2y.1), CC BY 4.0. The CSV is in `experimento/data/raw/`.
- *Ransomware Combined Structural Feature Dataset* — same group (2024),
  [10.17632/yzhcvn7sj5.3](https://doi.org/10.17632/yzhcvn7sj5.3), CC BY 4.0.
- RanDS, [MarauderMap](https://github.com/THU-WingTecher/MarauderMap) and
  [Goodware Dataset](https://data.mendeley.com/datasets/cv3v9szdn7/3), used for external validation and extended training.

## How to cite

> NASCIMENTO JÚNIOR, Marco Aurélio Lima do. **Entre bytes e estruturas**: uma investigação experimental sobre representações
> para detecção estática de ransomwares. 2026. Trabalho de Conclusão de Curso (Bacharelado em Ciência da Computação) –
> Universidade Federal do Pará, Belém, 2026.

The [CITATION.cff](CITATION.cff) file has the same data, and GitHub shows a ready-made citation under "Cite this repository".

## License

The code is under the [MIT](LICENSE) license. The texts, figures and pages (the `docs/` folder) are under the
[Creative Commons Attribution 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/) license: they can be copied
and adapted for any purpose, as long as the work is cited. The data follow their authors' licenses.

**Author:** Marco Aurélio Lima do Nascimento Jr.
