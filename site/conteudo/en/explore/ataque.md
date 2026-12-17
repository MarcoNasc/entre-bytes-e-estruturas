---
titulo: Attack lab
subtitulo: Edit the header of a ransomware sample and see whether the model still recognizes it.
chamada: Choose which header fields to copy from a legitimate program and watch the model change its mind.
convite: Carry out the attack yourself
grupos:
  - data | Compilation date | When the program was built
  - linker | Linker version | The tool that put the program together
  - checksum | Checksum | A check number that Windows almost always ignores
  - cab_dos | DOS header | A legacy from the 1980s
  - stub_rich | DOS stub and Rich header | An old message and the record of the tools used
  - secoes | Section names | The labels of the parts of the file
---

Six groups of header bytes are ignored by Windows in an ordinary program. The attacker can replace them with those of a **legitimate
program** without changing what the ransomware does. Turn on the fields you want to copy and see what each model answers.

{{painel}}

**What to look for.** For the GRU, almost all the damage comes from a single group: the DOS stub with the Rich header. The Random Forest
with 41 fields resists the most. Copying from one random program already hurts the GRU; trying twenty and keeping the best one fools every
model considerably more.

**Caveats.** The lab shows one of the 20 runs, with a random draw of 20 legitimate programs from the training set; the combinations of two
to five groups were computed only for this page. Over the 20 runs, with all fields copied and the best of 20 programs, the GRU's mean
detection falls from 94% to 17%, and that of the Random Forest with fields from 99% to 83%. The edits were made only in memory, on the
1,024 bytes, and nobody checked whether the edited ransomware still works.
[The attack and the defense in the full version (Portuguese) →](../../completo.html#da-para-enganar-os-modelos-editando-o-cabecalho)
