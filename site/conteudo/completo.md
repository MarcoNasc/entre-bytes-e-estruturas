---
titulo_aba: resultados completos
aviso: Esta é a versão completa, com as 50 análises, os testes estatísticos e os cuidados de cada resultado. A <a href="index.html">versão curta</a> traz só as quatro perguntas, as respostas e os números principais.
sumario: sim
---

## Como a pergunta mudou

O trabalho começou com uma pergunta sobre um modelo: **em que medida uma rede neural recorrente (RNN) convencional distingue
ransomwares de programas legítimos a partir dos 1.024 primeiros bytes de arquivos PE, e como ela se compara a classificadores
tradicionais?**

A primeira versão da RNN ficou perto do acaso (0,634 de acurácia balanceada). O que a levou a 0,941 não foi uma arquitetura
nova, e sim a forma de entregar os bytes a ela: cada byte passou a ser um vetor aprendido (*embedding*), e não um número entre
0 e 1, e os bytes passaram a ser lidos em blocos de 16. Esse resultado mudou o rumo do trabalho. A pergunta passou a ser
**quanto do desempenho depende do modelo e quanto depende de como os dados são representados**, e o experimento virou uma
investigação das representações: a mesma informação, o início do arquivo, entregue de formas diferentes a vários algoritmos e
avaliada em testes cada vez mais exigentes.

| Representação | O que o modelo recebe | Modelos testados |
|---|---|---|
| Bytes crus | os 1.024 bytes como estão no arquivo, um após o outro | RNN, LSTM, GRU, Random Forest, *boosting*, vizinhos, Transformer |
| Bytes como imagem | os mesmos bytes dispostos em 32 × 32 pixels | CNN do grupo (Xception) e uma CNN pequena |
| Bytes alinhados | os bytes deslocados para que o cabeçalho PE comece sempre na mesma posição | Random Forest, XGBoost, RNN, GRU, CNN |
| Campos interpretados | 41 valores lidos do cabeçalho: versões, tamanhos, datas, permissões | Random Forest, *boosting*, vizinhos, MLP, TabPFN, TabICL |
| Campos em sequência | os mesmos 41 campos, um por passo de uma rede recorrente | RNN e GRU |

## O estudo em quatro perguntas

Ao longo do trabalho foram feitas 50 análises. Aqui elas estão agrupadas pelas quatro perguntas que respondem:

| Parte | Pergunta | Resposta curta | Seções |
|---|---|---|---|
| I | A RNN funciona, e por quê? | Funciona depois de mudar a forma de entregar os bytes a ela (de 0,634 para 0,941), mas não se destaca dos modelos que recebem os mesmos bytes. | 2 a 4 |
| II | O que pesa mais: o modelo ou a representação? | A representação. Com 41 campos do cabeçalho, o Random Forest chega a 0,986. A vantagem vem sobretudo da posição fixa dos campos e dos valores já decodificados. | 5 a 9 |
| III | O resultado vale fora da coleta? | Só em parte. Todos os modelos perdem desempenho em dados novos, e parte do que aprendem é a origem dos programas legítimos. | 10 a 14 |
| IV | Quais são os limites? | Editar o cabeçalho engana os modelos, e, com poucos alarmes falsos, as redes perdem muito. | 15 a 18 |

## Resumo dos resultados

**Parte I. A RNN funciona, e por quê?**

1. **A RNN funciona, mas não se destaca.** Chega a 0,941 de acurácia balanceada no teste na mesma coleta, sem diferença
   significativa para a GRU (0,944) e o Random Forest (0,951) que recebem os mesmos bytes (seção 2).
2. **O que fez a RNN funcionar foi a representação.** *Embedding* dos bytes e blocos de 16 bytes melhoram o resultado de forma
   significativa, e o ganho do *embedding* não vem de ter mais parâmetros (seção 3).

**Parte II. O que pesa mais: o modelo ou a representação?**

3. **Campos interpretados superam bytes crus.** O mesmo Random Forest, com 41 campos do cabeçalho, chega a 0,986 no teste na
   mesma coleta e a 0,944 em 2024. Trocar a representação rendeu mais que trocar o algoritmo (seção 5).
4. **Boa parte dessa vantagem é de posição.** Nos bytes crus, o mesmo campo muda de lugar de um arquivo para outro. Alinhar os
   bytes pela assinatura PE fecha a maior parte da distância para os campos nas árvores, mas ajuda pouco as redes recorrentes
   (seção 6). Em análises posteriores ao TCC, o ganho grande se repetiu em todos os modelos que tratam cada byte como uma coluna,
   inclusive o TabPFN e o TabICL, e foi pequeno em todas as outras redes (seção 9).
5. **A desvantagem das redes vinha da entrada.** Uma rede simples (MLP) sobre os campos alcança o Random Forest na maior parte
   dos testes (seção 7). Com os mesmos bytes crus, a MLP fica no nível da GRU (seção 9). Ler os campos em sequência, com uma RNN, não acrescenta nada: a ordem dos campos não importa (seção 9).
6. **A vantagem da CNN não vem da imagem.** A mesma CNN em uma dimensão rende o mesmo que em duas; o que a ajuda é a convolução,
   que tolera o deslocamento dos campos (seção 8).
7. **O cabeçalho basta.** Características do arquivo inteiro (entropia, DLLs importadas, opcodes) não superam os campos do
   cabeçalho (seção 9).

**Parte III. O resultado vale fora da coleta?**

8. **O teste na mesma coleta é otimista.** Com famílias nunca vistas e no conjunto de 2024, todos os modelos perdem desempenho
   (seção 10). As direções das conclusões sobre representação se mantêm com famílias novas, mas quase sem significância
   estatística (seção 14).
9. **Em dados de outros grupos, todos perdem desempenho.** O Random Forest com campos fica entre os melhores: 0,832 no RanDS e
   0,866 no MarauderMap com o Goodware Dataset. Os modelos também acusam outros tipos de malware (seção 11).
10. **Mais dados ajudam, mas não resolvem tudo.** Treinar também com o RanDS leva a RNN de 0,65 para 0,84 em fontes fora do
    treino. Famílias nunca vistas continuam bem mais difíceis, e o ganho de acrescentar arquivos diminui rápido (seção 12).
11. **Os modelos aprendem também a origem dos programas legítimos.** Quando a ferramenta que compilou os programas legítimos do
    teste também fica fora do treino, o Random Forest com campos cai de 0,962 para 0,641 e os modelos sobre bytes ficam perto do
    acaso. Com mais origens no treino (RanDS), a queda é menor, e variedade de origens vale mais que quantidade de arquivos
    (seção 13). As CNNs também caem (seção 13).

**Parte IV. Quais são os limites?**

12. **Dá para enganar os modelos editando o cabeçalho.** No pior ataque testado, a GRU passa de 94% para 17% de detecção. Apagar
    os campos editáveis anula esse ataque, mas um atacante que conhece a defesa leva o Random Forest com campos a 69% (seção 15).
    Alinhar os bytes torna as árvores mais resistentes a esse ataque, mas não a GRU (seção 17).
13. **Com poucos alarmes falsos, as redes perdem muito.** Exigindo 1% de alarme falso, a RNN detecta cerca de metade dos
    ransomwares, e o Random Forest com campos quase não perde. Com ransomware raro, nenhum modelo seria utilizável com o limiar
    padrão (seção 16).

**Em uma frase:** nestes dados, a forma de representar o início do arquivo pesou mais que a escolha entre RNN, GRU, CNN ou
Random Forest; e os testes mais duros mostram que parte do que os modelos aprendem é a origem dos arquivos, e não o que torna um
programa um ransomware.

*As tabelas e figuras desta página vêm das métricas e previsões salvas pelo experimento; nada é treinado de novo aqui.*

## Como ler esta página

**Como está organizado.** Depois dos dados e do protocolo (seção 1), a página segue as quatro perguntas da tabela acima, uma
por parte. Cada parte abre com a pergunta e a resposta, segue com as seções principais e termina com **outras análises**:
verificações que confirmam ou detalham o resultado sem mudar a conclusão. Essas análises ficam recolhidas;
basta clicar no título para abrir.

Cada seção principal começa com a pergunta, o motivo de fazê-la e uma **resposta curta**. Depois vêm as tabelas e figuras e, no fim, o que
o resultado quer dizer.

**Medidas**
- **Acurácia balanceada:** a média entre a fração de ransomwares detectados e a fração de programas legítimos reconhecidos como
  legítimos. 0,5 é o que se obteria no sorteio e 1,0 é acertar tudo. É usada porque as duas classes têm tamanhos diferentes.
- **AUC:** a probabilidade de o modelo dar nota maior a um ransomware sorteado do que a um programa legítimo sorteado. Não
  depende do limiar de decisão: mede se o modelo ordena bem os arquivos.
- **Detecção** (*recall*): a fração de ransomwares acusados. **Alarme falso** (falso positivo): a fração de programas legítimos
  acusados por engano.
- **Pontos:** as diferenças são dadas em pontos percentuais. De 0,941 para 0,951 é 1,0 ponto.

**Testes, do mais fácil ao mais difícil**
- **Mesma coleta:** 15% do dataset separados para teste; as famílias de ransomware do teste também aparecem no treino.
- **Famílias nunca vistas:** famílias inteiras ficam fora do treino.
- **Conjunto de 2024:** outro dataset do mesmo grupo de pesquisa, com 15 famílias novas.
- **RanDS** e **MarauderMap + Goodware** (também chamado de "outras fontes"): arquivos coletados por outros autores.

**Estatística**
- **p (Holm):** o valor p, ajustado para o número de comparações feitas ao mesmo tempo. Abaixo de 0,05, a diferença é chamada
  de **significativa**: é maior do que o esperado só pela variação entre as divisões dos dados. Nas tabelas, ela aparece em
  negrito; nos gráficos de intervalos, em azul.
- **Fundo verde:** nas tabelas de desempenho, marca o melhor valor de cada coluna (o maior; ou o menor, quando a coluna mede
  erro, como o alarme falso). Em "antes → depois", conta o depois.

**Gráficos**

A maior parte dos resultados aparece em gráfico, com a tabela dos números exatos recolhida logo abaixo ("Ver a tabela com
os números"). Passe o mouse ou toque num ponto ou numa célula para ver o número exato. São três tipos:
- **Intervalos:** cada linha é uma comparação. O ponto é a diferença e a barra, o IC 95%; a linha vertical marca o zero.
  **Ponto azul cheio** = diferença significativa; **cinza vazado** = não significativa. Barra que cruza o zero quer dizer que
  os dados não apontam um vencedor.
- **Mapa de calor:** a cor de cada célula mostra a acurácia; quanto mais forte o azul, maior. A escala vale só para aquela figura.
  Em negrito, o melhor de cada coluna.
- **Halteres:** a seta vai do resultado antes (cinza) ao depois (laranja); a legenda de cada figura diz o que mudou.
- **IC 95%:** a faixa de valores plausíveis para a diferença. Se inclui o zero, os dados não permitem dizer qual modelo é melhor.
- **"Sem diferença significativa" não quer dizer "iguais".** Quer dizer só que não há evidência para apontar um vencedor.
- Várias análises registraram a **previsão antes de rodar**; quando isso não aconteceu, o texto avisa.
- **Análises posteriores ao TCC.** Três subseções, marcadas como posteriores, foram feitas em dezembro de 2026, depois de o texto
  do TCC estar fechado e de conhecidos os demais resultados, para completar as combinações de modelo e entrada que faltavam. As
  comparações e as previsões foram fixadas antes de rodar, mas elas não estão no TCC.

## 1. Dados e protocolo

**O que é analisado.** PE é o formato dos programas executáveis do Windows (`.exe`, `.dll`). O início do arquivo guarda o
cabeçalho DOS, a assinatura `PE` e os cabeçalhos que dizem ao Windows como carregar o programa: para que processador ele foi
compilado, com que ferramenta, que permissões pede e onde ficam as suas partes (seções). O trabalho olha só os 1.024 primeiros
bytes, sem executar o programa: é uma **análise estática**.

| Item | O que foi feito |
|---|---|
| Dataset | *Ransomware PE Header Feature Dataset*: 2.157 arquivos, 25 famílias de ransomware |
| Limpeza | Remoção de 308 cabeçalhos repetidos (301 de ransomware). Ficam **1.849**: 1.127 goodwares e 722 ransomwares |
| Entrada | Os 1.024 primeiros bytes, com *embedding* de 8 dimensões e blocos de 16 bytes (64 passos) |
| Divisão | 70% treino, 15% validação, 15% teste, estratificada e repetida com **20 sorteios diferentes** |
| Referências | Regressão logística e Random Forest, com os mesmos bytes e as mesmas divisões |
| Métricas | **Acurácia balanceada** (média dos acertos em cada classe; 0,5 é o acaso) e AUC-ROC |
| Testes estatísticos | t pareado com a correção de Nadeau e Bengio (2003) e ajuste de Holm, nível de 0,05 |

Sem retirar as cópias, parte do teste seria de arquivos já vistos no treino, e todas as métricas ficariam infladas.

Os modelos são avaliados em **três testes**, do mais fácil ao mais exigente:

1. **Teste na mesma coleta:** os 15% separados. As famílias do teste também aparecem no treino.
2. **Famílias nunca vistas:** famílias inteiras ficam fora do treino (validação cruzada, 25 rodadas).
3. **Conjunto de 2024:** 394 arquivos de outro dataset do grupo, com 15 famílias novas. Nada foi ajustado com ele.

**Por que três testes.** Um modelo pode acertar o teste por reconhecer arquivos parecidos com os do treino, e não por ter
aprendido algo geral. Cada teste tira do treino um pouco mais do que se parece com o teste. Se o resultado cai muito do primeiro
para o terceiro, o primeiro superestimava o modelo. A Parte III acrescenta testes ainda mais duros, com dados de outros grupos e
com a origem dos programas legítimos fora do treino.

<div id="parte-i"></div>

# Parte I. A RNN funciona, e por quê?

**A pergunta.** É a pergunta com que o trabalho começou: uma RNN convencional, lendo os 1.024 primeiros bytes, distingue
ransomwares de programas legítimos? E como ela se compara a modelos que recebem os mesmos bytes?

**A resposta.** Funciona, mas não se destaca. A primeira versão ficou perto do acaso (0,634 de acurácia balanceada); com
*embedding* dos bytes e leitura em blocos de 16, chegou a 0,941, no nível da GRU (0,944) e do Random Forest com os mesmos bytes
(0,951). O salto veio da forma de entregar os bytes à rede, e não de uma arquitetura nova, e foi esse resultado que levou às
Partes II a IV.

**Nesta parte:** a comparação (seção 2) e o que fez a RNN funcionar (seção 3). A seção 4 reúne as análises de apoio.

## 2. A RNN se compara aos outros modelos?

**Por que esta pergunta.** É a pergunta original do trabalho. Para saber se a RNN é boa, ela precisa ser comparada a modelos que
recebem exatamente a mesma entrada, nas mesmas divisões: duas redes recorrentes mais elaboradas (LSTM e GRU, que têm mecanismos
para guardar informação por mais passos), uma regressão logística (um modelo linear simples) e um Random Forest (um conjunto de
árvores de decisão).

**Resposta curta:** sim, no teste na mesma coleta. Média ± desvio-padrão das 20 divisões:

{{tabela:0}}

**As diferenças são maiores que o ruído?** Comparações de acurácia balanceada definidas antes do teste:

{{tabela:1}}

Nenhuma é significativa, nem nesta métrica nem na AUC. Isso **não prova que os modelos são iguais**: só não há evidência para apontar um vencedor. O
indício mais forte é a AUC do Random Forest, 2,0 pontos acima da RNN (p = 0,056).

**Em resumo.** Com os mesmos bytes, trocar a RNN por uma GRU ou por um Random Forest muda o resultado em cerca de 1 ponto, menos do
que ele varia de uma divisão para outra. A RNN, depois de ajustada, responde à pergunta original: ela funciona, mas não se
destaca.

## 3. O que fez a RNN funcionar?

**Por que esta pergunta.** A primeira versão da RNN ficou perto do acaso: cerca de 0,63 de acurácia balanceada. Ela lia um
byte por passo, como um número entre 0 e 1, numa sequência de 1.024 passos. Várias mudanças a levaram a 0,94. Para saber quais
importaram, a análise parte da configuração final e desfaz **uma decisão por vez**: se desfazer uma decisão derruba o
resultado, ela era importante.

**O que cada decisão muda.**
- **_Embedding_:** cada um dos 256 valores possíveis de um byte vira um vetor de 8 números aprendido no treino. Lido como
  número, o byte 65 parece "vizinho" do 66, o que não faz sentido para um código ou um conjunto de *flags*; com o *embedding*,
  a rede aprende o que cada valor significa.
- **Blocos de 16 bytes:** a rede lê 16 bytes por passo. A sequência cai de 1.024 para 64 passos, e a informação do início do
  arquivo não precisa atravessar mil passos para pesar na decisão.
- **Média dos passos:** a decisão usa a média das saídas de todos os passos, e não só a do último.
- **Corte do gradiente** (*clipping*): limita o tamanho de cada ajuste dos pesos, para o treino não divergir.

**A configuração final.** O caminho de um arquivo pela rede, com o tamanho dos dados depois de cada etapa:

{{figura:pipeline}}

O *embedding* troca cada byte por 8 números; os blocos juntam 16 bytes por passo (16 × 8 = 128 números); a camada recorrente lê
os 64 passos e devolve 64 números por passo; a média resume os 64 passos num só vetor; e a camada final dá a probabilidade de o
arquivo ser ransomware.

**Desfazendo uma decisão por vez** (acurácia balanceada):

{{tabela:2}}

*Embedding*, blocos e média dos passos melhoram a RNN de forma significativa. O ganho do clipping não foi demonstrado.

**Em outras palavras:** o salto da RNN não veio de uma arquitetura nova, mas da forma como os bytes chegam até ela. Foi esse
resultado que levou o trabalho a investigar a representação dos dados, na Parte II.

## 4. Outras análises da Parte I

Análises de apoio às seções 2 e 3: detalham ou confirmam o resultado sem mudar a conclusão. Na versão em página, cada uma está
recolhida; clique no título para abrir.

:::detalhe

### Onde os modelos erram
Cada quadro mostra a porcentagem de cada classe real e, entre parênteses, o número médio de arquivos por divisão (169 goodwares e 109
ransomwares). A diagonal são os acertos. O Random Forest com campos é explicado na seção 5.

{{grafico:matriz_confusao}}

:::

:::detalhe

### Treinamento das redes
A linha é a mediana das 20 divisões e a faixa vai do percentil 10 ao 90. A loss de treino continua caindo depois que a de validação
estabiliza, sinal de *overfitting*. Por isso o treino para cedo e usa a melhor época da validação.

{{grafico:curvas_loss}}

:::

:::detalhe

### O ganho do *embedding* vem de ter mais parâmetros?
**Não.** Sem *embedding*, a RNN também fica menor. Por isso, as duas representações foram comparadas com números parecidos de parâmetros. Cada ponto
claro é uma divisão; o ponto cheio e a barra são a média e o desvio-padrão.

{{grafico:embedding_capacidade}}

{{tabela:3}}

:::

:::detalhe

### Outras arquiteturas: BiLSTM, BiGRU, IRNN e Transformer
Também foram testadas outras quatro arquiteturas: BiLSTM, BiGRU, IRNN e um Transformer pequeno. **Nenhuma superou de forma significativa a rede com que foi comparada.** Uma busca de hiperparâmetros
com o mesmo número de tentativas por modelo (RNN, GRU, IRNN e Transformer) elevou as médias, mas não mudou essa conclusão.

{{tabela:4}}

:::

<div id="parte-ii"></div>

# Parte II. O que pesa mais: o modelo ou a representação?

**A pergunta.** Se a forma de entregar os bytes mudou tanto a RNN, quanto do desempenho de qualquer modelo depende da
representação? Nesta parte, a mesma informação, o início do arquivo, chega aos modelos como bytes crus, campos interpretados,
bytes alinhados, imagem e campos em sequência.

**A resposta.** A representação. Com os mesmos bytes, trocar de modelo muda cerca de 1 ponto; com o mesmo Random Forest, trocar
os bytes por 41 campos interpretados rende 3,5 pontos na mesma coleta (0,986) e muito mais fora dela. Duas razões explicam a
maior parte: a **posição** (nos bytes crus, o mesmo campo muda de lugar de um arquivo para outro, e alinhar os bytes resolve
isso nas árvores) e a **decodificação** (com os campos já lidos, uma rede simples alcança o Random Forest na maior parte dos
testes). A vantagem da CNN vem da convolução, que tolera o deslocamento, e não da imagem.

**Nesta parte:** seções 5 a 8. A seção 9 reúne as análises de apoio, entre elas outros algoritmos, a ordem
dos campos e o arquivo inteiro.

## 5. Bytes crus ou campos interpretados?

**Por que esta pergunta.** Com bytes crus, o modelo precisa descobrir sozinho onde está cada informação e o que cada valor
quer dizer. A alternativa é fazer esse trabalho antes: ler o cabeçalho com um programa (um *parser*) e entregar ao modelo os
valores já interpretados, um em cada coluna. É a primeira comparação de representações do trabalho.

**Resposta curta:** os campos são melhores para o Random Forest. Em vez dos bytes, ele recebe 41 campos lidos dos mesmos 1.024 bytes: versões, datas, tamanhos,
permissões, diretórios e seções.

{{tabela:5}}

Comparações no teste na mesma coleta e com famílias nunca vistas:

**Mesma coleta**

{{tabela:6}}

**Famílias nunca vistas**

{{tabela:7}}

- **A representação pesou mais que a escolha do modelo**, mas não independe do algoritmo: com os campos, *boosting* e vizinhos não
  alcançam o Random Forest fora da coleta (seção 9). Trocar bytes por campos rende 3,5 pontos no teste na mesma coleta; trocar de modelo, com os mesmos
  bytes, cerca de 1.
- **O ganho é maior nos testes difíceis.** Uma explicação provável é que cada campo está sempre na mesma coluna, enquanto os bytes mudam de posição de um arquivo
  para outro.
- **O viés de origem continua.** A última coluna do primeiro gráfico usa modelos treinados só com goodwares do Windows e testados com os de outras fontes. Todos ficam perto do
  acaso.

**Cuidado:** nesta análise, nenhuma rede recebeu os campos; as seções 7 e 9 fazem esse teste. Além disso, a
exploração dos dados já tinha indicado a direção do resultado.

**Em resumo.** Com o mesmo algoritmo, trocar a representação rendeu mais do que trocar o algoritmo com a mesma representação. Esse
é o resultado central do trabalho, e as seções 6 a 9 investigam de onde ele vem.

## 6. Por que os campos ganham? A posição dos bytes

**Por que esta pergunta.** A seção 5 mostrou que os campos superam os bytes, mas não por quê. Há duas explicações possíveis:
(1) **posição:** cada campo está sempre na mesma coluna, enquanto nos bytes crus o mesmo campo muda de lugar de um arquivo para
outro; (2) **decodificação:** os campos trazem valores já lidos, que o modelo não precisa aprender a interpretar. Esta seção
testa a primeira; a seção 7, a segunda.

**Resposta curta:** nas árvores, a posição explica a maior parte. Alinhar os bytes pela assinatura PE fecha a maior parte da
distância para os campos no Random Forest, mas ajuda pouco as redes recorrentes.

Nos bytes brutos, a posição de cada campo depende de `e_lfanew` (de 64 a 512 no dataset, até 752 nas bases externas): o mesmo campo
cai em colunas diferentes. É como receber formulários em que cada pessoa começou a escrever numa linha diferente: alinhar é
recortar cada formulário a partir do título, para que a mesma resposta caia sempre na mesma linha. **Alinhado:** área DOS completada com zeros até 512 bytes, seguida de 768 bytes a partir da assinatura
PE. **Só PE:** só esses 768 bytes. Nada é decodificado.

{{figura:alinhamento}}

Na figura, dois arquivos hipotéticos com o cabeçalho PE em posições diferentes (128 e 240, valores comuns no dataset). O traço
vermelho é o mesmo campo, o ponto de entrada do programa. (a) Nos bytes crus, ele cai na posição 168 num arquivo e na 280 no outro:
para uma árvore, que trata cada posição como uma coluna, são informações diferentes. (b) Depois do alinhamento, cai na posição 552
nos dois.

Resultados nas árvores:

{{tabela:8}}

{{tabela:9}}

Nas **redes recorrentes**, com a configuração proposta e as referências sobre bytes brutos treinadas na mesma rodada (CPU):

{{tabela:10}}

{{tabela:11}}

- **Nas árvores, o desalinhamento explica boa parte da fraqueza dos bytes:** alinhar rende de 2 a 3 pontos na mesma coleta e de 13
  a 18 no RanDS, e a distância para os campos cai de 3,5 para 1,1 ponto na mesma coleta e de 16,9 para 3,3 no RanDS. Revê a seção 5:
  "campos são melhores que bytes" vale para bytes desalinhados.
- **Nas redes recorrentes, o ganho é bem menor** (sobretudo no MarauderMap + Goodware), e a GRU alinhada fica de 3 a 12 pontos
  abaixo do Random Forest com campos. Explicação compatível, não testada: a rede aplica os mesmos pesos a cada bloco e já tolera
  em parte a mudança de posição; o que lhe falta é decodificar os valores.

**Em resumo.** Nas árvores, grande parte da vantagem dos campos é de posição: alinhar os bytes resolve a maior parte dela. As
redes recorrentes, que já toleram em parte o deslocamento, precisam de outra coisa, e a seção 7 testa o quê. Na seção 9, uma
verificação confirma que o ganho vem de alinhar, e não dos bytes que o alinhamento descarta, e outra junta campos e bytes
alinhados.

## 7. Uma rede neural sobre os campos alcança o Random Forest?

**Por que esta pergunta.** Até aqui, só árvores e outros algoritmos clássicos tinham recebido os campos. Se uma rede neural com
os mesmos campos alcançar o Random Forest, a desvantagem das redes vinha da entrada, e não de serem redes.

**Resposta curta:** sim, exceto no MarauderMap + Goodware.

MLP sobre os 41 campos (e os 35 sem os campos de origem), com transformação por quantis e 4 configurações escolhidas na validação.

{{tabela:12}}

{{tabela:13}}

- **Com a mesma entrada, a rede alcança o Random Forest** na mesma coleta, em 2024 e no RanDS, e supera a GRU sobre bytes por 3 a
  11 pontos: a desvantagem das redes vinha da entrada.
- **No MarauderMap + Goodware, a MLP desaba (0,687);** sem os campos de origem, a perda para o Random Forest cai de 17,9 para 7,3
  pontos. Ela se apoia ainda mais que o *boosting* nos campos que mudam de uma coleta para outra.

**Em resumo.** Com os campos, uma rede simples alcança o Random Forest na maior parte dos testes: o que faltava às redes era
receber os valores decodificados. Ler os campos em sequência, com uma RNN, não acrescenta nada, porque a ordem dos campos não
importa (seção 9).

## 8. A CNN do grupo supera as redes recorrentes, e por quê?

**Por que esta pergunta.** O mesmo grupo de pesquisa já tinha publicado uma CNN para este dataset. Ela é a referência mais
próxima e usa outra representação dos mesmos bytes: uma imagem, em vez de uma sequência.

**Resposta curta:** em média, sim. A CNN (*Xception ColSeq*, Moreira, Moreira e Sales Jr., 2023) transforma os mesmos 1.024 bytes
em uma imagem colorida de 32 × 32 pixels. Ela foi reimplementada a partir do artigo e treinada nas mesmas amostras e divisões, com o
critério de parada do TCC. A figura também traz dois testes feitos depois: uma **CNN pequena**, com tamanho parecido com o das
redes recorrentes, e as redes recorrentes com **duas convoluções antes da parte recorrente**.

Cada ponto claro é uma rodada; o ponto cheio e a barra são a média e o desvio-padrão.

{{grafico:comparacao_cnn}}

{{tabela:14}}

### A vantagem da CNN vem da imagem?

**O que se quer saber.** A CNN do grupo transforma os bytes numa imagem de 32 × 32 pixels. Duas explicações para ela ir melhor
que as redes recorrentes: (a) a **imagem**, que põe lado a lado bytes que estão a 32 posições de distância no arquivo; (b) a
**convolução**, que aplica o mesmo filtro em todas as posições e por isso tolera que um campo apareça um pouco antes ou depois.

**Como foi testado.** A mesma CNN pequena em duas versões, com o mesmo número de parâmetros: 2D (imagem) e 1D (sequência).
A 2D é a própria CNN pequena da figura anterior, treinada de novo nesta análise; por isso as médias diferem em até 0,2 ponto.
Três testes, com 20 divisões:
- **T1:** CNN 1D contra CNN 2D sobre os bytes crus. Se a imagem importa, a 2D deve ganhar.
- **T2:** as duas com os bytes alinhados (seção 6). Se a convolução já compensa o deslocamento, alinhar deve ajudar a CNN menos
  do que ajuda o Random Forest.
- **T3:** as posições dos bytes trocadas por uma permutação fixa, a mesma em todos os arquivos. O Random Forest trata cada
  posição como uma coluna isolada e não deve mudar; uma rede que depende de bytes vizinhos deve perder.

Acurácia balanceada (média de 20 divisões) e, em seguida, as 12 comparações fixadas antes de rodar:

{{tabela:15}}

{{tabela:16}}

**O que isso quer dizer.**
- **T1: a imagem não é a causa.** A CNN 1D rende o mesmo ou mais que a 2D (+4,9 pontos no RanDS) e fica acima da GRU no RanDS e
  nas outras fontes.
- **T2: a convolução já compensa boa parte do deslocamento.** Alinhar ajuda a CNN bem menos do que ajuda o Random Forest.
- **T3: as redes dependem da vizinhança dos bytes.** Trocar as posições não muda o Random Forest e derruba as redes, de 2 a 15
  pontos.
- Os efeitos são maiores nos conjuntos mais difíceis (RanDS e outras fontes). Na mesma coleta, perto do teto, a CNN 1D e a 2D
  não se distinguem.

**Em resumo.** A CNN tem as maiores médias entre as redes, sobretudo em 2024, e uma versão 600 vezes menor rende quase o mesmo.
O que lhe dá vantagem é o formato dos dados e a forma como o modelo o lê, e não a imagem em si: árvores precisam que cada
campo esteja na mesma coluna; redes convolucionais toleram o deslocamento, mas dependem da vizinhança. As comparações
estatísticas e a reprodução do artigo estão na seção 9.

## 9. Outras análises da Parte II

Análises de apoio às seções 5 a 8. Entre elas, os outros algoritmos mostram que a conclusão não depende do
Random Forest: com bytes, os algoritmos clássicos e os modelos pré-treinados ficam no mesmo patamar; com campos, o Random Forest é
o mais estável fora da coleta. A escolha do algoritmo pesa menos que a representação, mas não é indiferente. Na versão em página,
cada análise está recolhida; clique no título para abrir.

:::detalhe

### Em que partes do arquivo os modelos se apoiam?

**Por que esta pergunta.** Saber em que trecho do arquivo o modelo se apoia ajuda a entender o que ele aprendeu e se isso faz
sentido para o problema.

**Como ler.** O painel (a) mostra que parte do formato PE ocupa cada posição; as faixas inclinadas existem porque o cabeçalho começa em lugares diferentes.
O (b) mostra o peso de cada byte no Random Forest. Os painéis (c) a (e) mostram quanto a AUC cai ao embaralhar um bloco de 16 bytes entre os arquivos de teste: quanto
maior a barra, mais o modelo depende daquele trecho.

{{grafico:importancia_bytes}}

- **RNN e GRU se concentram no cabeçalho opcional,** que guarda versões, tamanhos e permissões.
- **O Random Forest distribui a decisão:** nenhum bloco sozinho custa mais de 0,2 ponto de AUC.
- **O fim da janela quase não é usado.** Cortar a entrada para 704 bytes também não mudou o desempenho das redes de forma significativa.

Uma barra pequena não quer dizer que o trecho é inútil: há informação repetida, e o modelo pode compensar um trecho com outro.

**Em resumo.** Os modelos se apoiam sobretudo no cabeçalho opcional, a parte com versões, tamanhos e permissões. São justamente
esses valores que a seção 5 entrega já interpretados.

:::

:::detalhe

### CNN: comparações estatísticas e reprodução do artigo

**As diferenças da CNN são maiores que o ruído?** Comparações definidas antes do teste, com o critério de parada do TCC:

**Mesma coleta, acurácia balanceada**

{{tabela:17}}

**Mesma coleta, AUC**

{{tabela:18}}

**Famílias nunca vistas, acurácia balanceada**

{{tabela:19}}

**Famílias nunca vistas, AUC**

{{tabela:20}}

**Conjunto de 2024** (IC 95% da diferença, *bootstrap* por família)

{{tabela:21}}

#### O resultado do artigo se repete?
O artigo publica 98,20% de acurácia neste dataset, com 10 partes estratificadas e sem dizer se retirou as cópias. A tabela repete
esse protocolo (3 repetições de 10 partes, critério de parada do artigo) com e sem as cópias:

{{tabela:22}}

- **A reimplementação repete o artigo.** Com as cópias, a CNN fica a cerca de 0,1 ponto da acurácia e do F1 publicados. O artigo não informa
  se retirou as cópias, e elas pesam: com elas, 37% dos ransomwares de teste têm uma cópia idêntica no treino.
- **A CNN tem as maiores médias em todos os testes.** No teste na mesma coleta, a vantagem é significativa em AUC contra RNN e GRU, mas não em
  acurácia balanceada. Em 2024, os intervalos contra RNN, GRU e Random Forest com bytes excluem o zero. Com famílias novas, nada é
  significativo.
- **O tamanho não explica quase nada da vantagem.** A CNN pequena tem 35 mil parâmetros, 600 vezes menos que a Xception, e fica a
  menos de 1 ponto dela no teste na mesma coleta e com famílias novas. A Xception só se destaca em 2024, por 1,5 a 5,7 pontos.
- **As convoluções ajudam as redes recorrentes.** Com duas convoluções na entrada, as três ganham de 0,5 a 4,4 pontos, mas só
  Convoluções + LSTM contra a LSTM é significativa no teste na mesma coleta (2,8 pontos, p = 0,023). Elas continuam abaixo da CNN.
- **A média das previsões não ajuda.** Juntar a CNN com uma rede recorrente não supera a CNN sozinha de forma significativa.

**Cuidado:** isso não mostra que "imagem é melhor que sequência". A rede com convoluções na entrada lê a sequência e fica perto da CNN
pequena; a vantagem parece vir das convoluções. O Random Forest com campos (seção 5) continua com médias maiores que a CNN. A
seção 8 testa isso diretamente: a mesma CNN em uma dimensão rende o mesmo que em duas.

:::

:::detalhe

### Olhar o arquivo inteiro ajuda?

**Por que esta pergunta.** O trabalho olha só o início do arquivo. Se o resto do arquivo trouxesse muita informação útil, esse
recorte seria a principal limitação.

**Resposta curta:** não, nestes dados. O conjunto de 2024 traz características que os autores calcularam sobre o **arquivo
inteiro**, também para as amostras do dataset original: entropia de cada seção, DLLs importadas e sequências de instruções (n-gramas
de opcodes). O mesmo Random Forest foi treinado com cada grupo, nas mesmas amostras e nos mesmos testes da seção 5.

{{tabela:23}}

Comparações definidas antes do teste. "Arquivo inteiro sem nomes de seção" tira as 147 colunas de entropia por nome de seção, que
poderiam identificar famílias e empacotadores:

**Mesma coleta, acurácia balanceada**

{{tabela:24}}

**Famílias nunca vistas, acurácia balanceada**

{{tabela:25}}

**Conjunto de 2024** (IC 95% da diferença, *bootstrap* por família)

{{tabela:26}}

- **O arquivo inteiro não acrescenta nada aos campos do cabeçalho.** Empata no teste na mesma coleta, fica abaixo em média com famílias novas
  e perde em AUC no conjunto de 2024. Os 84 campos calculados pelos autores dão o melhor resultado em 2024 (0,967).
- **Isso apoia o escopo do TCC.** O que separa ransomware de goodware nestes dados já está no cabeçalho. O que as redes perdem para o
  Random Forest com campos vem da forma de ler os bytes, não da falta do resto do arquivo.
- **O atalho dos nomes de seção não se confirmou:** retirá-los muda menos de 1 ponto.
- **O viés de origem continua.** Treinado só com goodwares do Windows, o modelo com tudo cai para 0,513 diante de goodwares de outras
  fontes. Só as DLLs escapam em parte (0,746).

**Cuidado:** os autores escolheram as seções, as DLLs e os 1.000 n-gramas usando também as amostras de teste, o que, se algo,
favorece o arquivo inteiro. Só o Random Forest foi testado; nenhuma rede recebeu essas colunas.

**Em resumo.** Para estes dados, olhar só o início do arquivo não é o que limita os modelos.

:::

:::detalhe

### Campos e bytes alinhados juntos

O Random Forest recebe os 41 campos e os bytes alinhados ao mesmo tempo:

{{tabela:27}}

- **Juntar campos e bytes alinhados** ajuda no MarauderMap + Goodware e piora o Random Forest em 2024: nenhuma representação é a
  melhor em todos os conjuntos.

:::

:::detalhe

### A ordem dos campos importa para uma rede recorrente?

**O que se quer saber.** Uma RNN é feita para sequências: lê um elemento por vez e guarda uma memória do que já viu. Se houver algo
útil na ordem em que os campos aparecem no cabeçalho, uma RNN que os recebe um por passo deveria superar a MLP da seção 7, que vê
todos os campos de uma vez, sem ordem.

**Como foi testado.** RNN e GRU recebem os 41 campos, um por passo, na ordem do cabeçalho. O controle é a mesma rede com os campos
embaralhados numa ordem aleatória fixa. Se a ordem real ajudar, ela deve ficar acima da embaralhada. A previsão, registrada antes
de rodar, era de que não haveria diferença. Acurácia balanceada, média de 20 divisões:

{{tabela:28}}

{{tabela:29}}

**O que isso quer dizer.**
- **A previsão se confirmou.** Com a ordem real ou embaralhada, a rede rende o mesmo, exceto em 2024, onde a GRU com a ordem real
  fica 3,5 pontos **abaixo** da embaralhada.
- **A GRU com campos não supera a MLP** com os mesmos campos, e fica 6,0 pontos abaixo dela em 2024.
- **Os campos ainda ajudam a GRU** em relação aos bytes crus (+2,8 pontos na mesma coleta e +10,3 no RanDS), mas ela fica abaixo
  do Random Forest com campos. No MarauderMap + Goodware, os campos atrapalham, porque carregam as marcas de origem.

**Em resumo:** ler os campos em sequência não acrescenta informação. O que ajuda as redes é receber valores decodificados, e não a
recorrência.

:::

:::detalhe

### O ganho do alinhamento vem dos bytes que ele descarta?

**O que se quer saber.** A entrada alinhada guarda 768 bytes a partir da assinatura PE. Na maioria dos arquivos, isso deixa de fora
o fim da janela de 1.024 bytes. Se esses bytes atrapalhassem o modelo, parte do ganho do alinhamento viria de descartá-los, e não
de alinhar.

**Como foi testado.** Os bytes crus, **sem alinhar**, com zeros exatamente nas posições que o alinhamento descartaria. Se o
descarte explicasse o ganho, essa entrada deveria render perto da alinhada. A tabela mostra a diferença para os bytes crus, em
pontos de acurácia balanceada (média de 20 divisões; análise descritiva, feita depois de conhecido o resultado do alinhamento).

{{tabela:30}}

**O que isso quer dizer.** Zerar os bytes descartados não muda nada (de −0,4 a 0,0 ponto), enquanto alinhar rende de 1,8 a 17
pontos. O ganho do alinhamento vem de pôr cada campo no mesmo lugar, e não de jogar bytes fora.

:::

:::detalhe

### O alinhamento ajuda os outros modelos?

*Análise posterior ao TCC.*

**O que se quer saber.** Até aqui, os bytes alinhados tinham sido dados só ao Random Forest, ao XGBoost, à RNN, à GRU e às duas
CNNs pequenas. A explicação para o ganho grande das árvores era que elas tratam cada posição como uma coluna. Se for isso, o ganho
deveria aparecer nos outros modelos que fazem o mesmo, e ser pequeno nas outras redes. A MLP também nunca tinha recebido bytes
crus, e por isso a comparação entre a MLP com campos e a GRU com bytes mudava o modelo e a entrada ao mesmo tempo.

**Como foi testado.** Os bytes alinhados em todos os modelos que faltavam, nos cinco testes de sempre, com a configuração de cada
um sem ajuste. No RanDS, o TabPFN tem 5 divisões, como com os bytes crus. Média de 20 divisões (25 rodadas nas famílias nunca
vistas), **bytes crus → alinhados**.

**Modelos que tratam cada posição como uma coluna:**

{{tabela:83}}

**Redes:**

{{tabela:84}}

**A MLP com as três entradas, ao lado da GRU com bytes crus:**

{{tabela:85}}

**O que isso quer dizer.**
- **Nos modelos que leem por coluna, alinhar ajuda sempre.** A média sobe em todos os modelos e testes. No RanDS, o ganho vai de
  2,9 pontos (5 vizinhos) a 18,0 (HistGradientBoosting); o TabPFN e o TabICL ganham como as árvores, cerca de 13 pontos. Nas
  análises novas, a significância aparece sobretudo no RanDS e na mesma coleta; com famílias nunca vistas, só no TabICL.
- **Nas redes, ajuda pouco.** Nas redes testadas agora, o ganho no RanDS vai de 0,6 a 5,4 pontos; é significativo na CNN do grupo,
  na BiGRU e nas médias da CNN com a RNN e com a LSTM. No MarauderMap + Goodware, é significativo na LSTM, na BiLSTM e na BiGRU. Em
  algumas redes, a média cai um pouco em um teste, sem significância.
- **Com os mesmos bytes crus, a MLP fica no nível da GRU** (0,945 e 0,946 na mesma coleta). Com os campos, chega a 0,980, acima
  dela em quatro testes. A vantagem da MLP sobre a GRU vem da entrada, e não de ela ser outra rede.
- **Novas maiores médias.** No RanDS, o HistGradientBoosting alinhado (0,901) passa o XGBoost alinhado (0,887). O TabPFN alinhado
  fica com a segunda maior média em três testes. A maior média de cada teste continua sendo de uma configuração com campos ou com
  bytes alinhados.

**Em resumo:** o ganho grande do alinhamento é dos modelos que tratam cada byte como uma coluna, e não só das árvores. Nas redes,
que já toleram em parte o deslocamento dos campos, ele é pequeno.

:::

:::detalhe

### Outros algoritmos sobre os bytes: *boosting* e vizinhos

**Por que esta pergunta.** Até aqui, o Random Forest era o único algoritmo clássico. Se outro algoritmo forte mudasse a
ordem dos resultados, a conclusão sobre a representação dependeria da escolha do algoritmo. Foram testados o *boosting*
(XGBoost e HistGradientBoosting: árvores treinadas em sequência, cada uma corrigindo os erros das anteriores), os vizinhos mais
próximos (o arquivo recebe o rótulo dos arquivos mais parecidos do treino) e, mais adiante, dois modelos pré-treinados para
tabelas (TabPFN e TabICL).

**Resposta curta:** nenhum algoritmo muda a conclusão. Sobre os bytes, o *boosting* tem as maiores médias e o vizinho mais próximo
(1-NN), que só copia o rótulo do cabeçalho mais parecido do treino, chega a 0,959 na mesma coleta. Sobre os campos, nenhum algoritmo
supera o Random Forest fora da coleta. Todos com parâmetros padrão, nas mesmas 20 divisões.

{{tabela:31}}

Na mesma coleta e com famílias nunca vistas, as comparações usam o teste de Nadeau e Bengio (Holm sobre as 8 comparações desta análise).
Nenhuma é significativa:

**Mesma coleta**

{{tabela:32}}

**Famílias nunca vistas**

{{tabela:33}}

Nos conjuntos fixos (2024, RanDS e MarauderMap + Goodware), repetir as divisões só mede a variação do treino. Aqui se usa o
**bootstrap pareado** dos testes fora da coleta (sorteia famílias inteiras de ransomware e programas legítimos um a um), com Holm sobre as 11
comparações de cada conjunto. Em negrito, as diferenças significativas após Holm (p < 0,05):

{{tabela:34}}

- **O *boosting* supera a GRU fora da coleta** em 2024 e no MarauderMap + Goodware (cerca de 5 pontos); no RanDS os dois não se distinguem.
- **Contra o Random Forest, a vantagem do *boosting* em 2024 não resiste ao bootstrap.** O XGBoost ganhava em 19 de 20 divisões,
  mas o intervalo inclui o zero; a vantagem só se confirma no RanDS.
- **O 1-NN não se distingue do Random Forest em nenhum conjunto fixo.** Copiar o vizinho mais parecido rende o mesmo que os modelos
  treinados: o dataset é fácil por semelhança (ver também as quase-duplicatas, seção 17).

:::

:::detalhe

### Modelos de fundação tabulares: TabPFN e TabICL
TabPFN (pesos v3.5) e TabICL (v2), pré-treinados em dados sintéticos, recebem o treino como contexto, sem ajuste de pesos.
Mesmos bytes, mesmas divisões, parâmetros padrão. O TabPFN no RanDS rodou só em 5 divisões (1 a 4 h cada), e a média dele nesse conjunto vale só para essas divisões.

{{tabela:35}}

**Mesma coleta** (Holm sobre as 8 comparações dos modelos de fundação)

{{tabela:36}}

**Famílias nunca vistas** (Holm sobre as 8 comparações dos modelos de fundação)

{{tabela:37}}

- **Empatam com o *boosting*.** O TabPFN tem as maiores médias sobre bytes na mesma coleta, nas famílias e em 2024, mas por
  0,2 a 1,5 ponto; nenhuma diferença contra o Random Forest ou a GRU é significativa após Holm.
- **O TabICL erra o limiar nas famílias novas:** acurácia balanceada de 0,816, mas AUC de 0,971 (igual à do XGBoost). Ele ordena bem
  os arquivos, mas o limiar de 0,5 deixa passar mais ransomware. O TabPFN não tem esse problema (0,866).
- **Nada muda na conclusão:** o pré-treinamento não acrescenta nada além do *boosting* com parâmetros padrão.

:::

:::detalhe

### Outros algoritmos sobre os campos
Os mesmos algoritmos sobre os 41 campos. Entre parênteses, o mesmo algoritmo sobre os bytes:

{{tabela:38}}

Diferença para o Random Forest com campos nos conjuntos fixos (bootstrap, Holm sobre as 7 comparações de cada conjunto):

{{tabela:39}}

- **Sem pré-treinamento, nenhum algoritmo supera o Random Forest com campos.** Na mesma coleta, quase todos empatam com ele;
  fora dela, ficam atrás.
- **Os modelos de fundação o superam só no RanDS** (TabPFN +4,9 e TabICL +3,9 pontos), ficam abaixo no MarauderMap + Goodware
  e empatam em 2024. Nenhum algoritmo vence em todos os conjuntos.
- **Os campos ajudam todos os algoritmos na mesma coleta, em 2024 e no RanDS, mas no MarauderMap + Goodware só o Random Forest
  e o TabICL.** A vantagem dos campos depende do algoritmo (comparação de bytes × campos descritiva, exceto no XGBoost).

Sem os 6 campos de origem (descritivo), os modelos de fundação sobem no MarauderMap + Goodware:

{{tabela:40}}

:::

:::detalhe

### Por que o *boosting* aproveita menos os campos?
Hipótese fixada antes de rodar: o *boosting* se apoia mais nos 6 campos que marcam a origem do arquivo (versão do *linker*, data de
compilação etc.), que funcionam dentro da coleta e falham fora dela. Duas medidas: quanto da importância por permutação vai para
esses campos, e se tirá-los ajuda mais o *boosting* que o Random Forest fora da coleta.

{{tabela:41}}

{{tabela:42}}

**Confirmada em parte.** Na mesma coleta, o *boosting* concentra mais importância nos campos de origem. Fora dela, tirar esses campos
ajuda bem mais o HistGB que o Random Forest (RanDS e MarauderMap + Goodware), mas pouco o XGBoost, que continua atrás do Random Forest
mesmo sem eles. Os campos de origem explicam parte da diferença; o resto parece vir do algoritmo (a média de muitas árvores
independentes se ajusta menos ao treino), o que não foi testado diretamente.

:::

:::detalhe

### Boosting com o mesmo orçamento de ajuste
O Random Forest e o *boosting* recebem 16 configurações cada, escolhidas pela acurácia balanceada na validação.

{{tabela:43}}

{{tabela:44}}

- **A previsão não se confirmou:** ajustado, o *boosting* com campos continua abaixo do Random Forest no MarauderMap + Goodware.
- **O ajuste não muda o Random Forest:** a vantagem dele não vinha de ter sido favorecido pelos parâmetros padrão.

:::

:::detalhe

### Juntar o Random Forest com campos e a CNN ajuda?
**Não.** A nota combinada é a média das duas.

{{tabela:45}}

:::

<div id="parte-iii"></div>

# Parte III. O resultado vale fora da coleta?

**A pergunta.** Os testes das Partes I e II usam, na maior parte, arquivos da mesma coleta do treino. Um detector real encontra
famílias novas, arquivos de outros anos e programas legítimos de outras origens.

**A resposta.** Só em parte. Com famílias nunca vistas e no conjunto de 2024, os modelos que leem bytes perdem de 8 a 14 pontos;
em dados de outros grupos, todos perdem de 10 a 32 pontos, e o Random Forest com campos fica entre os melhores (0,832 no RanDS e
0,866 no MarauderMap + Goodware). O teste mais duro mostra que parte do que os modelos aprendem é a origem dos programas
legítimos: quando a ferramenta que os compilou fica fora do treino, o Random Forest com campos cai de 0,962 para 0,641. Treinar
com mais dados ajuda, e variedade de origens vale mais que quantidade de arquivos.

**Nesta parte:** seções 10 a 13. A seção 14 reúne as análises de apoio.

## 10. Os modelos generalizam?

**Por que esta pergunta.** No teste na mesma coleta, as famílias de ransomware do teste também aparecem no treino, e muitos
arquivos se parecem entre si. Um detector real encontra famílias novas. Os dois testes desta seção medem o que sobra do
desempenho quando o modelo não viu nada da mesma família.

**Resposta curta:** em parte. Todos perdem desempenho fora do teste na mesma coleta.

Cada ponto claro é uma rodada; o ponto cheio e a barra são a média e o desvio-padrão. As barras descrevem a variação entre rodadas e não servem
para julgar significância.

{{grafico:comparacao_protocolos}}

- **Famílias nunca vistas:** entre os modelos que recebem bytes, a GRU tem a maior média (0,864). Nenhuma diferença entre GRU, RNN e Random Forest
  com bytes é significativa, porque o resultado varia muito conforme as famílias que ficam de fora.
- **Conjunto de 2024:** o Random Forest com bytes supera a RNN (IC 95% da diferença: 0,9 a 12,4 pontos). Contra a GRU, o intervalo inclui zero.
- **O erro se concentra em poucas famílias.** O Random Forest com bytes detecta 95% ou mais em 11 das 15 famílias novas, mas só 53% da Lorenz.

**Em resumo.** O número da mesma coleta é um teto. Com famílias novas ou com dados de outro ano, os modelos que leem bytes perdem
de 8 a 14 pontos, e a diferença entre eles fica pequena perto da variação entre rodadas.

### Curvas ROC
Quanto mais perto do canto superior esquerdo, melhor. As curvas, quase juntas no teste na mesma coleta, se separam no conjunto de 2024.

{{grafico:curva_roc}}

## 11. Os modelos funcionam em dados de outros grupos?

**Por que esta pergunta.** Todos os testes anteriores usam dados do mesmo grupo de pesquisa, coletados do mesmo jeito.
Arquivos reunidos por outras pessoas, em outra época e com outros programas legítimos, mostram se o modelo aprendeu algo sobre
ransomware ou sobre aquela coleta.

**Resposta curta:** todos perdem desempenho. O Random Forest com campos fica entre os melhores.

Os modelos foram treinados só no dataset original e testados, sem nenhum ajuste, em arquivos coletados por outros autores:

| Teste | Ransomwares | Programas legítimos |
|---|---|---|
| **RanDS** (*Computers & Security*, 2026) | 12.526 | 34.087 |
| **Outras fontes:** MarauderMap (ICSE 2024) e Goodware Dataset (Mendeley Data) | 934 | 1.240 |

Cada ponto claro é uma das 20 divisões; o ponto cheio e a barra são a média e o desvio-padrão.

{{grafico:externos}}

{{tabela:46}}

- **A queda é grande:** de 15 a 32 pontos de acurácia balanceada no RanDS e de 10 a 24 nas outras fontes.
- **O Random Forest com campos supera o Random Forest com bytes, a GRU e a CNN do grupo nos dois testes,** com intervalos de 95% acima
  de zero.
- **No RanDS, o erro que mais pesa é acusar programas legítimos** (de 22% a 44%). É compatível com o viés de origem da seção 13.
- **Nas outras fontes cada classe vem de uma base diferente,** então parte do acerto pode refletir a origem dos arquivos.

**Em resumo.** Fora da coleta de origem, todos os modelos erram bem mais, principalmente acusando programas legítimos, e nenhum
separa ransomware de outros malwares (seção 14). Os campos interpretados são a representação que menos perde.

## 12. O que muda com mais dados no treino?

**Por que esta pergunta.** Se o problema da seção 11 for falta de variedade no treino, juntar uma base grande e diversa
deveria resolvê-lo.

**Resposta curta:** o desempenho fora do treino melhora, principalmente nas redes, mas famílias novas continuam difíceis.

O treino passou a juntar o dataset original com o RanDS: 33.922 arquivos, contra cerca de 1.300 antes. **O MarauderMap, o
Goodware Dataset e o conjunto de 2024 ficaram fora do treino.** Cada linha da figura vai do resultado antes (cinza) ao
resultado depois (laranja), na média de 3 divisões.

{{grafico:treino_ampliado}}

{{tabela:47}}

- **Nas outras fontes o ganho é claro nas redes** (RNN: 20 pontos), sobretudo porque passam a reconhecer melhor os programas legítimos.
- **O Random Forest com campos continua na frente,** com menos vantagem sobre as redes.
- **No conjunto de 2024 o resultado é misto:** várias redes melhoram e os Random Forests pioram.
- **O salto no teste do RanDS não vale como generalização:** o modelo treinou com arquivos da mesma coleta.

**Em resumo.** Treinar com 25 vezes mais arquivos reduz o erro fora da coleta, sobretudo nas redes, mas não resolve as famílias
novas nem o ponto fraco em 64 bits, e o ganho de acrescentar arquivos diminui rápido. A seção 14 traz essas
análises e repete o treino ampliado com os modelos que faltaram aqui.

## 13. O modelo reconhece ransomware ou a origem dos programas legítimos?

**Por que esta pergunta.** A seção 5 já mostrava que modelos treinados só com programas legítimos do Windows ficam perto do acaso
diante de programas legítimos de outras fontes. Esta seção mede esse efeito de forma direta, deixando a origem dos programas
legítimos do teste fora do treino, e verifica se ele diminui quando o treino conhece mais origens.

**Resposta curta:** parte do que os modelos aprendem é a origem. Quando ela fica fora do treino, todos caem muito; com
muitas origens no treino, a queda diminui, e variedade de origens vale mais que quantidade de arquivos.

### O modelo reconhece ransomware ou a origem dos programas?

**O que se quer saber.** No protocolo de famílias nunca vistas, as famílias de ransomware do teste ficam fora do treino, mas os
programas legítimos são sorteados. Como muitos vêm das mesmas fontes (por exemplo, componentes do Windows compilados com as mesmas
ferramentas), o modelo vê no treino programas legítimos da mesma origem dos do teste. Ele pode acertar por reconhecer a origem
("isto foi compilado como os programas do Windows"), e não por reconhecer ransomware.

**Como foi testado.** A origem de cada programa legítimo foi aproximada pela versão do *linker*, a ferramenta que monta o
executável (19 versões; 4 delas somam 94% dos legítimos). Os ransomwares seguem as partes da seção 10, e os legítimos são
sorteados de dois jeitos:
- **Por origem:** cada versão de *linker* fica inteira numa parte, e o modelo é testado em programas legítimos de uma origem que
  nunca viu.
- **Controle:** o mesmo número de legítimos por parte, sorteados sem olhar o *linker*.

A diferença entre os dois mede quanto o desempenho dependia de conhecer a origem. **Especificidade** é a fração de programas
legítimos reconhecidos como legítimos. **Cuidado:** uma verificação exploratória anterior já tinha mostrado a queda dos Random
Forests; as redes e os demais modelos não tinham sido vistos. Média de 25 rodadas, **controle → por origem**:

{{tabela:48}}

**C1: por origem − controle, em acurácia balanceada**

{{tabela:49}}

**C2: no sorteio por origem, Random Forest com campos contra os outros**

{{tabela:50}}

**O que isso quer dizer.**
- **A queda é grande em todos os modelos:** de 18 a 35 pontos de acurácia balanceada. O Random Forest com campos cai de 0,962 para
  0,641, e os modelos sobre bytes ficam perto do acaso (AUC de 0,47 a 0,61).
- **O erro está sobretudo nos programas legítimos.** Nas árvores, a detecção de ransomware até sobe, mas a especificidade
  despenca: o modelo passa a acusar boa parte dos legítimos de origem nova. Nas redes, a detecção também cai.
- **O controle reproduz o protocolo de famílias da seção 10**, então a queda não vem de o treino ser menor.
- **Tirar os 6 campos ligados à origem não resolve** (0,682 contra 0,641, descritivo).

Por que isso acontece? Uma árvore com **um só campo** já separa bem as classes dentro da coleta, mas não fora dela. Os seis campos
com maior acurácia balanceada na mesma coleta (média de 20 divisões):

{{tabela:51}}

A data de compilação e a versão do *linker*, sozinhas, passam de 0,89 na mesma coleta e ficam entre 0,39 e 0,68 fora dela. Dentro
de uma coleta, ransomwares e programas legítimos tendem a vir de ferramentas e épocas diferentes, e o modelo aproveita isso.

**Em resumo:** parte do que os modelos aprenderam é a marca da ferramenta que compilou o programa. Isso funciona dentro de uma
coleta e falha quando a origem muda. **Cuidado:** é um cenário mais duro que o uso real, em que parte das origens é conhecida, e o
*linker* é só uma aproximação da origem.

### Com mais origens no treino, a dependência diminui?

**O que se quer saber.** No dataset original, 4 versões de *linker* somam 94% dos programas legítimos: o modelo conhece poucas
origens. No RanDS há 89 versões, e as 4 mais comuns somam 59%. Se a queda da análise anterior vier de o treino conhecer poucas origens, ela deve
ser menor no RanDS.

**Como foi testado.** O mesmo desenho da análise anterior, só com o RanDS. O critério foi fixado antes de rodar: "a queda se repete" se a
diferença por origem − controle for negativa e significativa nos dois Random Forests. Uma segunda parte varia separadamente a
**quantidade** de programas legítimos no treino (500 a 4.000) e a **variedade** de origens (1 a 8 versões de *linker*).

Média de 25 rodadas, **controle → por origem**. Alarme falso é a fração de legítimos acusados:

{{tabela:52}}

**C1: por origem (*linker*) − controle**

{{tabela:53}}

**C3: por origem com uma marca mais fina (ferramentas do *Rich header*) − controle**

{{tabela:54}}

**Quantidade ou variedade?** Random Forest com campos, testado no RanDS. As linhas são o número de programas legítimos no treino
e as colunas, quantas versões de *linker* eles cobrem (média de 20 divisões; células vazias não foram rodadas):

{{tabela:55}}

{{tabela:56}}

**O que isso quer dizer.**
- **Pelo critério fixado, a queda não se repetiu.** O Random Forest com bytes não mudou (+0,2 ponto) e o com campos caiu 6,0
  pontos, sem significância. As redes caíram de 7 a 10 pontos, também sem significância.
- **Isso não prova que o efeito sumiu.** Os intervalos vão até −20 pontos, e o alarme falso reaparece em grau menor: de 0,3% para
  16% no Random Forest com campos, contra 68% no dataset original. Nas árvores, a detecção sobe ao mesmo tempo, e por isso a acurácia
  balanceada quase não muda.
- **Variedade vale mais que quantidade.** Com 500 programas legítimos, passar de 1 para 8 versões de *linker* leva o Random Forest
  com campos de 0,572 para 0,878; com 8 versões, passar de 500 para 4.000 legítimos não melhora (0,878 para 0,835).

**Em resumo:** a dependência da origem diminui quando o treino conhece muitas origens. Para um detector estático, a diversidade das
fontes de programas legítimos no treino pesa mais que o tamanho do treino.

:::detalhe

### As CNNs também dependem da origem?

*Análise posterior ao TCC.*

**O que se quer saber.** As duas análises anteriores testaram árvores e redes recorrentes, mas nenhuma CNN, embora a CNN do grupo
seja a rede com a maior média sobre bytes.

**Como foi testado.** As mesmas 25 rodadas e as mesmas partes das duas análises anteriores. No dataset original, a CNN do grupo e a
CNN pequena; no RanDS, só a CNN pequena, porque a CNN do grupo levaria dias. Média de 25 rodadas, **controle → por origem**, ao
lado dos modelos já testados:

{{tabela:87}}

**O que isso quer dizer.**
- **No dataset original, as CNNs caem tanto quanto os outros modelos:** 36 pontos na CNN do grupo e 30 na pequena, com diferença
  significativa também na AUC. Na CNN do grupo, a queda vem quase toda dos programas legítimos: ela passa a acusar 85% dos de
  origem nova.
- **No RanDS, a CNN pequena cai 4,1 pontos, sem significância,** menos que a GRU e a RNN.

**Em resumo:** a dependência da origem não é de um tipo de modelo. Ela aparece também nas CNNs.

:::

## 14. Outras análises da Parte III

Análises de apoio às seções 10 a 13. Na versão em página, cada uma está recolhida; clique no título para abrir.

:::detalhe

### Os modelos acusam também outros tipos de malware?
**Sim, e não os distinguem de ransomware.** O teste usa 9.684 malwares do RanDS que não são ransomware. A última coluna mede se o
modelo dá nota maior ao ransomware que ao outro malware: 1,0 separa perfeitamente e 0,5 é sorteio.

{{tabela:57}}

O que os modelos aprenderam se descreve melhor como **detecção de executáveis suspeitos** do que como identificação de ransomware.

:::

:::detalhe

### Dá para reduzir o alarme falso só mudando o limiar?
**No Random Forest com campos, sim.** Supõe-se que quem usa o modelo tem uma amostra de 500 programas legítimos do próprio
ambiente e escolhe o limiar que acusa 10% deles. Nada é treinado de novo. Cada célula traz **alarme falso / ransomware detectado**.

{{tabela:58}}

Nos modelos que leem bytes o preço é alto: no RanDS, o alarme falso cai, mas a detecção cai junto. No Random Forest com campos, 50
programas legítimos já dão um resultado parecido com o de 500.

:::

:::detalhe

### Quantos dados bastam?
**O maior ganho vem com os primeiros 5 mil arquivos.** Os modelos foram treinados com partes cada vez maiores do treino
ampliado e testados no que ficou fora dele, na média de 3 divisões.

**Outras fontes, acurácia balanceada**

{{tabela:59}}

**Conjunto de 2024, acurácia balanceada**

{{tabela:60}}

{{grafico:curva_aprendizado}}

- **O ganho diminui rápido.** Nas outras fontes, mais que dobrar o treino (de 15 mil para 34 mil) rende no máximo 4 pontos.
- **O Random Forest com campos precisa de menos dados.** Com 5 mil arquivos, já supera nas outras fontes todos os modelos que
  leem bytes treinados com 34 mil, menos a CNN Xception.
- **Cuidado:** são 3 divisões, então diferenças de 1 ou 2 pontos podem ser ruído.

:::

:::detalhe

### Dá para separar ransomware de outro malware, se o modelo aprender o que é outro malware?
**Só dentro da mesma coleta.** Os outros malwares do RanDS entraram no treino como "não é ransomware". Cada célula vai de
**sem → com** eles.

{{tabela:61}}

No RanDS, o modelo quase para de acusar outros malwares. Mas passa a **deixar escapar muito ransomware de outras fontes:** o que ele
aprendeu como "ransomware" é em boa parte específico daquela coleta.

:::

:::detalhe

### Famílias nunca vistas, com muito mais famílias
**Continuam bem mais difíceis.** No RanDS, cada família de ransomware ficou inteira fora do treino numa das 5 rodadas; o controle
usa partes aleatórias. Cada célula vai de **partes aleatórias → família fora do treino**.

{{tabela:62}}

"Média por família" dá o mesmo peso a cada família com 20 amostras ou mais, para que as maiores não escondam as que falham.

:::

:::detalhe

### Um modelo treinado no passado funciona no futuro?
**Sim para famílias conhecidas, mal para as novas.** Treino com arquivos do RanDS até 2022; teste em arquivos do mesmo período e
em arquivos de 2023 a 2025.

{{tabela:63}}

**Cuidado:** o RanDS não documenta o que significa o ano de cada arquivo. Ele é compatível com a data em que o arquivo apareceu, mas
isso não está confirmado. As seções 11 e 12 usam poucas repetições no treino ampliado (de 1 a 3), então diferenças pequenas entre
modelos não devem ser interpretadas.

:::

:::detalhe

### O ponto fraco em 64 bits foi corrigido?
**Não fora da coleta.** Cada célula vai de **antes → depois** de treinar com o RanDS, em ransomware detectado. O MarauderMap
ficou fora do treino.

{{tabela:64}}

Dentro do RanDS a detecção em 64 bits sobe bastante; no MarauderMap o efeito é misto e os 64 bits continuam bem abaixo dos 32. São
só 64 arquivos, então leia como indício.

:::

:::detalhe

### O treino ampliado ajuda os modelos que faltavam?

**O que se quer saber.** A seção 12 retreinou 19 modelos juntando o RanDS ao treino. Esta análise faz o mesmo com os outros
22 (*boosting*, vizinhos, regressão logística, MLP, bytes alinhados e redes sobre campos), para ver se o efeito é geral. Os modelos
pré-treinados (TabPFN e TabICL) ficaram de fora, porque não comportam 33.922 arquivos de contexto.

**Como ler.** Cada célula vai de **antes → depois** de acrescentar o RanDS ao treino, em acurácia balanceada, na média de 3
divisões. Entre parênteses, a diferença em pontos e o intervalo de 95% (bootstrap sobre os arquivos); em negrito, quando o
intervalo não inclui o zero. O RanDS não aparece como teste porque, depois, ele faz parte do treino.

{{tabela:65}}

**O que isso quer dizer.**
- **Nas outras fontes, o ganho é quase geral** (de 3 a 18 pontos) e maior nas redes do que nas árvores sobre bytes.
- **Em 2024, o efeito é misto:** as redes recorrentes ganham até 8 pontos (GRU +6,1), enquanto o Random Forest com bytes perde 7 e a
  regressão logística, 22,6.
- **Exceções:** o kNN com bytes piora nas outras fontes, e o Random Forest alinhado fica onde estava.
- A ordem dos campos continua sem importar: depois do treino ampliado, a GRU com a ordem real e com a embaralhada ficam a menos
  de 1 ponto uma da outra nas outras fontes.

**Em resumo:** mais dados ajudam quase sempre fora da coleta, sobretudo os modelos que mais precisam aprender a ler a entrada (as
redes), mas o efeito depende do conjunto testado. **Cuidado:** são só 3 divisões.

:::

:::detalhe

### As conclusões valem com famílias nunca vistas?

**O que se quer saber.** As análises de campos, alinhamento, ordem dos campos e CNN usaram o teste na
mesma coleta e os conjuntos fixos. Esta análise repete o protocolo de famílias nunca vistas da seção 10 (25 rodadas) com todos esses
modelos.

**Como ler.** A primeira tabela traz a média e o desvio-padrão das 25 rodadas, agrupados pela representação. As seguintes comparam
pares de modelos em cinco blocos, cada um com o seu ajuste de Holm.

{{tabela:66}}

**B1 campos x Random Forest com campos**

{{tabela:67}}

**B2 campos x bytes, mesmo algoritmo**

{{tabela:68}}

**B3 ordem dos campos nas redes**

{{tabela:69}}

**B4 alinhado x bytes crus**

{{tabela:70}}

**B5 CNN 1D x 2D, alinhado e permutação**

{{tabela:71}}

**O que isso quer dizer.**
- **As direções se mantêm:** campos acima de bytes em quase todos os algoritmos; a ordem dos campos sem efeito; o alinhamento
  ajudando mais as árvores (cerca de +8 a +12 pontos) que as redes (+3 a +7); a permutação derrubando as redes sem mexer no Random
  Forest.
- **A significância quase não aparece.** Com famílias novas, o resultado varia de 3 a 9 pontos de uma rodada para outra, e com 25
  rodadas só a vantagem dos campos no TabICL passa no teste. O que se pode afirmar é a direção e o tamanho dos efeitos, e não que
  os modelos sejam iguais.
- **Com famílias novas, o Random Forest com campos não se distingue** do *boosting*, do TabPFN e do TabICL (todos a até 1,5 ponto).
- As CNNs com bytes crus ficam quase 10 pontos acima do Random Forest com bytes e no nível do Random Forest alinhado (comparação
  descritiva, não fixada antes).

**Em resumo:** as conclusões sobre representação não dependem do teste mais fácil, mas este protocolo não tem força estatística
para confirmá-las uma a uma.

:::

:::detalhe

### O viés de origem dos goodwares
Cerca de 60% dos goodwares são componentes do Windows, compilados com as mesmas ferramentas. A tabela mostra a porcentagem de goodwares
**acusados por engano** (5 divisões). A seção 13 mede esse viés de forma mais direta, deixando a
origem dos programas legítimos do teste fora do treino:

{{tabela:72}}

O problema aparece em todos os modelos, o que aponta para a composição do dataset, e não para um algoritmo.

:::

<div id="parte-iv"></div>

# Parte IV. Quais são os limites?

**A pergunta.** Até aqui, ninguém tentava enganar os modelos e o limiar de decisão era o padrão. Na prática, o autor do
ransomware pode alterar o arquivo, e um antivírus não pode acusar muitos programas legítimos.

**A resposta.** Bons números no teste não garantem uso real. Editar campos do cabeçalho que o Windows ignora leva a GRU de 94%
para 17% de detecção. Apagar esses campos anula o ataque, mas um atacante que conhece a defesa leva o Random Forest com campos
a 69%. E com poucos alarmes falsos as redes perdem muito; com ransomware raro, nenhum modelo seria utilizável com o limiar padrão.

**Nesta parte:** seções 15 e 16. A seção 17 reúne as análises de apoio, e a seção 18, as limitações do trabalho.

## 15. Dá para enganar os modelos editando o cabeçalho?

**Por que esta pergunta.** O autor de um ransomware pode alterar o próprio arquivo para escapar da detecção. Vários campos do
cabeçalho são ignorados pelo Windows e podem ser editados sem, em princípio, quebrar o programa. Esta seção usa o dataset
original, com a RNN, a GRU e os dois Random Forests.

**Resposta curta:** sim. O ataque engana todos os modelos, a GRU mais que os outros. Apagar os campos editáveis anula esse
ataque quase sem custo, mas um atacante que conhece a defesa edita outros bytes e volta a escapar.

### Um atacante consegue escapar editando o cabeçalho?
**Sim.** Vários campos do cabeçalho são ignorados pelo Windows, como a data de compilação, os nomes das seções e o *stub* DOS.
O ataque copia esses campos de programas legítimos para o ransomware, só em memória. No caso mais forte, o atacante tenta 20 programas
e fica com o que mais engana o modelo.

{{grafico:adulteracao}}

A GRU é a mais frágil: com 20 tentativas, deixa de detectar a maior parte do ransomware. O Random Forest com campos resiste mais, mas
também perde. **Nenhum arquivo foi gravado ou executado,** então não foi verificado se o ransomware adulterado continua funcionando.

### Há defesa?
**Sim, e quase de graça.** Os campos que o atacante pode editar são apagados de toda entrada, no treino e no teste. Assim, o
ataque acima deixa de ter efeito. A tabela mostra o preço, em acurácia balanceada.

{{tabela:73}}

No teste na mesma coleta, nenhum modelo perde de forma significativa. Em 2024, o único custo claro é no Random Forest com campos. A defesa
cobre só esse ataque: quem souber dela pode tentar alterar outros bytes, o que se testa a seguir.

### Um atacante que conhece a defesa
A defesa acima zera os seis grupos de bytes que o ataque altera. O atacante adaptado edita outros bytes que o carregador
também ignora: tamanhos de código e dados (12 bytes), versões do sistema e da imagem (8 bytes) e o preenchimento após a tabela de
seções. Ransomware detectado:

{{tabela:74}}

- **A defesa desloca a fragilidade em vez de eliminá-la:** com os campos editáveis zerados, o Random Forest com campos passa a
  depender mais das versões, e o ataque adaptado o leva a 69% na mesma coleta e 61% em 2024, abaixo dos 83% que o ataque original
  deixava no modelo sem defesa.
- **Quase todo o efeito vem das versões (8 bytes).** O Random Forest com bytes quase não sente esses grupos.

**Em resumo.** Os modelos que leem bytes são fáceis de enganar, e o Random Forest com campos resiste mais, mas também cede. A
defesa de apagar os campos editáveis desloca a fragilidade em vez de eliminá-la, e treinar com mais dados não protege (seção
17). A robustez a ataques não vem de graça com nenhuma representação.

## 16. O modelo serviria num antivírus?

**Por que esta pergunta.** Um antivírus não pode acusar muitos programas legítimos, e ransomware é raro entre os executáveis que
ele examina. As métricas anteriores usam o limiar padrão de 0,5 e tratam as duas classes como igualmente frequentes.

**Resposta curta:** não como está. Exigindo 1% de alarme falso, o Random Forest com campos quase não perde detecção, mas a RNN
detecta cerca de metade. Com ransomware raro, nenhum modelo seria utilizável com o limiar padrão.

### Quanto se detecta com poucos falsos positivos?
**As redes perdem muito.** Um antivírus não pode acusar muitos programas legítimos. Aqui o limiar de cada modelo é escolhido na
validação para acusar cerca de 1% deles. Cada célula traz **ransomware detectado / alarme falso obtido**.

{{tabela:75}}

Com 1% de alarme falso, o Random Forest com campos quase não perde detecção, e a RNN detecta cerca de metade. No conjunto de 2024 o
limiar escolhido na validação não mantém a meta. Com cerca de 169 programas legítimos, 1% são um ou dois arquivos, e o limiar é
instável.

### Ransomware raro
As métricas anteriores tratam as classes como igualmente frequentes. Com o limiar de 0,5, quantos alarmes falsos haveria para
cada ransomware detectado se só 1% ou 0,1% dos executáveis fossem ransomware? E quanto se detecta exigindo 0,1% de falsos
positivos, com o limiar escolhido em programas legítimos do RanDS?

{{tabela:76}}

{{tabela:77}}

- **Com o limiar de 0,5, nenhum modelo seria utilizável com ransomware raro:** com 0,1% de ransomware, todos geram mais de 80
  alarmes falsos por detecção.
- **Exigindo 0,1% de falsos positivos, o melhor detecta 27% na mesma fonte e 9,5% em outra;** as redes recorrentes, menos de 1,5%.
  A ordem dos modelos se mantém.

**Em resumo.** A acurácia balanceada mede se o modelo separa as classes, e não se ele serve num ambiente em que ransomware é raro
e o alarme falso precisa ser mínimo. Nessas condições, todos perdem muito, e as redes mais que o Random Forest com campos.

## 17. Outras análises da Parte IV

Análises de apoio às seções 15 e 16. Na versão em página, cada uma está recolhida; clique no título para abrir.

:::detalhe

### Arquivos quase iguais no treino e no teste inflam o resultado?
**Nas médias, sim, mas sem diferença significativa.** Só as cópias idênticas tinham sido removidas. Aqui, arquivos que diferem em
até 16 ou 32 dos 1.024 bytes ficam juntos, do mesmo lado da divisão.

{{tabela:78}}

Os campos interpretados são os menos afetados. A queda não passa no teste estatístico porque o resultado varia muito conforme os grupos
que caem no teste.

:::

:::detalhe

### Mais dados no treino protegem contra o ataque?
**Não.** O ataque mais forte (melhor de 20 tentativas) foi repetido contra os modelos treinados com o RanDS. Cada célula vai de
**antes → depois**, em ransomware detectado.

{{tabela:79}}

No teste na mesma coleta, três dos cinco modelos ficam até mais fáceis de enganar. A defesa de apagar os campos editáveis continua necessária.

:::

:::detalhe

### O *boosting* resiste à adulteração do cabeçalho?
**Não.** O mesmo ataque da seção 15, com os mesmos programas legítimos sorteados, em ransomware detectado:

{{tabela:80}}

- **A fragilidade não é só das redes:** o XGBoost sobre bytes cai para perto da RNN.
- **A GRU continua a mais frágil, e o Random Forest com campos, o mais resistente entre esses modelos.** Com XGBoost, os mesmos campos protegem bem menos:
  a resistência vem da combinação Random Forest + campos.

:::

:::detalhe

### Alinhar os bytes protege contra o ataque?

*Análise posterior ao TCC.*

**O que se quer saber.** Nenhum modelo com bytes alinhados e nenhuma MLP tinham sido atacados. Alinhar muda quais bytes o modelo
usa, e isso pode deixá-lo mais ou menos exposto.

**Como foi testado.** O mesmo ataque da seção 15, com os mesmos programas legítimos sorteados, contra o Random Forest, o XGBoost,
a RNN e a GRU com bytes alinhados e a MLP com as três entradas. O ataque edita os bytes crus; o alinhamento vem depois, como faria
um detector. Média de 20 divisões, ao lado dos modelos já atacados:

{{tabela:86}}

**O que isso quer dizer.**
- **Nas árvores, alinhar protege.** Com 20 tentativas, o Random Forest passa de 63% para 81% de detecção e o XGBoost, de 57% para
  86%, com diferença significativa. Copiar só o *stub* e o *Rich header*, a parte mais explorável, quase não afeta os modelos
  alinhados (de 95% a 98%), exceto a GRU (80%).
- **Nas redes recorrentes, quase não muda.** A GRU alinhada continua a mais frágil: 17%.
- **A MLP com campos é a que mais resiste:** 90% no pior ataque, 37 pontos acima da MLP com bytes crus. Mas ela e o XGBoost com
  campos são os únicos em que apagar os campos editáveis, em vez de copiá-los, também funciona como ataque (de 97% para 90%, e de
  98% para 89%).
- **Todos perdem** com 20 tentativas, de 8 a 78 pontos.

**Cuidado:** foi repetido só o ataque da seção 15. A defesa e o atacante que a conhece não foram testados com estes modelos.

:::

:::detalhe

### Equivalência e bootstrap em dois níveis
"Sem diferença significativa" não quer dizer "equivalentes". A **menor margem de equivalência** é o maior valor absoluto do
intervalo de 90% da diferença: a menor margem dentro da qual o TOST concluiria que os modelos são equivalentes.

{{tabela:81}}

Sorteando também as divisões, o IC de 95% ficou, na mediana, **1,19 vez** mais largo; **3 de 57** comparações mudaram de conclusão após Holm:

{{tabela:82}}

- **RNN, GRU e Random Forest com bytes só podem ser chamados de equivalentes dentro de 2,3 a 3,0 pontos na mesma coleta, e de
  10 a 14 pontos com famílias nunca vistas.** Com os campos, a equivalência é estreita: boosting e 1-NN ficam a menos de 1 ponto
  do Random Forest.
- **A variação do treino pesa pouco nos conjuntos fixos.** A única conclusão do texto que fica frágil é a desvantagem do XGBoost
  com campos em 2024; no MarauderMap + Goodware ela se mantém.

:::

## 18. Limitações
- **Poucos ransomwares de 64 bits** (33 no dataset). O Random Forest, a LSTM e a GRU detectam 71% deles, contra mais de 90% no geral.
- **O conjunto de 2024 é do mesmo grupo** e tem goodwares quase iguais aos do treino. Não é uma validação totalmente externa; para isso, ver a seção 11.
- **O dataset original tem só 25 famílias.** A seção 14 repete o teste de famílias novas com o RanDS, que tem muito mais.
- **Origem dos programas legítimos.** Quando ela fica fora do treino, todos os modelos perdem muito (seção 13); com
  mais origens no treino, a perda diminui.
- **Análise só estática.** A ordem dos bytes é a posição no arquivo, não o comportamento do programa.
