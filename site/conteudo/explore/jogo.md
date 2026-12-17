---
titulo: Você acerta?
subtitulo: Dez arquivos, e o mesmo que os modelos recebem. Primeiro só os bytes, depois os campos.
chamada: Olhe os bytes, dê um palpite, veja os campos e compare o seu placar com o dos modelos.
convite: Tente você, com dez arquivos do teste
campos:
  - timestamp | Data de compilação | data | quando o programa diz ter sido montado
  - linker | Versão do linker | versao | a ferramenta que montou o programa
  - os_major | Versão mínima do Windows | num | 5 é o XP, 6 é o Vista, 10 é o Windows 10
  - n_secoes | Seções | num | em quantas partes o arquivo se divide
  - secoes_incomuns | Seções de nome incomum | num | fora de .text, .data e outros nomes comuns
  - size_of_image | Tamanho na memória | tamanho | quanto ocupa depois de carregado
  - dll_characteristics | Proteções do Windows | protecoes | proteções de memória que o programa aceita
  - dir_security | Assinatura digital | sim | o arquivo traz um certificado, válido ou não
  - dir_resource | Recursos | sim | ícones, textos e janelas
  - dir_debug | Dados de depuração | sim | deixados pela ferramenta que montou o programa
---

Os dez arquivos saíram do teste por sorteio, sem olhar a classe nem a resposta dos modelos. Para cada um, você dá dois palpites: um
olhando só os bytes, como a CNN, e outro com alguns dos campos que o Random Forest recebe.

{{painel}}

**Para pensar depois de jogar.** Se os campos ajudaram, você sentiu o resultado central do trabalho: a mesma informação, entregue de
outra forma, fica mais fácil de usar. E se você passou a desconfiar de um arquivo só pela ferramenta ou pela data, achou também o
atalho dos modelos: parte do que eles aprendem é a **origem** dos programas, e não o que faz de um arquivo um ransomware.

**Cuidados.** Dez arquivos são poucos para medir alguém, pessoa ou modelo. Os modelos são os de uma das 20 rodadas. O site traz só os
1.024 primeiros bytes de cada arquivo, como números, e nenhum executável.
[A origem dos programas na versão completa →](../completo.html#o-modelo-reconhece-ransomware-ou-a-origem-dos-programas)
