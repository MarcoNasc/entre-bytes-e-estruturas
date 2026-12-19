---
titulo: GRU e LSTM
subtitulo: Leem o arquivo em blocos e, a cada um, decidem o que guardar e o que esquecer.
modelos: GRU, LSTM
leitura: GRU, LSTM
foco: GRU
ataque: GRU, GRU_ALINHADO
---

## leitura: Como a rede lê um arquivo

Os 1.024 bytes chegam em **64 blocos de 16**. A cada bloco, a rede junta o que acabou de ler com a sua **memória**, 64 números
que resumem tudo o que veio antes, e dá um **voto**: para cima, ransomware; para baixo, programa legítimo. A decisão é a média
dos 64 votos.

A diferença para uma RNN simples são as **portas**, contas que decidem quanto da memória antiga fica e quanto é trocado. A GRU
tem duas. A LSTM tem três, além de uma segunda memória.

{{leitura}}

Não é um desenho: é a rede salva lendo dois arquivos reais do teste, um de cada classe. Foram escolhidos por uma regra fixa, a
probabilidade mais próxima da mediana da GRU. Eles mostram **como** a rede lê, e não o quanto ela acerta, que é o assunto da
próxima parte. O voto de um bloco depende também dos blocos anteriores, por causa da memória.

## desempenho: Como ela se sai

São cinco testes, os mesmos para todos os modelos, e o primeiro é o mais fácil. Cada ponto claro é uma rodada de treino e teste; o
ponto maior é a média. A medida é a **acurácia balanceada**: 0,5 é sorteio e 1,0 é acertar tudo.

{{desempenho}}

## foco: Para onde ela olha

Cada barra é um bloco de 16 bytes. A altura mostra quanto a GRU piora quando aquele bloco é embaralhado entre os arquivos do teste:
quanto mais alta, mais ela dependia dele.

{{foco}}

O maior peso está no cabeçalho opcional e na região do *stub* e do *Rich header*. Nenhum bloco decide sozinho: a maior queda é
pequena, de 1,4 ponto de AUC, a medida de quanto a nota da rede separa as duas classes. [Como os outros modelos se comparam →](../completo.html#em-que-partes-do-arquivo-os-modelos-se-apoiam)

## ataque: Sob ataque

O autor de um ransomware pode editar partes do cabeçalho que o Windows ignora. De cada 100 ransomwares que chegam à GRU, quantos
ela ainda detecta?

{{ataque}}

Entre os modelos atacados, a GRU é a mais frágil. As edições foram feitas só em memória, e não foi verificado se o
ransomware editado continua funcionando. [O ataque e a defesa na versão completa →](../completo.html#da-para-enganar-os-modelos-editando-o-cabecalho)

## experimentos: Os experimentos com elas

Cada item traz a pergunta, a resposta para esta rede e o caminho para os dados na versão completa.

### 1. A RNN funciona, e por quê?
- GRU, LSTM | Com os mesmos bytes, elas superam a RNN simples? | Não. Na mesma coleta, a GRU tem 0,944, a RNN 0,941 e a LSTM 0,938, e nenhuma diferença testada é significativa. | a-rnn-se-compara-aos-outros-modelos
- GRU, LSTM | Ler o arquivo nos dois sentidos ajuda? | Não. A BiGRU empata com a GRU (0,944), e a BiLSTM fica em 0,940, contra 0,938 da LSTM. | outras-arquiteturas-bilstm-bigru-irnn-e-transformer

### 2. O que pesa mais: o modelo ou a representação?
- GRU | Alinhar os bytes pelo cabeçalho PE ajuda? | Pouco. O ganho só é significativo no MarauderMap + Goodware: 2,8 pontos, ou 5,0 se a rede recebe só a parte do cabeçalho PE. | por-que-os-campos-ganham-a-posicao-dos-bytes
- LSTM | E na LSTM, alinhar ajuda? | Pouco. Só é significativo no MarauderMap + Goodware, onde ela vai de 0,746 a 0,793. Análise posterior ao TCC. | o-alinhamento-ajuda-os-outros-modelos
- GRU | E entregar os campos já lidos, um por passo? | Ajuda na mesma coleta (+2,8 pontos) e no RanDS (+10,3), mas atrapalha no MarauderMap + Goodware (−7,3). A ordem dos campos quase não importa. | a-ordem-dos-campos-importa-para-uma-rede-recorrente
- GRU | Uma rede simples, com os campos, a supera? | Sim, em três dos quatro testes, por 3,3 a 11,2 pontos. No MarauderMap + Goodware, a GRU fica 7,9 pontos acima. | uma-rede-neural-sobre-os-campos-alcanca-o-random-forest
- GRU, LSTM | A CNN do grupo vai melhor? | Em média, sim: 0,967 na mesma coleta, contra 0,946 da GRU e 0,933 da LSTM. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- GRU, LSTM | Pôr convoluções antes da parte recorrente ajuda? | As médias sobem: com famílias nunca vistas, a GRU vai de 0,864 a 0,893, e a LSTM, de 0,827 a 0,871. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- GRU | Ela depende de bytes vizinhos ficarem juntos? | Sim. Com as posições trocadas, perde 8,3 pontos no RanDS; o Random Forest não muda. | a-vantagem-da-cnn-vem-da-imagem
- GRU | Em que partes do arquivo ela se apoia? | Sobretudo no cabeçalho opcional. | em-que-partes-do-arquivo-os-modelos-se-apoiam

### 3. O resultado vale fora da coleta?
- GRU, LSTM | Ela reconhece famílias que nunca viu? | Em parte. A GRU cai para 0,864, a maior média entre RNN, GRU, LSTM e Random Forest com os mesmos bytes, mas sem diferença significativa. A LSTM cai para 0,827. | os-modelos-generalizam
- GRU, LSTM | Funciona em arquivos de outros grupos? | Bem menos. No RanDS, a GRU detecta 76% dos ransomwares e acusa 32% dos programas legítimos; a LSTM, 72% e 33%. | os-modelos-funcionam-em-dados-de-outros-grupos
- GRU, LSTM | Treinar com muito mais arquivos resolve? | Melhora. No MarauderMap + Goodware, a GRU vai de 0,750 a 0,861, e a LSTM, de 0,711 a 0,866, em 3 divisões. | o-que-muda-com-mais-dados-no-treino
- GRU, LSTM | Ela reconhece ransomware ou a origem dos programas? | Muito é a origem. Diante de programas legítimos de origem nova, a GRU cai de 0,847 para 0,499, e a LSTM, de 0,791 para 0,552. | o-modelo-reconhece-ransomware-ou-a-origem-dos-programas
- GRU | Com mais origens no treino, isso diminui? | Parece que sim: no RanDS, ela vai de 0,910 para 0,836, queda sem significância. | com-mais-origens-no-treino-a-dependencia-diminui
- GRU, LSTM | Ela separa ransomware de outros malwares? | Não. A GRU acusa 74% dos outros malwares, quase o mesmo que os 76% de ransomware. Na LSTM, 71% e 72%. | os-modelos-acusam-tambem-outros-tipos-de-malware
- GRU | Treinada no passado, ela funciona no futuro? | Para famílias conhecidas, sim (93% detectados). Para as novas, mal: 23%. | um-modelo-treinado-no-passado-funciona-no-futuro
- GRU | Mais dados corrigem o ponto fraco em 64 bits? | Pouco fora da coleta: no MarauderMap, a detecção em 64 bits vai de 55% a 60%. | o-ponto-fraco-em-64-bits-foi-corrigido

### 4. Quais são os limites?
- GRU | Editar o cabeçalho engana a rede? | Sim. Com 20 tentativas por arquivo, a detecção cai de 94% para 17%. | um-atacante-consegue-escapar-editando-o-cabecalho
- GRU | Alinhar os bytes protege do ataque? | Não. Com 20 tentativas, a GRU alinhada detecta 17%, como com bytes crus. Análise posterior ao TCC. | alinhar-os-bytes-protege-contra-o-ataque
- GRU | Há defesa? | Contra esse ataque, sim. Treinada sem os campos editáveis, a GRU vai de 0,946 para 0,964 na mesma coleta. Contra um atacante que conhece a defesa, ela não foi testada. | ha-defesa
- GRU | Treinar com mais dados protege do ataque? | Não. Em 3 divisões, ela detecta 27% dos atacados antes e 27% depois. | mais-dados-no-treino-protegem-contra-o-ataque
- GRU | Serviria num antivírus, com pouco alarme falso? | Com a meta de 1% de alarme falso, a detecção cai de 94% para 76%. | quanto-se-detecta-com-poucos-falsos-positivos
- GRU | E se ransomware for raro? | Com 1 ransomware em cada mil programas do RanDS, seriam 427 alarmes falsos para cada detecção. | ransomware-raro
- GRU | Arquivos quase iguais inflam o resultado? | Na média, sim: 0,940 na divisão comum e 0,872 com os quase iguais do mesmo lado, sem significância. | arquivos-quase-iguais-no-treino-e-no-teste-inflam-o-resultado
- GRU | Dá para dizer que GRU e RNN são equivalentes? | Só dentro de uma margem de 2,3 pontos na mesma coleta e de 10,2 com famílias nunca vistas. | equivalencia-e-bootstrap-em-dois-niveis
