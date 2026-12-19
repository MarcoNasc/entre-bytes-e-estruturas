---
titulo_aba: full results
aviso: This is the full version, with the 50 analyses, the statistical tests and the caveats of each result. The <a href="index.html">short version</a> has only the four questions, the answers and the main numbers.
sumario: yes
---

## How the question changed

The work began with a question about one model: **to what extent does a conventional recurrent neural network (RNN) tell
ransomware from legitimate programs using the first 1,024 bytes of PE files, and how does it compare with traditional
classifiers?**

The first version of the RNN was close to chance (0.634 balanced accuracy). What took it to 0.941 was not a new architecture
but the way the bytes were fed to it: each byte became a learned vector (an *embedding*) instead of a number between 0 and 1,
and the bytes were read in blocks of 16. That result changed the direction of the work. The question became **how much of the
performance depends on the model and how much depends on how the data is represented**, and the experiment turned into an
investigation of representations: the same information, the start of the file, given in different forms to several algorithms
and evaluated in increasingly demanding tests.

| Representation | What the model receives | Models tested |
|---|---|---|
| Raw bytes | the 1,024 bytes as they are in the file, one after another | RNN, LSTM, GRU, Random Forest, boosting, nearest neighbors, Transformer |
| Bytes as an image | the same bytes arranged in 32 × 32 pixels | Group's CNN (Xception) and a small CNN |
| Aligned bytes | the bytes shifted so that the PE header always starts at the same position | Random Forest, XGBoost, RNN, GRU, CNN |
| Parsed fields | 41 values read from the header: versions, sizes, dates, permissions | Random Forest, boosting, nearest neighbors, MLP, TabPFN, TabICL |
| Fields as a sequence | the same 41 fields, one per step of a recurrent network | RNN and GRU |

## The study in four questions

Over the course of the work, 50 analyses were carried out. Here they are grouped by the four questions they answer:

| Part | Question | Short answer | Sections |
|---|---|---|---|
| I | Does the RNN work, and why? | It works once the way the bytes are fed to it changes (from 0.634 to 0.941), but it does not stand out from the models that receive the same bytes. | 2 to 4 |
| II | What matters more: the model or the representation? | The representation. With 41 header fields, the Random Forest reaches 0.986. The advantage comes mostly from the fixed position of the fields and from values that are already decoded. | 5 to 9 |
| III | Does the result hold outside the collection? | Only in part. All models lose performance on new data, and part of what they learn is the origin of the legitimate programs. | 10 to 14 |
| IV | What are the limits? | Editing the header fools the models, and, with few false alarms allowed, the networks lose a lot. | 15 to 18 |

## Summary of the results

**Part I. Does the RNN work, and why?**

1. **The RNN works but does not stand out.** It reaches 0.941 balanced accuracy in the same-collection test, with no
   significant difference from the GRU (0.944) and the Random Forest (0.951) that receive the same bytes (section 2).
2. **What made the RNN work was the representation.** Byte *embedding* and blocks of 16 bytes improve the result
   significantly, and the gain from the *embedding* does not come from having more parameters (section 3).

**Part II. What matters more: the model or the representation?**

3. **Parsed fields beat raw bytes.** The same Random Forest, with 41 header fields, reaches 0.986 in the same-collection
   test and 0.944 on 2024. Changing the representation paid off more than changing the algorithm (section 5).
4. **A good part of that advantage is position.** In the raw bytes, the same field moves from one file to another. Aligning
   the bytes at the PE signature closes most of the gap to the fields for the trees but helps the recurrent networks little
   (section 6). In analyses done after the thesis, the large gain repeated in every model that treats each byte as a column,
   including TabPFN and TabICL, and was small in all the other networks (section 9).
5. **The networks' disadvantage came from the input.** A simple network (MLP) on the fields matches the Random Forest in most
   of the tests (section 7). With the same raw bytes, the MLP is at the level of the GRU (section 9). Reading the fields as a sequence, with an RNN, adds nothing: the order of the fields does not
   matter (section 9).
6. **The CNN's advantage does not come from the image.** The same CNN in one dimension performs the same as in two; what helps
   it is the convolution, which tolerates the shifting of the fields (section 8).
7. **The header is enough.** Features of the whole file (entropy, imported DLLs, opcodes) do not beat the header fields
   (section 9).

**Part III. Does the result hold outside the collection?**

8. **The same-collection test is optimistic.** With unseen families and on the 2024 dataset, all models lose performance
   (section 10). The directions of the conclusions about representation hold with new families, but almost without
   statistical significance (section 14).
9. **On data from other groups, all of them lose performance.** The Random Forest on fields is among the best: 0.832 on RanDS
   and 0.866 on MarauderMap with the Goodware Dataset. The models also flag other types of malware (section 11).
10. **More data helps but does not solve everything.** Training on RanDS as well takes the RNN from 0.65 to 0.84 on sources
    that were not in training. Unseen families remain much harder, and the gain from adding files shrinks quickly (section 12).
11. **The models also learn the origin of the legitimate programs.** When the tool that compiled the legitimate programs in
    the test is left out of training too, the Random Forest on fields drops from 0.962 to 0.641 and the models on bytes end up
    close to chance. With more origins in training (RanDS), the drop is smaller, and variety of origins is worth more than
    number of files (section 13). The CNNs drop too (section 13).

**Part IV. What are the limits?**

12. **The models can be fooled by editing the header.** In the worst attack tested, the GRU goes from 94% to 17% detection.
    Blanking the editable fields cancels this attack, but an attacker who knows the defense takes the Random Forest on fields
    to 69% (section 15). Aligning the bytes makes the trees more resistant to this attack, but not the GRU (section 17).
13. **With few false alarms allowed, the networks lose a lot.** With the requirement of a 1% false alarm rate, the RNN detects
    about half of the ransomware, and the Random Forest on fields loses almost nothing. With ransomware being rare, no model
    would be usable at the default threshold (section 16).

**In one sentence:** on this data, how the start of the file was represented mattered more than the choice between RNN, GRU,
CNN and Random Forest; and the hardest tests show that part of what the models learn is the origin of the files, not what makes
a program ransomware.

*The tables and figures on this page come from the metrics and predictions saved by the experiment; nothing is trained again
here.*

## How to read this page

**How it is organized.** After the data and the protocol (section 1), the page follows the four questions in the table above,
one per part. Each part opens with the question and the answer, continues with the main sections and ends with **other
analyses**: checks that confirm or detail the result without changing the conclusion. Those analyses are collapsed; just click
the title to open one.

Each main section starts with the question, the reason for asking it and a **short answer**. Then come the tables and figures
and, at the end, what the result means.

**Metrics**
- **Balanced accuracy:** the mean of the fraction of ransomware detected and the fraction of legitimate programs recognized as
  legitimate. 0.5 is what a coin flip would get, and 1.0 is getting everything right. It is used because the two classes have
  different sizes.
- **AUC:** the probability that the model gives a higher score to a random ransomware sample than to a random legitimate
  program. It does not depend on the decision threshold: it measures whether the model ranks the files well.
- **Detection** (*recall*): the fraction of ransomware flagged. **False alarm** (false positive): the fraction of legitimate
  programs flagged by mistake.
- **Points:** differences are given in percentage points. From 0.941 to 0.951 is 1.0 point.

**Tests, from the easiest to the hardest**
- **Same collection:** 15% of the dataset set aside for testing; the ransomware families in the test also appear in training.
- **Unseen families:** whole families are left out of training.
- **2024 dataset:** another dataset from the same research group, with 15 new families.
- **RanDS** and **MarauderMap + Goodware** (also called "other sources"): files collected by other authors.

**Statistics**
- **p (Holm):** the p-value, adjusted for the number of comparisons made at the same time. Below 0.05, the difference is called
  **significant**: it is larger than expected from the variation between the data splits alone. In the tables, it appears in
  bold; in the interval charts, in blue.
- **Green background:** in the performance tables, it marks the best value in each column (the highest; or the lowest, when the
  column measures error, such as false alarms). In "before → after", the after is what counts.

**Charts**

Most of the results appear as a chart, with the table of exact numbers collapsed right below it ("Show the table with the
numbers"). Hover over or tap a point or a cell to see the exact number. There are three types:
- **Intervals:** each row is a comparison. The dot is the difference and the bar is the 95% CI; the vertical line marks zero.
  **Solid blue dot** = significant difference; **hollow gray** = not significant. A bar that crosses zero means that the data
  does not point to a winner.
- **Heat map:** the color of each cell shows the accuracy; the stronger the blue, the higher. The scale applies only to that
  figure. In bold, the best in each column.
- **Dumbbells:** the arrow goes from the result before (gray) to the result after (orange); the legend of each figure says what
  changed.
- **95% CI:** the range of plausible values for the difference. If it includes zero, the data does not allow us to say which
  model is better.
- **"No significant difference" does not mean "equal".** It only means that there is no evidence to point to a winner.
- Several analyses recorded the **prediction before running**; when that did not happen, the text says so.
- **Analyses done after the thesis.** Three subsections, marked as later, were done in December 2026, after the thesis text was
  closed and the other results were known, to complete the model and input combinations that were missing. The comparisons and
  predictions were fixed before running, but they are not in the thesis.

## 1. Data and protocol

**What is analyzed.** PE is the format of Windows executable programs (`.exe`, `.dll`). The start of the file holds the DOS
header, the `PE` signature and the headers that tell Windows how to load the program: which processor it was compiled for, with
which tool, what permissions it asks for and where its parts (sections) are. This work looks only at the first 1,024 bytes,
without running the program: it is a **static analysis**.

| Item | What was done |
|---|---|
| Dataset | *Ransomware PE Header Feature Dataset*: 2,157 files, 25 ransomware families |
| Cleaning | Removal of 308 repeated headers (301 of them ransomware). This leaves **1,849**: 1,127 goodware and 722 ransomware |
| Input | The first 1,024 bytes, with an 8-dimensional *embedding* and blocks of 16 bytes (64 steps) |
| Split | 70% training, 15% validation, 15% test, stratified and repeated with **20 different random draws** |
| Baselines | Logistic regression and Random Forest, with the same bytes and the same splits |
| Metrics | **Balanced accuracy** (mean of the hit rates in each class; 0.5 is chance) and AUC-ROC |
| Statistical tests | Paired t-test with the Nadeau and Bengio (2003) correction and Holm adjustment, at the 0.05 level |

If the copies were not removed, part of the test would consist of files already seen in training, and all metrics would be
inflated.

The models are evaluated in **three tests**, from the easiest to the most demanding:

1. **Same-collection test:** the 15% set aside. The families in the test also appear in training.
2. **Unseen families:** whole families are left out of training (cross-validation, 25 runs).
3. **2024 dataset:** 394 files from another dataset of the group, with 15 new families. Nothing was tuned on it.

**Why three tests.** A model can do well in the test by recognizing files similar to those in training, not because it has
learned something general. Each test removes from training a little more of what resembles the test. If the result falls a lot
from the first to the third, the first was overestimating the model. Part III adds even harder tests, with data from other
groups and with the origin of the legitimate programs left out of training.

<div id="part-i"></div>

# Part I. Does the RNN work, and why?

**The question.** It is the question the work started with: does a conventional RNN, reading the first 1,024 bytes, tell
ransomware from legitimate programs? And how does it compare with models that receive the same bytes?

**The answer.** It works but does not stand out. The first version was close to chance (0.634 balanced accuracy); with byte
*embedding* and reading in blocks of 16, it reached 0.941, on a par with the GRU (0.944) and the Random Forest on the same bytes
(0.951). The jump came from the way the bytes were fed to the network, not from a new architecture, and it was this result that
led to Parts II to IV.

**In this part:** the comparison (section 2) and what made the RNN work (section 3). Section 4 gathers the supporting analyses.

## 2. How does the RNN compare with the other models?

**Why this question.** It is the original question of the work. To know whether the RNN is good, it has to be compared with
models that receive exactly the same input, on the same splits: two more elaborate recurrent networks (LSTM and GRU, which have
mechanisms to keep information over more steps), a logistic regression (a simple linear model) and a Random Forest (an ensemble
of decision trees).

**Short answer:** it keeps up with them, in the same-collection test. Mean ± standard deviation over the 20 splits:

{{tabela:0}}

**Are the differences larger than the noise?** Balanced accuracy comparisons defined before the test:

{{tabela:1}}

None is significant, neither in this metric nor in AUC. This **does not prove that the models are equal**: there is just no
evidence to point to a winner. The strongest hint is the Random Forest's AUC, 2.0 points above the RNN (p = 0.056).

**In short.** With the same bytes, replacing the RNN with a GRU or a Random Forest changes the result by about 1 point, less
than it varies from one split to another. The RNN, once tuned, answers the original question: it works but does not stand out.

## 3. What made the RNN work?

**Why this question.** The first version of the RNN was close to chance: about 0.63 balanced accuracy. It read one byte per
step, as a number between 0 and 1, in a sequence of 1,024 steps. Several changes took it to 0.94. To find out which ones
mattered, the analysis starts from the final configuration and undoes **one decision at a time**: if undoing a decision brings
the result down, that decision was important.

**What each decision changes.**
- **_Embedding_:** each of the 256 possible values of a byte becomes a vector of 8 numbers learned in training. Read as a
  number, byte 65 looks like a "neighbor" of 66, which makes no sense for a code or a set of *flags*; with the *embedding*, the
  network learns what each value means.
- **Blocks of 16 bytes:** the network reads 16 bytes per step. The sequence goes from 1,024 to 64 steps, and the information
  from the start of the file does not need to cross a thousand steps to weigh in the decision.
- **Mean of the steps:** the decision uses the mean of the outputs of all steps, not just the last one.
- **Gradient clipping:** it limits the size of each weight update, so that training does not diverge.

**The final configuration.** The path of a file through the network, with the size of the data after each step:

{{figura:pipeline}}

The *embedding* replaces each byte with 8 numbers; the blocks put together 16 bytes per step (16 × 8 = 128 numbers); the
recurrent layer reads the 64 steps and returns 64 numbers per step; the mean summarizes the 64 steps in a single vector; and the
final layer gives the probability that the file is ransomware.

**Undoing one decision at a time** (balanced accuracy):

{{tabela:2}}

The *embedding*, the blocks and the mean of the steps improve the RNN significantly. The gain from clipping was not
demonstrated.

**In other words:** the RNN's jump did not come from a new architecture but from the way the bytes reach it. It was this result
that led the work to investigate how the data is represented, in Part II.

## 4. Other analyses for Part I

Supporting analyses for sections 2 and 3: they detail or confirm the result without changing the conclusion. Each one is
collapsed; click the title to open it.

:::detalhe

### Where the models get it wrong
Each panel shows the percentage of each actual class and, in parentheses, the mean number of files per split (169 goodware and
109 ransomware). The diagonal holds the correct answers. The Random Forest on fields is explained in section 5.

{{grafico:matriz_confusao}}

:::

:::detalhe

### Training the networks
The line is the median of the 20 splits, and the band goes from the 10th to the 90th percentile. The training loss keeps falling
after the validation loss levels off, a sign of *overfitting*. That is why training stops early and uses the best validation
epoch.

{{grafico:curvas_loss}}

:::

:::detalhe

### Does the gain from the *embedding* come from having more parameters?
**No.** Without the *embedding*, the RNN also gets smaller. So the two representations were compared with similar numbers of
parameters. Each light dot is one split; the solid dot and the bar are the mean and the standard deviation.

{{grafico:embedding_capacidade}}

{{tabela:3}}

:::

:::detalhe

### Other architectures: BiLSTM, BiGRU, IRNN and Transformer
Four other architectures were also tested: BiLSTM, BiGRU, IRNN and a small Transformer. **None significantly beat the network it
was compared with.** A hyperparameter search with the same number of trials per model (RNN, GRU, IRNN and Transformer) raised the
means but did not change this conclusion.

{{tabela:4}}

:::

<div id="part-ii"></div>

# Part II. What matters more: the model or the representation?

**The question.** If the way the bytes are fed changed the RNN so much, how much of any model's performance depends on the
representation? In this part, the same information, the start of the file, reaches the models as raw bytes, parsed fields,
aligned bytes, an image and fields as a sequence.

**The answer.** The representation. With the same bytes, switching models changes about 1 point; with the same Random Forest,
switching from bytes to 41 parsed fields gains 3.5 points on the same collection (0.986) and much more outside it. Two reasons
explain most of it: **position** (in the raw bytes, the same field moves from one file to another, and aligning the bytes solves
this for the trees) and **decoding** (with the fields already read, a simple network matches the Random Forest in most of the
tests). The CNN's advantage comes from the convolution, which tolerates the shifting, not from the image.

**In this part:** sections 5 to 8. Section 9 gathers the supporting analyses, among them other algorithms, the order of the
fields and the whole file.

## 5. Raw bytes or parsed fields?

**Why this question.** With raw bytes, the model has to find out by itself where each piece of information is and what each value
means. The alternative is to do that work beforehand: read the header with a program (a *parser*) and give the model the values
already interpreted, one in each column. It is the first comparison of representations in this work.

**Short answer:** the fields are better for the Random Forest. Instead of the bytes, it receives 41 fields read from the same
1,024 bytes: versions, dates, sizes, permissions, directories and sections.

{{tabela:5}}

Comparisons in the same-collection test and with unseen families:

**Same collection**

{{tabela:6}}

**Unseen families**

{{tabela:7}}

- **The representation mattered more than the choice of model**, but it is not independent of the algorithm: with the fields,
  boosting and nearest neighbors do not match the Random Forest outside the collection (section 9). Switching from bytes to fields
  gains 3.5 points in the same-collection test; switching models, with the same bytes, about 1.
- **The gain is larger in the hard tests.** A likely explanation is that each field is always in the same column, while the bytes
  change position from one file to another.
- **The origin bias remains.** The last column of the first chart uses models trained only on Windows goodware and tested on
  goodware from other sources. All of them end up close to chance.

**Caveat:** in this analysis, no network received the fields; sections 7 and 9 run that test. Also, the data exploration had
already hinted at the direction of the result.

**In short.** With the same algorithm, changing the representation paid off more than changing the algorithm with the same
representation. This is the central result of the work, and sections 6 to 9 investigate where it comes from.

## 6. Why do the fields win? The position of the bytes

**Why this question.** Section 5 showed that the fields beat the bytes, but not why. There are two possible explanations:
(1) **position:** each field is always in the same column, while in the raw bytes the same field moves from one file to another;
(2) **decoding:** the fields bring values already read, which the model does not need to learn to interpret. This section tests
the first; section 7, the second.

**Short answer:** for the trees, position explains most of it. Aligning the bytes at the PE signature closes most of the gap to
the fields in the Random Forest but helps the recurrent networks little.

In the raw bytes, the position of each field depends on `e_lfanew` (from 64 to 512 in the dataset, up to 752 in the external
datasets): the same field lands in different columns. It is like receiving forms on which each person started writing on a
different line: aligning is cropping each form from the title down, so that the same answer always falls on the same line.
**Aligned:** the DOS area padded with zeros up to 512 bytes, followed by 768 bytes from the PE signature. **PE only:** just those
768 bytes. Nothing is decoded.

{{figura:alinhamento}}

The figure shows two hypothetical files with the PE header at different positions (128 and 240, common values in the dataset).
The red mark is the same field, the program's entry point. (a) In the raw bytes, it lands at position 168 in one file and 280 in
the other: for a tree, which treats each position as a column, these are different pieces of information. (b) After alignment, it
lands at position 552 in both.

Results for the trees:

{{tabela:8}}

{{tabela:9}}

For the **recurrent networks**, with the proposed configuration and the raw-byte baselines trained in the same batch (CPU):

{{tabela:10}}

{{tabela:11}}

- **For the trees, misalignment explains a good part of the weakness of the bytes:** aligning gains 2 to 3 points on the same
  collection and 13 to 18 on RanDS, and the gap to the fields drops from 3.5 to 1.1 points on the same collection and from 16.9 to
  3.3 on RanDS. This revises section 5: "fields are better than bytes" holds for misaligned bytes.
- **For the recurrent networks, the gain is much smaller** (mostly on MarauderMap + Goodware), and the aligned GRU is 3 to 12
  points below the Random Forest on fields. A compatible explanation, not tested: the network applies the same weights to every
  block and already tolerates part of the change in position; what it lacks is decoding the values.

**In short.** For the trees, much of the fields' advantage is position: aligning the bytes takes care of most of it. The recurrent
networks, which already tolerate part of the shifting, need something else, and section 7 tests what. In section 9, one check
confirms that the gain comes from aligning, not from the bytes that the alignment discards, and another combines fields and aligned
bytes.

## 7. Does a neural network on the fields match the Random Forest?

**Why this question.** So far, only trees and other classical algorithms had received the fields. If a neural network with the
same fields matches the Random Forest, the networks' disadvantage came from the input, not from being networks.

**Short answer:** yes, except on MarauderMap + Goodware.

MLP on the 41 fields (and on the 35 without the origin fields), with a quantile transformation and 4 configurations chosen on
validation.

{{tabela:12}}

{{tabela:13}}

- **With the same input, the network matches the Random Forest** on the same collection, on 2024 and on RanDS, and beats the GRU on
  bytes by 3 to 11 points: the networks' disadvantage came from the input.
- **On MarauderMap + Goodware, the MLP collapses (0.687);** without the origin fields, the loss to the Random Forest goes from 17.9
  down to 7.3 points. It relies even more than boosting on the fields that change from one collection to another.

**In short.** With the fields, a simple network matches the Random Forest in most of the tests: what the networks were missing was
receiving the decoded values. Reading the fields as a sequence, with an RNN, adds nothing, because the order of the fields does not
matter (section 9).

## 8. Does the group's CNN beat the recurrent networks, and why?

**Why this question.** The same research group had already published a CNN for this dataset. It is the closest reference, and it
uses another representation of the same bytes: an image instead of a sequence.

**Short answer:** on average, yes. The CNN (*Xception ColSeq*, Moreira, Moreira and Sales Jr., 2023) turns the same 1,024 bytes into
a color image of 32 × 32 pixels. It was reimplemented from the paper and trained on the same samples and splits, with this thesis's
stopping criterion. The figure also shows two tests made later: a **small CNN**, similar in size to the recurrent networks, and the
recurrent networks with **two convolutions before the recurrent part**.

Each light dot is one run; the solid dot and the bar are the mean and the standard deviation.

{{grafico:comparacao_cnn}}

{{tabela:14}}

### Does the CNN's advantage come from the image?

**What we want to know.** The group's CNN turns the bytes into an image of 32 × 32 pixels. There are two explanations for it doing
better than the recurrent networks: (a) the **image**, which puts side by side bytes that are 32 positions apart in the file; (b) the
**convolution**, which applies the same filter at every position and so tolerates a field appearing a little earlier or later.

**How it was tested.** The same small CNN in two versions, with the same number of parameters: 2D (image) and 1D (sequence).
The 2D is the small CNN of the previous figure itself, trained again in this analysis; that is why the means differ by up to 0.2 points.
Three tests, with 20 splits:
- **T1:** 1D CNN against 2D CNN on the raw bytes. If the image matters, the 2D should win.
- **T2:** both with the aligned bytes (section 6). If the convolution already makes up for the shifting, aligning should help the CNN
  less than it helps the Random Forest.
- **T3:** the byte positions swapped by a fixed permutation, the same in every file. The Random Forest treats each position as an
  isolated column and should not change; a network that depends on neighboring bytes should lose.

Balanced accuracy (mean of 20 splits) and then the 12 comparisons fixed before running:

{{tabela:15}}

{{tabela:16}}

**What this means.**
- **T1: the image is not the cause.** The 1D CNN performs the same as or better than the 2D (+4.9 points on RanDS) and is above the
  GRU on RanDS and on the other sources.
- **T2: the convolution already makes up for a good part of the shifting.** Aligning helps the CNN much less than it helps the Random
  Forest.
- **T3: the networks depend on which bytes are neighbors.** Swapping the positions does not change the Random Forest and brings the
  networks down, by 2 to 15 points.
- The effects are larger on the harder datasets (RanDS and other sources). On the same collection, close to the ceiling, the 1D and
  the 2D CNN cannot be told apart.

**In short.** The CNN has the highest means among the networks, mostly on 2024, and a version 600 times smaller performs almost the
same. What gives it an edge is the format of the data and the way the model reads it, not the image itself: trees need each field to
be in the same column; convolutional networks tolerate the shifting but depend on the neighborhood. The statistical comparisons and
the reproduction of the paper are in section 9.

## 9. Other analyses for Part II

Supporting analyses for sections 5 to 8. Among them, the other algorithms show that the conclusion does not depend on the Random
Forest: with bytes, the classical algorithms and the pretrained models are at the same level; with fields, the Random Forest is the
most stable outside the collection. The choice of algorithm matters less than the representation, but it is not irrelevant. Each
analysis is collapsed; click the title to open it.

:::detalhe

### Which parts of the file do the models rely on?

**Why this question.** Knowing which stretch of the file the model relies on helps us understand what it has learned and whether that
makes sense for the problem.

**How to read it.** Panel (a) shows which part of the PE format occupies each position; the slanted bands exist because the header
starts at different places. Panel (b) shows the weight of each byte in the Random Forest. Panels (c) to (e) show how much the AUC
drops when a block of 16 bytes is shuffled among the test files: the taller the bar, the more the model depends on that stretch.

{{grafico:importancia_bytes}}

- **The RNN and the GRU concentrate on the optional header,** which holds versions, sizes and permissions.
- **The Random Forest spreads out its decision:** no single block costs more than 0.2 points of AUC.
- **The end of the window is hardly used.** Cutting the input to 704 bytes did not significantly change the performance of the
  networks either.

A short bar does not mean that the stretch is useless: there is repeated information, and the model can make up for one stretch with
another.

**In short.** The models rely mostly on the optional header, the part with versions, sizes and permissions. These are exactly the
values that section 5 delivers already interpreted.

:::

:::detalhe

### CNN: statistical comparisons and reproduction of the paper

**Are the CNN's differences larger than the noise?** Comparisons defined before the test, with this thesis's stopping criterion:

**Same collection, balanced accuracy**

{{tabela:17}}

**Same collection, AUC**

{{tabela:18}}

**Unseen families, balanced accuracy**

{{tabela:19}}

**Unseen families, AUC**

{{tabela:20}}

**2024 dataset** (95% CI of the difference, *bootstrap* by family)

{{tabela:21}}

#### Does the paper's result reproduce?
The paper reports 98.20% accuracy on this dataset, with 10 stratified folds and without saying whether the copies were removed. The
table repeats that protocol (3 repetitions of 10 folds, the paper's stopping criterion) with and without the copies:

{{tabela:22}}

- **The reimplementation reproduces the paper.** With the copies, the CNN is about 0.1 point away from the published accuracy and F1.
  The paper does not say whether the copies were removed, and they matter: with them, 37% of the test ransomware has an identical copy
  in training.
- **The CNN has the highest means in every test.** In the same-collection test, the advantage is significant in AUC against the RNN and
  the GRU but not in balanced accuracy. On 2024, the intervals against the RNN, the GRU and the Random Forest on bytes exclude zero. With
  new families, nothing is significant.
- **Size explains almost none of the advantage.** The small CNN has 35 thousand parameters, 600 times fewer than the Xception, and is
  less than 1 point away from it in the same-collection test and with new families. The Xception stands out only on 2024, by 1.5 to 5.7
  points.
- **Convolutions help the recurrent networks.** With two convolutions at the input, all three gain 0.5 to 4.4 points, but only
  Convolutions + LSTM against the LSTM is significant in the same-collection test (2.8 points, p = 0.023). They remain below the CNN.
- **Averaging the predictions does not help.** Combining the CNN with a recurrent network does not significantly beat the CNN alone.

**Caveat:** this does not show that "an image is better than a sequence". The network with convolutions at the input reads the sequence
and comes close to the small CNN; the advantage seems to come from the convolutions. The Random Forest on fields (section 5) still has
higher means than the CNN. Section 8 tests this directly: the same CNN in one dimension performs the same as in two.

:::

:::detalhe

### Does looking at the whole file help?

**Why this question.** This work looks only at the start of the file. If the rest of the file carried a lot of useful information, that
choice would be the main limitation.

**Short answer:** no, on this data. The 2024 dataset has features that its authors computed on the **whole file**, for the samples of the
original dataset too: entropy of each section, imported DLLs and instruction sequences (opcode n-grams). The same Random Forest was
trained with each group, on the same samples and in the same tests as in section 5.

{{tabela:23}}

Comparisons defined before the test. "Whole file without section names" removes the 147 columns of entropy by section name, which could
identify families and packers:

**Same collection, balanced accuracy**

{{tabela:24}}

**Unseen families, balanced accuracy**

{{tabela:25}}

**2024 dataset** (95% CI of the difference, *bootstrap* by family)

{{tabela:26}}

- **The whole file adds nothing to the header fields.** It ties in the same-collection test, is lower on average with new families and
  loses in AUC on the 2024 dataset. The 84 fields computed by the authors give the best result on 2024 (0.967).
- **This supports the scope of this thesis.** What separates ransomware from goodware in this data is already in the header. What the
  networks lose to the Random Forest on fields comes from the way the bytes are read, not from missing the rest of the file.
- **The section-name shortcut was not confirmed:** removing the names changes less than 1 point.
- **The origin bias remains.** Trained only on Windows goodware, the model with everything drops to 0.513 when faced with goodware from
  other sources. Only the DLLs escape in part (0.746).

**Caveat:** the authors chose the sections, the DLLs and the 1,000 n-grams using the test samples too, which, if anything, favors the
whole file. Only the Random Forest was tested; no network received these columns.

**In short.** For this data, looking only at the start of the file is not what limits the models.

:::

:::detalhe

### Fields and aligned bytes together

The Random Forest receives the 41 fields and the aligned bytes at the same time:

{{tabela:27}}

- **Combining fields and aligned bytes** helps on MarauderMap + Goodware and makes the Random Forest worse on 2024: no representation is
  the best on every dataset.

:::

:::detalhe

### Does the order of the fields matter to a recurrent network?

**What we want to know.** An RNN is made for sequences: it reads one element at a time and keeps a memory of what it has seen. If there
were something useful in the order in which the fields appear in the header, an RNN that receives them one per step should beat the MLP
of section 7, which sees all the fields at once, with no order.

**How it was tested.** The RNN and the GRU receive the 41 fields, one per step, in header order. The control is the same network with the
fields shuffled into a fixed random order. If the real order helps, it should come out above the shuffled one. The prediction, recorded
before running, was that there would be no difference. Balanced accuracy, mean of 20 splits:

{{tabela:28}}

{{tabela:29}}

**What this means.**
- **The prediction was confirmed.** With the real or the shuffled order, the network performs the same, except on 2024, where the GRU with
  the real order is 3.5 points **below** the shuffled one.
- **The GRU on fields does not beat the MLP** on the same fields, and is 6.0 points below it on 2024.
- **The fields still help the GRU** compared with the raw bytes (+2.8 points on the same collection and +10.3 on RanDS), but it remains
  below the Random Forest on fields. On MarauderMap + Goodware, the fields get in the way, because they carry the marks of origin.

**In short:** reading the fields as a sequence adds no information. What helps the networks is receiving decoded values, not the
recurrence.

:::

:::detalhe

### Does the gain from alignment come from the bytes it discards?

**What we want to know.** The aligned input keeps 768 bytes from the PE signature. In most files, this leaves out the end of the
1,024-byte window. If those bytes were getting in the model's way, part of the gain from alignment would come from discarding them, not
from aligning.

**How it was tested.** The raw bytes, **without aligning**, with zeros at exactly the positions that alignment would discard. If the
discarding explained the gain, this input should perform close to the aligned one. The table shows the difference from the raw bytes, in
points of balanced accuracy (mean of 20 splits; a descriptive analysis, made after the result of the alignment was known).

{{tabela:30}}

**What this means.** Zeroing the discarded bytes changes nothing (from −0.4 to 0.0 points), while aligning gains 1.8 to 17 points. The
gain from alignment comes from putting each field in the same place, not from throwing bytes away.

:::

:::detalhe

### Does alignment help the other models?

*Analysis done after the thesis.*

**What we want to know.** Until here, the aligned bytes had only been given to the Random Forest, XGBoost, the RNN, the GRU and the
two small CNNs. The explanation for the large gain in the trees was that they treat each position as a column. If so, the gain should
show up in the other models that do the same, and be small in the other networks. The MLP had never received raw bytes either, so
the comparison between the MLP on fields and the GRU on bytes changed the model and the input at the same time.

**How it was tested.** The aligned bytes in every model that was missing them, on the usual five tests, with each model's
configuration untuned. On RanDS, TabPFN has 5 splits, as with the raw bytes. Mean of 20 splits (25 runs for unseen families),
**raw bytes → aligned**.

**Models that treat each position as a column:**

{{tabela:83}}

**Networks:**

{{tabela:84}}

**The MLP with the three inputs, next to the GRU on raw bytes:**

{{tabela:85}}

**What this means.**
- **In the models that read by column, aligning always helps.** The mean goes up in every model and test. On RanDS, the gain goes
  from 2.9 points (5 neighbors) to 18.0 (HistGradientBoosting); TabPFN and TabICL gain like the trees, about 13 points. In the new
  analyses, significance shows up mostly on RanDS and in the same collection; with unseen families, only for TabICL.
- **In the networks, it helps little.** In the networks tested now, the gain on RanDS goes from 0.6 to 5.4 points; it is significant for
  the group's CNN, the BiGRU and the means of the CNN with the RNN and with the LSTM. On MarauderMap + Goodware, it is significant for
  the LSTM, the BiLSTM and the BiGRU. In some networks, the mean drops slightly on one test, without significance.
- **With the same raw bytes, the MLP is at the level of the GRU** (0.945 and 0.946 in the same collection). With the fields, it reaches
  0.980, above the GRU on four tests. The MLP's advantage over the GRU comes from the input, not from it being a different network.
- **New highest means.** On RanDS, the aligned HistGradientBoosting (0.901) passes the aligned XGBoost (0.887). The aligned TabPFN has
  the second highest mean on three tests. The highest mean on each test still belongs to a configuration with fields or aligned bytes.

**In short:** the large gain from alignment belongs to the models that treat each byte as a column, not only to the trees. In the
networks, which already partly tolerate the shifting of the fields, it is small.

:::

:::detalhe

### Other algorithms on the bytes: boosting and nearest neighbors

**Why this question.** So far, the Random Forest was the only classical algorithm. If another strong algorithm changed the order of the
results, the conclusion about representation would depend on the choice of algorithm. Tests were run with boosting (XGBoost and
HistGradientBoosting: trees trained in sequence, each one correcting the errors of the previous ones), nearest neighbors (the file gets
the label of the most similar files in training) and, further on, two models pretrained for tables (TabPFN and TabICL).

**Short answer:** no algorithm changes the conclusion. On the bytes, boosting has the highest means, and the nearest neighbor (1-NN), which
just copies the label of the most similar header in training, reaches 0.959 on the same collection. On the fields, no algorithm beats the
Random Forest outside the collection. All with default parameters, on the same 20 splits.

{{tabela:31}}

On the same collection and with unseen families, the comparisons use the Nadeau and Bengio test (Holm over the 8 comparisons of this
analysis). None is significant:

**Same collection**

{{tabela:32}}

**Unseen families**

{{tabela:33}}

On the fixed datasets (2024, RanDS and MarauderMap + Goodware), repeating the splits only measures the variation of training. Here the
**paired bootstrap** of the tests outside the collection is used (it draws whole ransomware families and legitimate programs one by one),
with Holm over the 11 comparisons of each dataset. In bold, the differences that are significant after Holm (p < 0.05):

{{tabela:34}}

- **Boosting beats the GRU outside the collection** on 2024 and on MarauderMap + Goodware (about 5 points); on RanDS the two cannot be told
  apart.
- **Against the Random Forest, boosting's advantage on 2024 does not survive the bootstrap.** XGBoost won in 19 of 20 splits, but the
  interval includes zero; the advantage is confirmed only on RanDS.
- **The 1-NN cannot be told apart from the Random Forest on any fixed dataset.** Copying the most similar neighbor performs the same as the
  trained models: the dataset is easy by similarity (see also the near-duplicates, section 17).

:::

:::detalhe

### Tabular foundation models: TabPFN and TabICL
TabPFN (v3.5 weights) and TabICL (v2), pretrained on synthetic data, receive the training set as context, with no weight adjustment.
Same bytes, same splits, default parameters. TabPFN on RanDS ran on only 5 splits (1 to 4 h each), and its mean on that dataset holds only
for those splits.

{{tabela:35}}

**Same collection** (Holm over the 8 comparisons of the foundation models)

{{tabela:36}}

**Unseen families** (Holm over the 8 comparisons of the foundation models)

{{tabela:37}}

- **They tie with boosting.** TabPFN has the highest means on bytes on the same collection, with unseen families and on 2024, but only by
  0.2 to 1.5 points; no difference from the Random Forest or the GRU is significant after Holm.
- **TabICL gets the threshold wrong on new families:** balanced accuracy of 0.816 but AUC of 0.971 (the same as XGBoost's). It ranks the
  files well, but the 0.5 threshold lets more ransomware through. TabPFN does not have this problem (0.866).
- **Nothing changes in the conclusion:** pretraining adds nothing beyond boosting with default parameters.

:::

:::detalhe

### Other algorithms on the fields
The same algorithms on the 41 fields. In parentheses, the same algorithm on the bytes:

{{tabela:38}}

Difference from the Random Forest on fields on the fixed datasets (bootstrap, Holm over the 7 comparisons of each dataset):

{{tabela:39}}

- **Without pretraining, no algorithm beats the Random Forest on fields.** On the same collection, almost all tie with it; outside it, they
  fall behind.
- **The foundation models beat it only on RanDS** (TabPFN +4.9 and TabICL +3.9 points), are below it on MarauderMap + Goodware and tie on
  2024. No algorithm wins on every dataset.
- **The fields help all algorithms on the same collection, on 2024 and on RanDS, but on MarauderMap + Goodware only the Random Forest and
  TabICL.** The advantage of the fields depends on the algorithm (the bytes × fields comparison is descriptive, except for XGBoost).

Without the 6 origin fields (descriptive), the foundation models rise on MarauderMap + Goodware:

{{tabela:40}}

:::

:::detalhe

### Why does boosting make less of the fields?
Hypothesis fixed before running: boosting relies more on the 6 fields that mark the origin of the file (*linker* version, compilation date
etc.), which work inside the collection and fail outside it. Two measures: how much of the permutation importance goes to those fields, and
whether removing them helps boosting more than the Random Forest outside the collection.

{{tabela:41}}

{{tabela:42}}

**Confirmed in part.** On the same collection, boosting concentrates more importance on the origin fields. Outside it, removing those fields
helps HistGB much more than the Random Forest (RanDS and MarauderMap + Goodware) but helps XGBoost little, and XGBoost stays behind the Random
Forest even without them. The origin fields explain part of the difference; the rest seems to come from the algorithm (the mean of many
independent trees fits the training set less closely), which was not tested directly.

:::

:::detalhe

### Boosting with the same tuning budget
The Random Forest and boosting get 16 configurations each, chosen by balanced accuracy on validation.

{{tabela:43}}

{{tabela:44}}

- **The prediction was not confirmed:** once tuned, boosting on fields is still below the Random Forest on MarauderMap + Goodware.
- **Tuning does not change the Random Forest:** its advantage did not come from being favored by the default parameters.

:::

:::detalhe

### Does combining the Random Forest on fields and the CNN help?
**No.** The combined score is the mean of the two.

{{tabela:45}}

:::

<div id="part-iii"></div>

# Part III. Does the result hold outside the collection?

**The question.** The tests in Parts I and II use, for the most part, files from the same collection as the training set. A real detector
meets new families, files from other years and legitimate programs from other origins.

**The answer.** Only in part. With unseen families and on the 2024 dataset, the models that read bytes lose 8 to 14 points; on data from
other groups, all of them lose 10 to 32 points, and the Random Forest on fields is among the best (0.832 on RanDS and 0.866 on
MarauderMap + Goodware). The hardest test shows that part of what the models learn is the origin of the legitimate programs: when the tool
that compiled them is left out of training, the Random Forest on fields drops from 0.962 to 0.641. Training on more data helps, and variety
of origins is worth more than number of files.

**In this part:** sections 10 to 13. Section 14 gathers the supporting analyses.

## 10. Do the models generalize?

**Why this question.** In the same-collection test, the ransomware families in the test also appear in training, and many files resemble
each other. A real detector meets new families. The two tests in this section measure what is left of the performance when the model has seen
nothing from the same family.

**Short answer:** in part. All of them lose performance outside the same-collection test.

Each light dot is one run; the solid dot and the bar are the mean and the standard deviation. The bars describe the variation between runs
and are not meant for judging significance.

{{grafico:comparacao_protocolos}}

- **Unseen families:** among the models that receive bytes, the GRU has the highest mean (0.864). No difference between the GRU, the RNN and
  the Random Forest on bytes is significant, because the result varies a lot depending on which families are left out.
- **2024 dataset:** the Random Forest on bytes beats the RNN (95% CI of the difference: 0.9 to 12.4 points). Against the GRU, the interval
  includes zero.
- **The errors are concentrated in a few families.** The Random Forest on bytes detects 95% or more in 11 of the 15 new families but only 53%
  of Lorenz.

**In short.** The same-collection number is a ceiling. With new families or with data from another year, the models that read bytes lose 8 to
14 points, and the difference between them becomes small next to the variation between runs.

### ROC curves
The closer to the upper left corner, the better. The curves, almost together in the same-collection test, come apart on the 2024 dataset.

{{grafico:curva_roc}}

## 11. Do the models work on data from other groups?

**Why this question.** All the previous tests use data from the same research group, collected in the same way. Files gathered by other
people, at another time and with other legitimate programs, show whether the model learned something about ransomware or about that
collection.

**Short answer:** all of them lose performance. The Random Forest on fields is among the best.

The models were trained only on the original dataset and tested, without any adjustment, on files collected by other authors:

| Test | Ransomware | Legitimate programs |
|---|---|---|
| **RanDS** (*Computers & Security*, 2026) | 12,526 | 34,087 |
| **Other sources:** MarauderMap (ICSE 2024) and Goodware Dataset (Mendeley Data) | 934 | 1,240 |

Each light dot is one of the 20 splits; the solid dot and the bar are the mean and the standard deviation.

{{grafico:externos}}

{{tabela:46}}

- **The drop is large:** 15 to 32 points of balanced accuracy on RanDS and 10 to 24 on the other sources.
- **The Random Forest on fields beats the Random Forest on bytes, the GRU and the group's CNN in both tests,** with 95% intervals above zero.
- **On RanDS, the error that weighs most is flagging legitimate programs** (22% to 44%). This is compatible with the origin bias of section 13.
- **In the other sources, each class comes from a different dataset,** so part of the correct answers may reflect the origin of the files.

**In short.** Outside the original collection, all models make many more errors, mostly by flagging legitimate programs, and none separates
ransomware from other malware (section 14). The parsed fields are the representation that loses the least.

## 12. What changes with more training data?

**Why this question.** If the problem in section 11 is a lack of variety in training, adding a large and diverse dataset should solve it.

**Short answer:** performance outside training improves, mostly for the networks, but new families remain difficult.

The training set now combines the original dataset with RanDS: 33,922 files, versus about 1,300 before. **MarauderMap, the Goodware Dataset and
the 2024 dataset were left out of training.** Each row of the figure goes from the result before (gray) to the result after (orange), as the
mean of 3 splits.

{{grafico:treino_ampliado}}

{{tabela:47}}

- **On the other sources, the gain is clear for the networks** (RNN: 20 points), mostly because they become better at recognizing legitimate
  programs.
- **The Random Forest on fields is still ahead,** with a smaller lead over the networks.
- **On the 2024 dataset, the result is mixed:** several networks improve and the Random Forests get worse.
- **The jump in the RanDS test does not count as generalization:** the model was trained on files from the same collection.

**In short.** Training on 25 times more files reduces the error outside the collection, mostly for the networks, but it solves neither the new
families nor the weak spot in 64 bits, and the gain from adding files shrinks quickly. Section 14 has those analyses and repeats the enlarged
training with the models that were missing here.

## 13. Does the model recognize ransomware or the origin of the legitimate programs?

**Why this question.** Section 5 already showed that models trained only on legitimate programs from Windows end up close to chance when faced
with legitimate programs from other sources. This section measures that effect directly, by leaving the origin of the legitimate programs in the
test out of training, and checks whether it shrinks when training covers more origins.

**Short answer:** part of what the models learn is the origin. When it is left out of training, all of them drop a lot; with many origins in
training, the drop shrinks, and variety of origins is worth more than number of files.

### Does the model recognize ransomware or the origin of the programs?

**What we want to know.** In the unseen-families protocol, the ransomware families in the test are left out of training, but the legitimate
programs are drawn at random. Because many come from the same sources (for example, Windows components compiled with the same tools), the model
sees in training legitimate programs of the same origin as those in the test. It may be right because it recognizes the origin ("this was
compiled like the Windows programs"), not because it recognizes ransomware.

**How it was tested.** The origin of each legitimate program was approximated by the version of the *linker*, the tool that puts the executable
together (19 versions; 4 of them account for 94% of the legitimate programs). The ransomware follows the folds of section 10, and the legitimate
programs are drawn in two ways:
- **By origin:** each *linker* version stays entirely in one fold, and the model is tested on legitimate programs from an origin it has never
  seen.
- **Control:** the same number of legitimate programs per fold, drawn without looking at the *linker*.

The difference between the two measures how much the performance depended on knowing the origin. **Specificity** is the fraction of legitimate
programs recognized as legitimate. **Caveat:** an earlier exploratory check had already shown the drop of the Random Forests; the networks and
the other models had not been looked at. Mean of 25 runs, **control → by origin**:

{{tabela:48}}

**C1: by origin − control, in balanced accuracy**

{{tabela:49}}

**C2: in the split by origin, Random Forest on fields against the others**

{{tabela:50}}

**What this means.**
- **The drop is large for every model:** 18 to 35 points of balanced accuracy. The Random Forest on fields drops from 0.962 to 0.641, and the
  models on bytes end up close to chance (AUC of 0.47 to 0.61).
- **The errors are mostly in the legitimate programs.** For the trees, ransomware detection even goes up, but specificity plunges: the model
  starts to flag a good part of the legitimate programs of new origin. For the networks, detection drops too.
- **The control reproduces the families protocol of section 10**, so the drop does not come from a smaller training set.
- **Removing the 6 fields linked to the origin does not solve it** (0.682 versus 0.641, descriptive).

Why does this happen? A tree with **a single field** already separates the classes well inside the collection, but not outside it. The six fields
with the highest balanced accuracy on the same collection (mean of 20 splits):

{{tabela:51}}

The compilation date and the *linker* version, on their own, exceed 0.89 on the same collection and are between 0.39 and 0.68 outside it. Within
one collection, ransomware and legitimate programs tend to come from different tools and periods, and the model takes advantage of that.

**In short:** part of what the models learned is the mark of the tool that compiled the program. That works inside one collection and fails when
the origin changes. **Caveat:** this scenario is harder than real use, in which some of the origins are known, and the *linker* is only an
approximation of the origin.

### With more origins in training, does the dependence shrink?

**What we want to know.** In the original dataset, 4 *linker* versions account for 94% of the legitimate programs: the model knows few origins. In
RanDS there are 89 versions, and the 4 most common account for 59%. If the drop in the previous analysis comes from training covering few origins,
it should be smaller on RanDS.

**How it was tested.** The same design as the previous analysis, with RanDS only. The criterion was fixed before running: "the drop repeats" if the
by origin − control difference is negative and significant in both Random Forests. A second part varies separately the **number** of legitimate
programs in training (500 to 4,000) and the **variety** of origins (1 to 8 *linker* versions).

Mean of 25 runs, **control → by origin**. False alarm is the fraction of legitimate programs flagged:

{{tabela:52}}

**C1: by origin (*linker*) − control**

{{tabela:53}}

**C3: by origin with a finer mark (*Rich header* tools) − control**

{{tabela:54}}

**Number or variety?** Random Forest on fields, tested on RanDS. The rows are the number of legitimate programs in training and the columns, how
many *linker* versions they cover (mean of 20 splits; empty cells were not run):

{{tabela:55}}

{{tabela:56}}

**What this means.**
- **By the fixed criterion, the drop did not repeat.** The Random Forest on bytes did not change (+0.2 points) and the one on fields dropped 6.0
  points, without significance. The networks dropped 7 to 10 points, also without significance.
- **This does not prove that the effect is gone.** The intervals reach −20 points, and the false alarms reappear to a lesser degree: from 0.3% to
  16% in the Random Forest on fields, versus 68% in the original dataset. For the trees, detection goes up at the same time, which is why balanced
  accuracy hardly changes.
- **Variety is worth more than number.** With 500 legitimate programs, going from 1 to 8 *linker* versions takes the Random Forest on fields from
  0.572 to 0.878; with 8 versions, going from 500 to 4,000 legitimate programs does not improve it (0.878 to 0.835).

**In short:** the dependence on the origin shrinks when training covers many origins. For a static detector, the diversity of the sources of
legitimate programs in training matters more than the size of the training set.

:::detalhe

### Do the CNNs depend on the origin too?

*Analysis done after the thesis.*

**What we want to know.** The two previous analyses tested trees and recurrent networks, but no CNN, even though the group's CNN is
the network with the highest mean on bytes.

**How it was tested.** The same 25 runs and the same folds as the two previous analyses. In the original dataset, the group's CNN and
the small CNN; on RanDS, only the small CNN, because the group's CNN would take days. Mean of 25 runs, **control → by origin**, next
to the models already tested:

{{tabela:87}}

**What this means.**
- **In the original dataset, the CNNs drop as much as the other models:** 36 points for the group's CNN and 30 for the small one, with
  a significant difference in AUC too. For the group's CNN, the drop comes almost entirely from the legitimate programs: it flags 85% of
  those from a new origin.
- **On RanDS, the small CNN drops 4.1 points, without significance,** less than the GRU and the RNN.

**In short:** the dependence on the origin does not belong to one kind of model. It shows up in the CNNs too.

:::

## 14. Other analyses for Part III

Supporting analyses for sections 10 to 13. Each one is collapsed; click the title to open it.

:::detalhe

### Do the models also flag other types of malware?
**Yes, and they do not tell them apart from ransomware.** The test uses 9,684 malware samples from RanDS that are not ransomware. The last column
measures whether the model gives a higher score to ransomware than to other malware: 1.0 separates them perfectly and 0.5 is a coin flip.

{{tabela:57}}

What the models learned is better described as **detection of suspicious executables** than as identification of ransomware.

:::

:::detalhe

### Can false alarms be reduced just by changing the threshold?
**For the Random Forest on fields, yes.** We assume that whoever uses the model has a sample of 500 legitimate programs from their own environment
and chooses the threshold that flags 10% of them. Nothing is trained again. Each cell shows **false alarms / ransomware detected**.

{{tabela:58}}

For the models that read bytes, the price is high: on RanDS, the false alarms drop, but detection drops with them. For the Random Forest on fields,
50 legitimate programs already give a result similar to that with 500.

:::

:::detalhe

### How much data is enough?
**The largest gain comes with the first 5 thousand files.** The models were trained on larger and larger parts of the enlarged training set and
tested on what was left out of it, as the mean of 3 splits.

**Other sources, balanced accuracy**

{{tabela:59}}

**2024 dataset, balanced accuracy**

{{tabela:60}}

{{grafico:curva_aprendizado}}

- **The gain shrinks quickly.** On the other sources, more than doubling the training set (from 15 thousand to 34 thousand) gains at most 4 points.
- **The Random Forest on fields needs less data.** With 5 thousand files, it already beats, on the other sources, all the models that read bytes
  trained on 34 thousand, except the Xception CNN.
- **Caveat:** these are 3 splits, so differences of 1 or 2 points may be noise.

:::

:::detalhe

### Can ransomware be separated from other malware, if the model learns what other malware is?
**Only within the same collection.** The other malware in RanDS entered training as "not ransomware". Each cell goes from **without → with** it.

{{tabela:61}}

On RanDS, the model almost stops flagging other malware. But it starts to **miss a lot of ransomware from other sources:** what it learned as
"ransomware" is to a large extent specific to that collection.

:::

:::detalhe

### Unseen families, with many more families
**They remain much harder.** On RanDS, each ransomware family was left entirely out of training in one of the 5 runs; the control uses random folds.
Each cell goes from **random folds → family left out of training**.

{{tabela:62}}

"Mean per family" gives the same weight to each family with 20 samples or more, so that the largest ones do not hide those that fail.

:::

:::detalhe

### Does a model trained on the past work in the future?
**Yes for known families, poorly for new ones.** Training on RanDS files up to 2022; testing on files from the same period and on files from 2023 to
2025.

{{tabela:63}}

**Caveat:** RanDS does not document what the year of each file means. It is compatible with the date the file appeared, but this is not confirmed.
Sections 11 and 12 use few repetitions in the enlarged training (from 1 to 3), so small differences between models should not be interpreted.

:::

:::detalhe

### Was the weak spot in 64 bits fixed?
**Not outside the collection.** Each cell goes from **before → after** training on RanDS, in ransomware detected. MarauderMap was left out of
training.

{{tabela:64}}

Within RanDS, detection in 64 bits rises considerably; on MarauderMap the effect is mixed, and 64 bits stays well below 32. These are only 64 files,
so take it as a hint.

:::

:::detalhe

### Does the enlarged training help the models that were missing?

**What we want to know.** Section 12 retrained 19 models by adding RanDS to the training set. This analysis does the same with the other 22 (boosting,
nearest neighbors, logistic regression, MLP, aligned bytes and networks on fields), to see whether the effect is general. The pretrained models
(TabPFN and TabICL) were left out because they cannot hold 33,922 files of context.

**How to read it.** Each cell goes from **before → after** adding RanDS to the training set, in balanced accuracy, as the mean of 3 splits. In
parentheses, the difference in points and the 95% interval (bootstrap over the files); in bold, when the interval does not include zero. RanDS does not
appear as a test because, afterwards, it is part of the training set.

{{tabela:65}}

**What this means.**
- **On the other sources, the gain is almost general** (3 to 18 points) and larger for the networks than for the trees on bytes.
- **On 2024, the effect is mixed:** the recurrent networks gain up to 8 points (GRU +6.1), while the Random Forest on bytes loses 7 and the logistic
  regression, 22.6.
- **Exceptions:** kNN on bytes gets worse on the other sources, and the aligned Random Forest stays where it was.
- The order of the fields still does not matter: after the enlarged training, the GRU with the real order and the one with the shuffled order are
  less than 1 point apart on the other sources.

**In short:** more data almost always helps outside the collection, mostly the models that most need to learn to read the input (the networks), but the
effect depends on the dataset tested. **Caveat:** these are only 3 splits.

:::

:::detalhe

### Do the conclusions hold with unseen families?

**What we want to know.** The analyses of fields, alignment, field order and CNN used the same-collection test and the fixed datasets. This analysis
repeats the unseen-families protocol of section 10 (25 runs) with all those models.

**How to read it.** The first table has the mean and the standard deviation of the 25 runs, grouped by representation. The following ones compare pairs
of models in five blocks, each with its own Holm adjustment.

{{tabela:66}}

**B1 fields x Random Forest on fields**

{{tabela:67}}

**B2 fields x bytes, same algorithm**

{{tabela:68}}

**B3 order of the fields in the networks**

{{tabela:69}}

**B4 aligned x raw bytes**

{{tabela:70}}

**B5 1D x 2D CNN, aligned and permuted**

{{tabela:71}}

**What this means.**
- **The directions hold:** fields above bytes in almost all algorithms; the order of the fields without effect; alignment helping the trees (about +8 to
  +12 points) more than the networks (+3 to +7); the permutation bringing the networks down without touching the Random Forest.
- **Significance hardly appears.** With new families, the result varies by 3 to 9 points from one run to another, and with 25 runs only the advantage of
  the fields in TabICL passes the test. What can be stated is the direction and the size of the effects, not that the models are equal.
- **With new families, the Random Forest on fields cannot be told apart** from boosting, TabPFN and TabICL (all within 1.5 points).
- The CNNs on raw bytes are almost 10 points above the Random Forest on bytes and level with the aligned Random Forest (a descriptive comparison, not
  fixed beforehand).

**In short:** the conclusions about representation do not depend on the easiest test, but this protocol does not have the statistical power to confirm
them one by one.

:::

:::detalhe

### The origin bias of the goodware
About 60% of the goodware consists of Windows components, compiled with the same tools. The table shows the percentage of goodware **flagged by mistake**
(5 splits). Section 13 measures this bias more directly, by leaving the origin of the legitimate programs in the test out of training:

{{tabela:72}}

The problem appears in every model, which points to the composition of the dataset and not to one algorithm.

:::

<div id="part-iv"></div>

# Part IV. What are the limits?

**The question.** So far, nobody was trying to fool the models, and the decision threshold was the default one. In practice, the author of a ransomware can
alter the file, and an antivirus cannot flag many legitimate programs.

**The answer.** Good numbers in the test do not guarantee real-world use. Editing header fields that Windows ignores takes the GRU from 94% to 17%
detection. Blanking those fields cancels the attack, but an attacker who knows the defense takes the Random Forest on fields to 69%. And with few false
alarms allowed, the networks lose a lot; with ransomware being rare, no model would be usable at the default threshold.

**In this part:** sections 15 and 16. Section 17 gathers the supporting analyses, and section 18, the limitations of the work.

## 15. Can the models be fooled by editing the header?

**Why this question.** The author of a ransomware can alter their own file to escape detection. Several header fields are ignored by Windows and can be
edited without, in principle, breaking the program. This section uses the original dataset, with the RNN, the GRU and the two Random Forests.

**Short answer:** yes. The attack fools every model, the GRU more than the others. Blanking the editable fields cancels this attack at almost no cost, but
an attacker who knows the defense edits other bytes and escapes again.

### Can an attacker escape by editing the header?
**Yes.** Several header fields are ignored by Windows, such as the compilation date, the section names and the DOS *stub*. The attack copies these fields
from legitimate programs into the ransomware, only in memory. In the strongest case, the attacker tries 20 programs and keeps the one that fools the model
the most.

{{grafico:adulteracao}}

The GRU is the most fragile: with 20 attempts, it stops detecting most of the ransomware. The Random Forest on fields resists more but loses too. **No file
was written or executed,** so nobody checked whether the altered ransomware still works.

### Is there a defense?
**Yes, and almost for free.** The fields that the attacker can edit are blanked in every input, in training and in testing. The attack above then has no
effect. The table shows the price, in balanced accuracy.

{{tabela:73}}

In the same-collection test, no model loses significantly. On 2024, the only clear cost is for the Random Forest on fields. The defense covers only this
attack: someone who knows about it can try to alter other bytes, which is tested next.

### An attacker who knows the defense
The defense above zeroes the six groups of bytes that the attack alters. The adapted attacker edits other bytes that the loader also ignores: code and data
sizes (12 bytes), system and image versions (8 bytes) and the padding after the section table. Ransomware detected:

{{tabela:74}}

- **The defense moves the weakness instead of eliminating it:** with the editable fields zeroed, the Random Forest on fields comes to depend more on the
  versions, and the adapted attack takes it to 69% on the same collection and 61% on 2024, below the 83% that the original attack left in the model without
  the defense.
- **Almost all of the effect comes from the versions (8 bytes).** The Random Forest on bytes hardly feels these groups.

**In short.** The models that read bytes are easy to fool, and the Random Forest on fields resists more but also gives way. The defense of blanking the
editable fields moves the weakness instead of eliminating it, and training on more data does not protect (section 17). Robustness to attacks does not come
for free with any representation.

## 16. Would the model do for an antivirus?

**Why this question.** An antivirus cannot flag many legitimate programs, and ransomware is rare among the executables it examines. The previous metrics use
the default threshold of 0.5 and treat the two classes as equally frequent.

**Short answer:** not as it stands. With the requirement of 1% false alarms, the Random Forest on fields loses almost no detection, but the RNN detects about
half. With ransomware being rare, no model would be usable at the default threshold.

### How much is detected with few false positives?
**The networks lose a lot.** An antivirus cannot flag many legitimate programs. Here the threshold of each model is chosen on validation to flag about 1% of
them. Each cell shows **ransomware detected / false alarms obtained**.

{{tabela:75}}

With 1% false alarms, the Random Forest on fields loses almost no detection, and the RNN detects about half. On the 2024 dataset, the threshold chosen on
validation does not meet the target. With about 169 legitimate programs, 1% is one or two files, and the threshold is unstable.

### Rare ransomware
The previous metrics treat the classes as equally frequent. At the 0.5 threshold, how many false alarms would there be for each ransomware sample detected if
only 1% or 0.1% of the executables were ransomware? And how much is detected with the requirement of 0.1% false positives, with the threshold chosen on
legitimate programs from RanDS?

{{tabela:76}}

{{tabela:77}}

- **At the 0.5 threshold, no model would be usable with rare ransomware:** with 0.1% ransomware, all of them raise more than 80 false alarms per detection.
- **With the requirement of 0.1% false positives, the best one detects 27% in the same source and 9.5% in another;** the recurrent networks, less than 1.5%.
  The order of the models is the same.

**In short.** Balanced accuracy measures whether the model separates the classes, not whether it is fit for an environment in which ransomware is rare and
false alarms must be minimal. Under those conditions, all of them lose a lot, and the networks more than the Random Forest on fields.

## 17. Other analyses for Part IV

Supporting analyses for sections 15 and 16. Each one is collapsed; click the title to open it.

:::detalhe

### Do near-identical files in training and test inflate the result?
**In the means, yes, but without a significant difference.** Only identical copies had been removed. Here, files that differ in up to 16 or 32 of the 1,024
bytes stay together, on the same side of the split.

{{tabela:78}}

The parsed fields are the least affected. The drop does not pass the statistical test because the result varies a lot depending on which groups fall in the
test.

:::

:::detalhe

### Does more training data protect against the attack?
**No.** The strongest attack (best of 20 attempts) was repeated against the models trained on RanDS. Each cell goes from **before → after**, in ransomware
detected.

{{tabela:79}}

In the same-collection test, three of the five models even become easier to fool. The defense of blanking the editable fields is still needed.

:::

:::detalhe

### Does boosting resist tampering with the header?
**No.** The same attack as in section 15, with the same random draw of legitimate programs, in ransomware detected:

{{tabela:80}}

- **The weakness is not only in the networks:** XGBoost on bytes falls close to the RNN.
- **The GRU is still the most fragile and the Random Forest on fields the most resistant among these models.** With XGBoost, the same fields protect much less: the resistance
  comes from the Random Forest + fields combination.

:::

:::detalhe

### Does aligning the bytes protect against the attack?

*Analysis done after the thesis.*

**What we want to know.** No model on aligned bytes and no MLP had been attacked. Aligning changes which bytes the model uses, and that
can leave it more or less exposed.

**How it was tested.** The same attack as in section 15, with the same random draw of legitimate programs, against the Random Forest,
XGBoost, the RNN and the GRU on aligned bytes and the MLP with the three inputs. The attack edits the raw bytes; alignment comes
afterwards, as a detector would do it. Mean of 20 splits, next to the models already attacked:

{{tabela:86}}

**What this means.**
- **In the trees, aligning protects.** With 20 attempts, the Random Forest goes from 63% to 81% detection and XGBoost from 57% to 86%,
  with a significant difference. Copying only the DOS *stub* and the *Rich header*, the most exploitable part, barely affects the aligned
  models (95% to 98%), except the GRU (80%).
- **In the recurrent networks, it hardly changes.** The aligned GRU is still the most fragile: 17%.
- **The MLP on fields is the most resistant:** 90% in the worst attack, 37 points above the MLP on raw bytes. But it and XGBoost on fields
  are the only ones for which blanking the editable fields, instead of copying them, also works as an attack (from 97% to 90%, and
  from 98% to 89%).
- **All of them lose** with 20 attempts, from 8 to 78 points.

**Caution:** only the attack of section 15 was repeated. The defense and the attacker who knows it were not tested with these models.

:::

:::detalhe

### Equivalence and two-level bootstrap
"No significant difference" does not mean "equivalent". The **smallest equivalence margin** is the largest absolute value in the 90% interval of the
difference: the smallest margin within which the TOST would conclude that the models are equivalent.

{{tabela:81}}

When the splits are resampled too, the 95% CI became, in the median, **1.19 times** wider; **3 of 57** comparisons changed conclusion after Holm:

{{tabela:82}}

- **The RNN, the GRU and the Random Forest on bytes can only be called equivalent within 2.3 to 3.0 points on the same collection and within 10 to 14 points
  with unseen families.** With the fields, the equivalence is tight: boosting and 1-NN are less than 1 point away from the Random Forest.
- **The variation of training matters little on the fixed datasets.** The only conclusion in the text that becomes fragile is the disadvantage of XGBoost on
  fields on 2024; on MarauderMap + Goodware it holds.

:::

## 18. Limitations
- **Few 64-bit ransomware samples** (33 in the dataset). The Random Forest, the LSTM and the GRU detect 71% of them, versus more than 90% overall.
- **The 2024 dataset is from the same group** and has goodware almost identical to that in training. It is not a fully external validation; for that, see
  section 11.
- **The original dataset has only 25 families.** Section 14 repeats the new-families test with RanDS, which has many more.
- **Origin of the legitimate programs.** When it is left out of training, all models lose a lot (section 13); with more origins in training, the loss
  shrinks.
- **Static analysis only.** The order of the bytes is the position in the file, not the behavior of the program.
