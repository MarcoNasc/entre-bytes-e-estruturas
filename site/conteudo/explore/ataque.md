---
titulo: Laboratório do ataque
subtitulo: Edite o cabeçalho de um ransomware e veja se o modelo ainda o reconhece.
chamada: Escolha quais campos do cabeçalho copiar de um programa legítimo e veja o modelo mudar de ideia.
convite: Faça o ataque você mesmo
grupos:
  - data | Data de compilação | Quando o programa foi montado
  - linker | Versão do linker | A ferramenta que montou o programa
  - checksum | Checksum | Um número de conferência que o Windows quase sempre ignora
  - cab_dos | Cabeçalho DOS | Uma herança dos anos 1980
  - stub_rich | Stub DOS e Rich header | Uma mensagem antiga e o registro das ferramentas usadas
  - secoes | Nomes das seções | Os rótulos das partes do arquivo
---

Seis grupos de bytes do cabeçalho são ignorados pelo Windows em um programa comum. O atacante pode trocá-los pelos de um **programa
legítimo**, sem mudar o que o ransomware faz. Ligue os campos que quer copiar e veja o que cada modelo responde.

{{painel}}

**O que observar.** Na GRU, quase todo o estrago vem de um grupo só: o stub DOS com o Rich header. O Random Forest com 41 campos é o que
mais resiste. Copiar de um programa sorteado já derruba a GRU; quem pode tentar vinte e ficar com o melhor engana bem mais todos os
modelos.

**Cuidados.** O laboratório mostra uma das 20 rodadas, com um sorteio de 20 programas legítimos do treino; as combinações
de dois a cinco grupos foram calculadas só para esta página. Nas 20 rodadas, com todos os
campos copiados e o melhor de 20 programas, a detecção média da GRU cai de 94% para 17%, e a do Random Forest com campos, de 99% para
83%. As edições foram feitas só em memória, sobre os 1.024 bytes, e não foi verificado se o ransomware editado continua funcionando.
[O ataque e a defesa na versão completa →](../completo.html#da-para-enganar-os-modelos-editando-o-cabecalho)
