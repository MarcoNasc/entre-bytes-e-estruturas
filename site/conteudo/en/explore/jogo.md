---
titulo: Can you tell?
subtitulo: Ten files, and the same thing the models receive. First only the bytes, then the fields.
chamada: Look at the bytes, take a guess, see the fields and compare your score with the models'.
convite: Try it yourself, with ten files from the test
campos:
  - timestamp | Compilation date | data | when the program claims to have been built
  - linker | Linker version | versao | the tool that put the program together
  - os_major | Minimum Windows version | num | 5 is XP, 6 is Vista, 10 is Windows 10
  - n_secoes | Sections | num | how many parts the file is divided into
  - secoes_incomuns | Sections with unusual names | num | other than .text, .data and other common names
  - size_of_image | Size in memory | tamanho | how much it takes up once loaded
  - dll_characteristics | Windows protections | protecoes | memory protections the program accepts
  - dir_security | Digital signature | sim | the file carries a certificate, valid or not
  - dir_resource | Resources | sim | icons, text and windows
  - dir_debug | Debug data | sim | left by the tool that built the program
---

The ten files were drawn at random from the test, without looking at the class or at the models' answers. For each one you make two
guesses: one from the bytes alone, like the CNN, and one with some of the fields that the Random Forest receives.

{{painel}}

**To think about after playing.** If the fields helped, you felt the central result of this work: the same information, given in another
form, is easier to use. And if you began to distrust a file just because of its tool or its date, you also found the models' shortcut: part
of what they learn is the **origin** of the programs, not what makes a file ransomware.

**Caveats.** Ten files are too few to measure anyone, person or model. The models are those of one of the 20 runs. The site holds only the
first 1,024 bytes of each file, as numbers, and no executable.
[The origin of the programs in the full version (Portuguese) →](../../completo.html#o-modelo-reconhece-ransomware-ou-a-origem-dos-programas)
