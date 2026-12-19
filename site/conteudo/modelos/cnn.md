---
titulo: CNN
subtitulo: Transforma os bytes em imagem e passa por ela filtros que procuram padrões locais.
modelos: XCEPTION, CNN_PEQUENA, CNN_1D
leitura: CNN_PEQUENA
ataque: XCEPTION
etapas:
  - a imagem | A cor de cada byte | Cada byte vira um ponto colorido, conforme o seu valor. São 1.024 bytes em 32 linhas de 32. Os trechos de uma cor só, no fim, são zeros.
  - os primeiros filtros | 16 filtros, 16 mapas | Um filtro é uma janelinha de 3 × 3 que percorre a imagem e acende onde encontra o padrão que aprendeu. São 16, e cada um faz o seu mapa.
  - a primeira redução | Outros 16 filtros, com metade do tamanho | Mais filtros leem os mapas anteriores, e de cada quadrado de 2 × 2 fica só o valor mais forte. Um padrão um pouco deslocado passa a dar o mesmo sinal.
  - a segunda redução | 32 mapas de 8 × 8 | O mesmo, mais uma vez. Cada ponto já resume uma área maior do arquivo.
  - a última camada | 64 mapas de 8 × 8 | Cada ponto destes mapas enxerga uma janela de 24 × 24 bytes ao redor dele.
  - o voto | A decisão | Cada quadrado é o voto de uma posição, para ransomware (vermelho) ou programa legítimo (verde), e a decisão é a média dos 64. Toque num deles para ver o valor.
---

## leitura: Como a rede lê um arquivo

A CNN não lê em ordem. Os mesmos 1.024 bytes viram uma **imagem de 32 × 32 pontos**, e a rede passa por ela pequenos **filtros**,
que acendem onde encontram um padrão. Como o mesmo filtro percorre a imagem inteira, ela tolera que um campo apareça um pouco antes
ou depois.

{{leitura}}

Não é um desenho: são os mapas da **CNN pequena** salva, com os mesmos dois arquivos reais das outras páginas. Ela tem cinco camadas,
e cabe na tela; a CNN do grupo de pesquisa trabalha com a mesma imagem, mas tem 600 vezes mais parâmetros. São dois arquivos e uma
rodada: mostram **como** a rede lê, e não o quanto ela acerta.

## desempenho: Como elas se saem

São três redes. A **CNN do grupo** (*Xception ColSeq*) foi refeita a partir do artigo publicado sobre este dataset. A **pequena**
usa a mesma imagem, com cinco camadas. A **pequena 1D** tem o mesmo tamanho, mas lê os bytes em linha, sem montar a imagem.
A pequena foi treinada em duas análises, e por isso suas médias variam um pouco de uma para a outra.

São cinco testes, os mesmos para todos os modelos, e o primeiro é o mais fácil. Cada ponto claro é uma rodada de treino e teste; o
ponto maior é a média. A medida é a **acurácia balanceada**: 0,5 é sorteio e 1,0 é acertar tudo.

{{desempenho}}

## ataque: Sob ataque

O autor de um ransomware pode editar partes do cabeçalho que o Windows ignora. De cada 100 ransomwares que chegam à CNN do grupo,
quantos ela ainda detecta?

{{ataque}}

Este teste usa só 3 divisões, contra 20 nas páginas dos outros modelos, e por isso a tabela traz números um pouco diferentes para eles.
As edições foram feitas só em memória, e não foi verificado se o ransomware editado continua funcionando. [Os números na versão
completa →](../completo.html#mais-dados-no-treino-protegem-contra-o-ataque)

## experimentos: Os experimentos com elas

Cada item traz a pergunta, a resposta para estas redes e o caminho para os dados na versão completa.

### 2. O que pesa mais: o modelo ou a representação?
- XCEPTION | Ela supera as redes recorrentes? | Em média, sim: 0,967 na mesma coleta, contra 0,946 da GRU e 0,941 da RNN. A diferença só é significativa na AUC. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- XCEPTION | O resultado do artigo se repete? | Sim. Com as cópias no dataset, a acurácia é de 98,10%, contra 98,20% no artigo. Sem as cópias, 97,71%. | cnn-comparacoes-estatisticas-e-reproducao-do-artigo
- XCEPTION, CNN_PEQUENA | A vantagem vem do tamanho da rede? | Quase não. A pequena fica em 0,960 na mesma coleta, contra 0,967. A do grupo só se destaca em 2024: 0,904 contra 0,869. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- CNN_PEQUENA, CNN_1D | A vantagem vem da imagem? | Não. Lendo os bytes em linha, a 1D empata com a que usa a imagem na mesma coleta e fica 4,9 pontos acima no RanDS. | a-vantagem-da-cnn-vem-da-imagem
- CNN_PEQUENA, CNN_1D | Alinhar os bytes pelo cabeçalho PE ajuda? | Pouco: no RanDS, 2,9 pontos com a imagem e nada na 1D. No Random Forest, são 13,5. O filtro já tolera o deslocamento. | a-vantagem-da-cnn-vem-da-imagem
- XCEPTION | E na CNN do grupo, alinhar ajuda? | Um pouco: no RanDS, vai de 0,770 a 0,824, com diferença significativa, e na mesma coleta chega a 0,980. Análise posterior ao TCC. | o-alinhamento-ajuda-os-outros-modelos
- CNN_PEQUENA, CNN_1D | Elas dependem de bytes vizinhos ficarem juntos? | Sim. Com as posições trocadas, a que usa a imagem perde 10,3 pontos no RanDS e a 1D, 15,4; o Random Forest não muda. | a-vantagem-da-cnn-vem-da-imagem
- XCEPTION | Juntar com o Random Forest com campos ajuda? | Não. No RanDS, a média dos dois fica em 0,799, e o Random Forest sozinho, em 0,832. | juntar-o-random-forest-com-campos-e-a-cnn-ajuda

### 3. O resultado vale fora da coleta?
- XCEPTION, CNN_PEQUENA | Elas reconhecem famílias que nunca viram? | Em parte, com médias acima das recorrentes: 0,909 na do grupo e 0,906 na pequena, contra 0,864 da GRU. Nenhuma diferença testada é significativa. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- CNN_PEQUENA, CNN_1D | E com famílias nunca vistas, a imagem ajuda? | Não. A 1D tem 0,921 e a que usa a imagem, 0,908 nesta análise, sem diferença significativa. | as-conclusoes-valem-com-familias-nunca-vistas
- XCEPTION, CNN_PEQUENA | Funcionam em arquivos de outros grupos? | Menos. No RanDS, a do grupo detecta 83% dos ransomwares e acusa 29% dos programas legítimos; a pequena, 80% e 32%. | os-modelos-funcionam-em-dados-de-outros-grupos
- XCEPTION, CNN_PEQUENA | Treinar com muito mais arquivos resolve? | Melhora no MarauderMap + Goodware: a do grupo vai de 0,795 a 0,872 e a pequena, de 0,807 a 0,840. Em 2024, a pequena piora. São 3 divisões. | o-que-muda-com-mais-dados-no-treino
- XCEPTION, CNN_PEQUENA | Quantos arquivos de treino bastam? | O maior ganho vem cedo. Nas outras fontes, a do grupo tem 0,810 com mil arquivos e 0,872 com 34 mil. | quantos-dados-bastam
- XCEPTION, CNN_PEQUENA | Elas separam ransomware de outros malwares? | Mal. A do grupo acusa 74% dos outros malwares e 83% dos ransomwares; a pequena, 71% e 80%. | os-modelos-acusam-tambem-outros-tipos-de-malware
- CNN_PEQUENA | E se ela treinar também com outros malwares? | Separa dentro do RanDS, mas no MarauderMap a detecção de ransomware cai de 75% para 54%. | da-para-separar-ransomware-de-outro-malware-se-o-modelo-aprender-o-que-e-outro-m
- XCEPTION | Dá para reduzir o alarme falso mudando o limiar? | Dá, mas custa caro: no RanDS, para ir de 29% a 10% de alarme falso, a detecção cai de 83% para 56%. | da-para-reduzir-o-alarme-falso-so-mudando-o-limiar
- CNN_PEQUENA | Treinada no passado, ela funciona no futuro? | Para famílias conhecidas, sim (91% detectados). Para as novas, mal: 32%. | um-modelo-treinado-no-passado-funciona-no-futuro
- XCEPTION | Mais dados corrigem o ponto fraco em 64 bits? | Pouco fora da coleta: no MarauderMap, a detecção em 64 bits vai de 52% a 57%. | o-ponto-fraco-em-64-bits-foi-corrigido
- XCEPTION, CNN_PEQUENA | Elas reconhecem o ransomware ou a origem dos programas legítimos? | Também a origem. Quando a origem dos programas legítimos do teste fica fora do treino, a do grupo cai de 0,914 para 0,557 e a pequena, de 0,903 para 0,603. A do grupo passa a acusar 85% dos programas legítimos de origem nova. Análise posterior ao TCC. | as-cnns-tambem-dependem-da-origem
- CNN_PEQUENA | E com mais origens no treino? | No RanDS, a queda é pequena: de 0,913 para 0,872, sem diferença significativa. Análise posterior ao TCC. | as-cnns-tambem-dependem-da-origem

### 4. Quais são os limites?
- XCEPTION | Editar o cabeçalho engana a rede? | Sim. Com 20 tentativas por arquivo, a detecção cai de 92% para 59%, em 3 divisões. | mais-dados-no-treino-protegem-contra-o-ataque
- XCEPTION | Treinar com mais dados protege do ataque? | Não. Ela passa a detectar 98% sem ataque, mas só 56% dos atacados. | mais-dados-no-treino-protegem-contra-o-ataque
- XCEPTION | E se ransomware for raro? | Com 1 ransomware em cada mil programas do RanDS, seriam 350 alarmes falsos para cada detecção. | ransomware-raro
