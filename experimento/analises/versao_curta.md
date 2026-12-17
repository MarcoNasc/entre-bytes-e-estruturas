# Entre bytes e estruturas

**Uma investigação experimental sobre representações para detecção estática de ransomwares**

Marco Aurélio Lima do Nascimento Jr. · Orientador: Claudomiro de Souza de Sales Júnior · Ciência da Computação, UFPA · 2026

> **Versão curta.** As quatro perguntas do trabalho, as respostas e os números principais. A [versão completa](completo.html)
> traz as 50 análises, os testes estatísticos e os cuidados de cada resultado.

## O que foi feito

O trabalho tenta distinguir ransomwares de programas legítimos olhando só os **1.024 primeiros bytes** de executáveis do
Windows (arquivos PE), sem executá-los. Começou com uma pergunta sobre um modelo, uma rede neural recorrente (RNN), e virou uma
investigação sobre **representação**: a mesma informação, o início do arquivo, entregue de formas diferentes a vários
algoritmos e avaliada em testes cada vez mais exigentes. O dataset principal tem 1.849 arquivos depois de retiradas as cópias,
com 20 divisões de treino e teste; os testes mais duros usam bases de outros grupos, com dezenas de milhares de arquivos.

A medida principal é a **acurácia balanceada**: a média entre a fração de ransomwares detectados e a de programas legítimos
reconhecidos. 0,5 é o que se obteria no sorteio, e 1,0 é acertar tudo.

**Em uma frase:** a forma de representar o início do arquivo pesou mais que a escolha do modelo; e os testes mais duros mostram
que parte do que os modelos aprendem é a origem dos arquivos, e não o que torna um programa um ransomware.

## 1. A RNN funciona, e por quê?

A primeira versão da RNN ficou perto do acaso: **0,634** de acurácia balanceada. Duas mudanças na entrada a levaram a
**0,941**: cada byte passou a ser um vetor aprendido (*embedding*), e não um número entre 0 e 1, e os bytes passaram a ser
lidos em blocos de 16.

{{saida:pipeline-01}}

Com os mesmos bytes, a RNN fica no nível dos outros modelos; entre RNN, GRU e Random Forest, nenhuma diferença é significativa:

{{saida:resultado-04}}

O salto não veio de uma arquitetura nova, e sim da forma de entregar os bytes à rede. Foi esse resultado que levou ao resto do
trabalho. [Seções 2 a 4 da versão completa →](completo.html#parte-i)

## 2. O que pesa mais: o modelo ou a representação?

A mesma informação chegou aos modelos de cinco formas: bytes crus, bytes como imagem, bytes alinhados, 41 campos lidos do
cabeçalho (versões, tamanhos, datas, permissões) e esses campos em sequência. **A representação pesou mais que o modelo.** Com
os mesmos bytes, trocar de modelo muda cerca de 1 ponto; com o mesmo Random Forest, trocar os bytes pelos campos rende 3,5
pontos na mesma coleta, e a diferença cresce nos testes mais difíceis:

| Acurácia balanceada | Mesma coleta | Famílias nunca vistas | Conjunto de 2024 |
|---|---|---|---|
| **Random Forest com os 41 campos** | **0,986** | **0,960** | **0,944** |
| Random Forest com os bytes | 0,951 | 0,812 | 0,866 |
| GRU com os bytes | 0,944 | 0,864 | 0,830 |
| RNN com os bytes | 0,941 | 0,838 | 0,797 |

**Por que os campos ganham?** Nos bytes crus, o mesmo campo cai em posições diferentes de um arquivo para outro, porque o
cabeçalho PE não começa sempre no mesmo lugar. Para uma árvore de decisão, que trata cada posição como uma coluna, são
informações diferentes. Alinhar os bytes pela assinatura PE põe cada campo sempre na mesma posição:

{{saida:alinhamento-01}}

- **Alinhados, os bytes chegam perto dos campos no Random Forest:** a distância cai de 3,5 para 1,1 ponto na mesma coleta e de
  16,9 para 3,3 no RanDS, uma base de outro grupo.
- **As redes recorrentes ganham pouco com o alinhamento.** O que lhes falta é receber os valores já decodificados: com os 41
  campos, uma rede simples (MLP) alcança o Random Forest na maior parte dos testes.
- **A vantagem da CNN não vem da imagem.** A CNN do grupo, que trata os bytes como uma imagem de 32 × 32, tem as maiores médias
  entre as redes, mas a mesma CNN em uma dimensão rende o mesmo. O que ajuda é a convolução, que tolera o deslocamento dos
  campos.

[Seções 5 a 9 da versão completa →](completo.html#parte-ii)

## 3. O resultado vale fora da coleta?

**Só em parte.** No teste mais fácil, as famílias de ransomware do teste também aparecem no treino. Testados sem nenhum ajuste
em arquivos reunidos por outros grupos (o RanDS e o MarauderMap com o Goodware Dataset, chamados de "outras fontes"), todos os
modelos perdem desempenho:

{{saida:236c56f1:0}}

O Random Forest com campos fica entre os melhores (0,832 no RanDS e 0,866 nas outras fontes), mas o teste mais duro mostra um
problema de todos: **os modelos aprendem também a origem dos programas legítimos.** Quando a ferramenta que compilou os
programas legítimos do teste fica fora do treino, o Random Forest com campos cai de **0,962 para 0,641**, e os modelos sobre
bytes ficam perto do acaso. Dentro de uma coleta, ransomwares e programas legítimos tendem a vir de ferramentas e épocas
diferentes, e o modelo aproveita isso.

Mais dados no treino ajudam, mas o que mais pesa é a **variedade**: com 500 programas legítimos no treino, passar de 1 para 8
origens leva o Random Forest com campos de 0,572 para 0,878; com 8 origens, passar de 500 para 4.000 programas não melhora.

[Seções 10 a 14 da versão completa →](completo.html#parte-iii)

## 4. Quais são os limites?

Vários campos do cabeçalho são ignorados pelo Windows, como a data de compilação e os nomes das seções. Copiar esses campos de
programas legítimos para o ransomware engana os modelos; no pior caso, a GRU passa de 94% para 17% de detecção:

{{saida:bf6d3971}}

- **Há uma defesa barata, mas ela não basta.** Apagar os campos editáveis de toda entrada anula esse ataque, mas um atacante que
  conhece a defesa edita outros bytes e leva o Random Forest com campos a 69% de detecção.
- **Com poucos alarmes falsos, as redes perdem muito.** Exigindo 1% de alarme falso, a RNN detecta cerca de metade dos
  ransomwares, e o Random Forest com campos quase não perde. Com ransomware raro, nenhum modelo seria utilizável com o limiar
  padrão.

[Seções 15 a 18 da versão completa →](completo.html#parte-iv)

## O que fica

- **Como os dados chegam ao modelo importa mais que qual modelo os recebe.** Posição fixa e valores decodificados explicam a
  maior parte da diferença entre as representações.
- **O teste na mesma coleta superestima os modelos.** Famílias novas, bases de outros grupos e origens novas de programas
  legítimos dizem mais sobre o uso real.
- **A diversidade das fontes de programas legítimos no treino** pesa mais que o tamanho do treino.

[Ler a versão completa →](completo.html)
