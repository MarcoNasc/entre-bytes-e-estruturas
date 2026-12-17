---
titulo_aba: results in brief
frase: how the start of the file was represented mattered more than the choice of model; and the hardest tests show that part of what the models learn is where the files came from, not what makes a program ransomware.
aviso: This is the short version in English: the four questions, the answers and the main numbers. The <a href="../completo.html">full version</a> covers all 50 analyses, the statistical tests and the caveats of each result. The original title is <i lang="pt-BR">Entre bytes e estruturas: uma investigação experimental sobre representações para detecção estática de ransomwares</i>.
previa:
  - fila | Sequence | The first 1,024 bytes of two real programs, in the order they appear. This is how a network made for sequences receives the file.
  - imagem | Image | The same bytes in 32 rows of 32, with one color for each value. This is how a network made for images receives the file.
  - alinhado | Aligned | Only their position changes: now each header field, in blue, lands in the same place in both programs.
  - campos | Fields | Already interpreted: values with a meaning instead of loose bytes. Here are four of the 41.
previa_campos: linker entry_point size_of_image dll_characteristics
previa_link: See the full journey →
destaques:
  - 0.941 | for the RNN on the same collection, after changing only how the bytes were fed to it
  - 0.986 | for a Random Forest on 41 fields parsed from the header, in the same test
  - 0.641 | for the same Random Forest when the origin of the legitimate programs is left out of training
  - 17% | of ransomware the GRU still detects after editing fields that Windows ignores
---

## What was done

The work tries to tell ransomware from legitimate programs by looking only at the **first 1,024 bytes** of Windows
executables (PE files), without running them. It started as a question about one model, a recurrent neural network (RNN),
and became an investigation of **representation**: the same information, the start of the file, given in different forms
to several algorithms and evaluated in increasingly demanding tests. The main dataset has 1,849 files after removing
duplicates, with 20 train/test splits; the hardest tests use datasets from other research groups, with tens of thousands of
files.

The main metric is **balanced accuracy**: the mean of the fraction of ransomware detected and the fraction of legitimate
programs recognized. 0.5 is what a coin flip would get, and 1.0 is getting everything right.

**See each model in action:** how it reads a file, how it did in each test and the experiments made with it.

{{modelos}}

## 1. Does the RNN work, and why?

The first version of the RNN was close to chance: **0.634** balanced accuracy. Two changes to its input brought it to
**0.941**: each byte became a learned vector (an *embedding*) instead of a number between 0 and 1, and the bytes were read
in blocks of 16.

{{figura:pipeline}}

With the same bytes, the RNN performs on par with the other models; among the RNN, GRU and Random Forest, no difference is
significant:

{{grafico:modelos_bytes}}

The jump did not come from a new architecture but from the way the bytes were fed to the network. That result led to the
rest of the work. [Sections 2 to 4 of the full version →](../completo.html#parte-i)

## 2. What matters more: the model or the representation?

The same information reached the models in five forms: raw bytes, bytes as an image, aligned bytes, 41 fields parsed from
the header (versions, sizes, dates, permissions) and those fields as a sequence. **The representation mattered more than
the model.** With the same bytes, switching models changes about 1 point; with the same Random Forest, switching from bytes
to fields gains 3.5 points on the same collection, and the gap grows in the harder tests:

{{grafico:representacao}}

**Why do the fields win?** In the raw bytes, the same field lands at different positions from one file to another, because
the PE header does not always start at the same place. For a decision tree, which treats each position as a column, these
are different pieces of information. Aligning the bytes at the PE signature puts each field always at the same position:

{{figura:alinhamento}}

{{explore:viagem}}

- **Aligned, the bytes come close to the fields with a Random Forest:** the gap drops from 3.5 to 1.1 points on the same
  collection and from 16.9 to 3.3 on RanDS, a dataset from another group.
- **Recurrent networks gain little from alignment.** What they lack is receiving the values already decoded: with the 41
  fields, a simple network (MLP) matches the Random Forest in most tests.
- **The CNN's advantage does not come from the image.** The group's CNN, which treats the bytes as a 32 × 32 image, has the
  highest means among the networks, but the same CNN in one dimension performs the same. What helps is the convolution,
  which tolerates the shifting of the fields.

[Sections 5 to 9 of the full version →](../completo.html#parte-ii)

## 3. Does the result hold outside the collection?

**Only in part.** In the easiest test, the ransomware families in the test set also appear in training. Tested without any
adjustment on files collected by other groups (RanDS, and MarauderMap with the Goodware Dataset, called "other sources"),
all models lose performance:

{{grafico:externos}}

{{explore:regua}}

The Random Forest on fields is among the best (0.832 on RanDS and 0.866 on the other sources), but the hardest test
reveals a problem shared by all: **the models also learn the origin of the legitimate programs.** When the toolchain that
compiled the legitimate programs in the test is left out of training, the Random Forest on fields drops from **0.962 to
0.641**, and the models on bytes come close to chance. Within one collection, ransomware and legitimate programs tend to
come from different tools and periods, and the model takes advantage of that.

More training data helps, but what matters most is **variety**: with 500 legitimate programs in training, going from 1 to 8
origins takes the Random Forest on fields from 0.572 to 0.878; with 8 origins, going from 500 to 4,000 programs does not
improve it.

[Sections 10 to 14 of the full version →](../completo.html#parte-iii)

## 4. What are the limits?

Several header fields are ignored by Windows, such as the compilation date and the section names. Copying these fields from
legitimate programs into the ransomware fools the models; in the worst case, the GRU goes from 94% to 17% detection:

{{grafico:adulteracao}}

{{explore:ataque}}

- **There is a cheap defense, but it is not enough.** Blanking the editable fields of every input cancels this attack, but an
  attacker who knows the defense edits other bytes and brings the Random Forest on fields down to 69% detection.
- **With few false alarms allowed, the networks lose a lot.** At a 1% false alarm rate, the RNN detects about half of the
  ransomware, and the Random Forest on fields barely loses anything. With ransomware being rare, no model would be usable at
  the default threshold.

{{explore:antivirus}}

[Sections 15 to 18 of the full version →](../completo.html#parte-iv)

## Takeaways

- **How the data reaches the model matters more than which model receives it.** A fixed position and decoded values
  explain most of the difference between the representations.
- **Testing on the same collection overestimates the models.** New families, datasets from other groups and new origins of
  legitimate programs say more about real-world use.
- **The diversity of the sources of legitimate programs in training** matters more than the size of the training set.

{{explore:jogo}}

[Read the full version →](../completo.html)
