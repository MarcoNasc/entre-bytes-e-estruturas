---
titulo: A viagem do arquivo
subtitulo: Os mesmos 1.024 bytes mudam de forma quatro vezes, e é isso que mais muda o resultado.
chamada: Role a página e veja os mesmos bytes virarem fila, imagem, bytes alinhados e campos.
convite: Acompanhe os bytes mudando de forma
campos:
  - timestamp | Data de compilação
  - linker | Versão do linker
  - n_secoes | Seções
  - entry_point | Ponto de entrada
  - os_major | Versão mínima do sistema
  - size_of_image | Tamanho na memória
  - checksum | Checksum
  - dll_characteristics | Proteções do Windows
---

## arquivo: Dois programas

À esquerda, um ransomware. À direita, um programa legítimo. São dois arquivos reais do dataset, e cada quadradinho é um **byte** dos
1.024 primeiros. É tudo o que os modelos deste trabalho recebem.

Essa parte do arquivo não é o programa em si, e sim a **ficha** dele: o cabeçalho que o Windows lê antes de executar.

## fila: Em fila

A forma mais direta é entregar os bytes **na ordem em que aparecem**. A [RNN](../modelos/rnn.html) e a
[GRU](../modelos/gru.html) leem a fila em blocos de 16 e guardam na memória o que já viram.

Na mesma coleta, a GRU chega a **{{media:GRU.bytes.mesma_coleta}}** de acurácia balanceada. No RanDS, uma base de outro grupo,
cai para **{{media:GRU.bytes.rands}}**.

## imagem: Como imagem

Os mesmos bytes, agora em **32 linhas de 32**, com uma cor para cada valor. É assim que a [CNN](../modelos/cnn.html) do grupo de
pesquisa recebe o arquivo, e ela procura padrões na imagem com pequenos filtros.

Ela fica em **{{media:XCEPTION.bytes.mesma_coleta}}** na mesma coleta e em **{{media:XCEPTION.bytes.rands}}** no RanDS. Outro teste
do trabalho mostra que a vantagem vem dos filtros, e não da imagem.

## problema: O problema: nada fica no mesmo lugar

As linhas ligam **o mesmo campo** nos dois arquivos. Como o trecho que vem antes tem tamanho variável, a data de compilação cai numa
posição em um arquivo e em outra posição no outro.

Para quem compara posição com posição, como o [Random Forest](../modelos/random-forest.html), são informações diferentes. Com os
bytes crus, ele fica em **{{media:RANDOM_FOREST.bytes.rands}}** no RanDS.

## alinhado: Alinhados

A solução é simples: deixar um espaço de tamanho fixo antes da assinatura PE. Nenhum byte muda de valor, só de posição, e agora **cada
campo cai sempre no mesmo lugar**.

Só com isso, o mesmo Random Forest vai de {{media:RANDOM_FOREST.bytes.rands}} para **{{media:RANDOM_FOREST.alinhados.rands}}** no
RanDS.

## campos: Campos

O último passo é **interpretar**: em vez de quatro bytes soltos, uma data; em vez de dois, uma versão. Dos 1.024 bytes, sobram 41
valores com significado. Aqui estão oito deles.

Com os 41 campos, o Random Forest chega a **{{media:RANDOM_FOREST.campos.rands}}** no RanDS e a
**{{media:RANDOM_FOREST.campos.mesma_coleta}}** na mesma coleta. Nas três últimas etapas o modelo foi o mesmo:
**só mudou a forma de entregar o arquivo**.

## fim: Continue

São dois arquivos de exemplo; os números são médias das rodadas de teste de cada modelo. A data de 1987 do programa legítimo não é
real: ferramentas recentes às vezes gravam um código nesse campo. Para comparar todos os modelos e todas as
entradas, veja a [régua de dificuldade](regua.html). As análises estão na [parte II da versão completa](../completo.html#parte-ii).
