---
testes:
  - mesma_coleta | Mesma coleta | arquivos do mesmo dataset, fora do treino
  - familias | Famílias nunca vistas | ransomwares de famílias que ficaram fora do treino
  - 2024 | Conjunto de 2024 | arquivos mais novos, do mesmo grupo de pesquisa
  - rands | RanDS | base de outro grupo, com 46.613 arquivos
  - outras_fontes | MarauderMap + Goodware | bases de outros autores, com 2.174 arquivos
entradas:
  - bytes | Bytes crus | Os 1.024 primeiros bytes do arquivo, como estão.
  - alinhados | Bytes alinhados | Os bytes deslocados para que o cabeçalho PE comece sempre na mesma posição.
  - campos | 41 campos | Valores lidos do cabeçalho: versões, tamanhos, datas, permissões.
  - sequencia | Campos em sequência | Os 41 campos, entregues um por passo, na ordem do cabeçalho.
regioes:
  - Cabeçalho DOS | DOS | Herança dos anos 1980. Quase todo programa começa igual, e a rede ainda tem pouco em que se apoiar.
  - Stub DOS e Rich header | Stub e Rich | Um pequeno programa para DOS e, em muitos arquivos, a lista das ferramentas que o compilaram.
  - Assinatura PE e COFF | PE | Aqui começa o cabeçalho do Windows: tipo de processador, número de seções e data de compilação.
  - Cabeçalho opcional | Opcional | Versões, tamanhos, ponto de entrada e permissões do programa.
  - Diretórios de dados | Diretórios | Onde ficam as importações, os recursos e a assinatura digital.
  - Tabela de seções | Seções | Nome, tamanho e permissões de cada parte do programa.
  - Após a tabela de seções | Depois | O que vem depois do cabeçalho. Muitas vezes, só zeros de preenchimento.
ataques:
  - nenhum | Sem ataque | O ransomware como ele é.
  - copiar | Copiar de um programa legítimo | Os campos que o Windows ignora são copiados de um programa legítimo sorteado.
  - melhor_de_20 | Melhor de 20 tentativas | O atacante tenta 20 programas legítimos e fica com a cópia que mais engana o modelo.
  - zerar | Zerar os campos | Os mesmos campos são apagados. Em quase todos os modelos isso não ajuda o atacante: o que engana é parecer um programa legítimo.
grupos:
  - Leem em ordem | Recebem os bytes como uma sequência de 64 blocos e juntam o que há neles. | rnn, gru, transformer
  - Procuram padrões locais | Passam o mesmo filtro por todo o início do arquivo, à procura de trechos conhecidos. | cnn, cnn-recorrentes
  - Comparam valores | Tratam cada byte ou campo como uma coluna de uma tabela, sem ordem entre elas. | random-forest, boosting, vizinhos, regressao-logistica, mlp, fundacao
---
