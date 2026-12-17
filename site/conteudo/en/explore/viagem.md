---
titulo: The journey of a file
subtitulo: The same 1,024 bytes change form four times, and that is what changes the result the most.
chamada: Scroll the page and watch the same bytes become a line, an image, aligned bytes and fields.
convite: Follow the bytes as they change form
campos:
  - timestamp | Compilation date
  - linker | Linker version
  - n_secoes | Sections
  - entry_point | Entry point
  - os_major | Minimum system version
  - size_of_image | Size in memory
  - checksum | Checksum
  - dll_characteristics | Windows protections
---

## arquivo: Two programs

On the left, a ransomware sample. On the right, a legitimate program. They are two real files from the dataset, and each small square is
one **byte** of the first 1,024. That is all the models in this work receive.

This part of the file is not the program itself but its **record card**: the header that Windows reads before running it.

## fila: In a line

The most direct way is to give the bytes **in the order they appear**. The [RNN](../models/rnn.html) and the
[GRU](../models/gru.html) read the line in blocks of 16 and keep what they have seen in memory.

On the same collection, the GRU reaches **{{media:GRU.bytes.mesma_coleta}}** balanced accuracy. On RanDS, a dataset from another group,
it drops to **{{media:GRU.bytes.rands}}**.

## imagem: As an image

The same bytes, now in **32 rows of 32**, with one color for each value. This is how the research group's [CNN](../models/cnn.html)
receives the file, and it looks for patterns in the image with small filters.

It scores **{{media:XCEPTION.bytes.mesma_coleta}}** on the same collection and **{{media:XCEPTION.bytes.rands}}** on RanDS. Another test
in this work shows that the advantage comes from the filters, not from the image.

## problema: The problem: nothing stays in place

The lines connect **the same field** in the two files. Because the part that comes before it varies in size, the compilation date lands at
one position in one file and at a different position in the other.

For a model that compares position with position, like the [Random Forest](../models/random-forest.html), these are different pieces of
information. With the raw bytes, it scores **{{media:RANDOM_FOREST.bytes.rands}}** on RanDS.

## alinhado: Aligned

The solution is simple: leave a space of fixed size before the PE signature. No byte changes value, only position, and now **each field
always lands in the same place**.

With that alone, the same Random Forest goes from {{media:RANDOM_FOREST.bytes.rands}} to
**{{media:RANDOM_FOREST.alinhados.rands}}** on RanDS.

## campos: Fields

The last step is to **interpret**: a date instead of four loose bytes; a version instead of two. Out of the 1,024 bytes come 41 values
with a meaning. Here are eight of them.

With the 41 fields, the Random Forest reaches **{{media:RANDOM_FOREST.campos.rands}}** on RanDS and
**{{media:RANDOM_FOREST.campos.mesma_coleta}}** on the same collection. In the last three steps the model was the same:
**only the way of giving it the file changed**.

## fim: Keep going

These are two example files; the numbers are means over the test runs of each model. The 1987 date of the legitimate program is not real:
recent tools sometimes write a code in that field. To compare all models and all inputs, see the
[difficulty scale](difficulty.html). The analyses are in [part II of the full version (Portuguese)](../../completo.html#parte-ii).
