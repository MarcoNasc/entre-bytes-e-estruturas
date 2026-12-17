---
testes:
  - mesma_coleta | Same collection | files from the same dataset, kept out of training
  - familias | Unseen families | ransomware from families that were left out of training
  - 2024 | 2024 dataset | newer files, from the same research group
  - rands | RanDS | dataset from another group, with 46,613 files
  - outras_fontes | MarauderMap + Goodware | datasets by other authors, with 2,174 files
entradas:
  - bytes | Raw bytes | The first 1,024 bytes of the file, as they are.
  - alinhados | Aligned bytes | The bytes shifted so that the PE header always starts at the same position.
  - campos | 41 fields | Values parsed from the header: versions, sizes, dates, permissions.
  - sequencia | Fields as a sequence | The 41 fields, given one per step, in header order.
regioes:
  - DOS header | DOS | A legacy from the 1980s. Almost every program starts the same way, and the network still has little to go on.
  - DOS stub and Rich header | Stub and Rich | A small DOS program and, in many files, the list of tools that compiled it.
  - PE signature and COFF | PE | The Windows header starts here: processor type, number of sections and compilation date.
  - Optional header | Optional | Versions, sizes, entry point and permissions of the program.
  - Data directories | Directories | Where the imports, the resources and the digital signature are.
  - Section table | Sections | Name, size and permissions of each part of the program.
  - After the section table | After | What comes after the header. Often just padding zeros.
ataques:
  - nenhum | No attack | The ransomware as it is.
  - copiar | Copy from a legitimate program | The fields that Windows ignores are copied from a randomly chosen legitimate program.
  - melhor_de_20 | Best of 20 attempts | The attacker tries 20 legitimate programs and keeps the copy that fools the model the most.
  - zerar | Blank the fields | The same fields are erased. For almost all models this does not help the attacker: what fools them is looking like a legitimate program.
grupos:
  - They read in order | They receive the bytes as a sequence of 64 blocks and put together what is in them. | rnn, gru, transformer
  - They look for local patterns | They pass the same filter over the whole start of the file, looking for known patterns. | cnn, cnn-recorrentes
  - They compare values | They treat each byte or field as a column of a table, with no order among them. | random-forest, boosting, vizinhos, regressao-logistica, mlp, fundacao
---
