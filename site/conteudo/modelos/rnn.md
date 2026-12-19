---
titulo: RNN
subtitulo: Lê o arquivo em blocos, em ordem, com uma memória curta do que já viu.
modelos: RNN
leitura: RNN
foco: RNN
ataque: RNN, RNN_ALINHADO
---

## leitura: Como a rede lê um arquivo

Foi com ela que o trabalho começou. Os 1.024 bytes chegam em **64 blocos de 16**. A cada bloco, a rede mistura o que acabou de ler
com a sua **memória**, 64 números que resumem tudo o que veio antes, e dá um **voto**: para cima, ransomware; para baixo, programa
legítimo. A decisão é a média dos 64 votos.

A memória é refeita inteira a cada bloco, com a mesma conta. Por isso o que foi lido há muito tempo se apaga aos poucos, problema
que a [GRU e a LSTM](gru.html) tentam resolver.

{{leitura}}

Não é um desenho: é a rede salva lendo dois arquivos reais do teste, um de cada classe, escolhidos por uma regra fixa. Eles mostram
**como** a rede lê, e não o quanto ela acerta, que é o assunto da próxima parte. Repare no fim da leitura: nos trechos só de zeros,
a rede vai para o mesmo voto nos dois arquivos, e a diferença entre eles vem do que foi lido antes.

## desempenho: Como ela se sai

São cinco testes, os mesmos para todos os modelos, e o primeiro é o mais fácil. Cada ponto claro é uma rodada de treino e teste; o
ponto maior é a média. A medida é a **acurácia balanceada**: 0,5 é sorteio e 1,0 é acertar tudo.

{{desempenho}}

## foco: Para onde ela olha

Cada barra é um bloco de 16 bytes. A altura mostra quanto a RNN piora quando aquele bloco é embaralhado entre os arquivos do teste:
quanto mais alta, mais ela dependia dele.

{{foco}}

O peso se concentra no cabeçalho opcional, que guarda versões, tamanhos e permissões. Entre os três modelos analisados, a RNN é a
que mais depende de um só trecho. [Como os outros modelos se comparam →](../completo.html#em-que-partes-do-arquivo-os-modelos-se-apoiam)

## ataque: Sob ataque

O autor de um ransomware pode editar partes do cabeçalho que o Windows ignora. De cada 100 ransomwares que chegam à RNN, quantos
ela ainda detecta?

{{ataque}}

As edições foram feitas só em memória, e não foi verificado se o ransomware editado continua funcionando. [O ataque e a defesa na
versão completa →](../completo.html#da-para-enganar-os-modelos-editando-o-cabecalho)

## experimentos: Os experimentos com ela

Cada item traz a pergunta, a resposta para esta rede e o caminho para os dados na versão completa.

### 1. A RNN funciona, e por quê?
- RNN | Ela distingue ransomwares de programas legítimos? | Sim, depois de mudar a forma de receber os bytes: a primeira versão ficou em 0,634, e a final chegou a 0,941 na mesma coleta. | como-a-pergunta-mudou
- RNN | Com os mesmos bytes, ela acompanha os outros modelos? | Sim. A GRU tem 0,944 e o Random Forest, 0,951, e nenhuma diferença testada é significativa. | a-rnn-se-compara-aos-outros-modelos
- RNN | Qual decisão mais pesou? | Decidir pela média dos passos, e não só pelo último: sem isso, ela perde 20,8 pontos. Sem os blocos, perde 12,1; sem o *embedding*, 8,8. | o-que-fez-a-rnn-funcionar
- RNN | O ganho do *embedding* vem só de a rede ficar maior? | Não. Entre redes de tamanho parecido, ele rende de 7,3 a 8,3 pontos. | o-ganho-do-embedding-vem-de-ter-mais-parametros

### 2. O que pesa mais: o modelo ou a representação?
- RNN | Alinhar os bytes pelo cabeçalho PE ajuda? | Sim, fora da mesma coleta: 5,1 pontos em 2024, 3,5 no RanDS e 7,6 no MarauderMap + Goodware. | por-que-os-campos-ganham-a-posicao-dos-bytes
- RNN | Com os campos em sequência, a ordem importa? | Não. Com os campos na ordem do cabeçalho ou embaralhados, nenhuma diferença é significativa. | a-ordem-dos-campos-importa-para-uma-rede-recorrente
- RNN | A CNN do grupo vai melhor? | Em média, sim: 0,967 contra 0,941 na mesma coleta. A diferença só é significativa na AUC. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- RNN | Pôr convoluções antes da parte recorrente ajuda? | A média sobe, de 0,941 para 0,955 na mesma coleta, mas sem diferença significativa. | a-cnn-do-grupo-supera-as-redes-recorrentes-e-por-que
- RNN | Em que partes do arquivo ela se apoia? | Sobretudo no cabeçalho opcional. | em-que-partes-do-arquivo-os-modelos-se-apoiam

### 3. O resultado vale fora da coleta?
- RNN | Ela reconhece famílias que nunca viu? | Em parte. A média cai para 0,838, sem diferença significativa para a GRU e o Random Forest com os mesmos bytes. | os-modelos-generalizam
- RNN | Funciona em arquivos de outros grupos? | Bem menos. No RanDS, ela detecta 84% dos ransomwares e acusa 34% dos programas legítimos; no MarauderMap + Goodware, 66% e 26%. | os-modelos-funcionam-em-dados-de-outros-grupos
- RNN | Treinar com muito mais arquivos resolve? | É a que mais ganha: no MarauderMap + Goodware, vai de 0,646 a 0,842, em 3 divisões. | o-que-muda-com-mais-dados-no-treino
- RNN | Ela reconhece ransomware ou a origem dos programas? | Muito é a origem. Diante de programas legítimos de origem nova, ela cai de 0,838 para 0,544. | o-modelo-reconhece-ransomware-ou-a-origem-dos-programas
- RNN | Com mais origens no treino, isso diminui? | Parece que sim: no RanDS, ela vai de 0,902 para 0,801, queda sem significância. | com-mais-origens-no-treino-a-dependencia-diminui
- RNN | Ela separa ransomware de outros malwares? | Mal. Acusa 68% dos outros malwares e 84% dos ransomwares. | os-modelos-acusam-tambem-outros-tipos-de-malware
- RNN | E se ela treinar também com outros malwares? | Separa dentro do RanDS, mas passa a deixar escapar ransomware de fora: no MarauderMap, a detecção cai de 75% para 42%. | da-para-separar-ransomware-de-outro-malware-se-o-modelo-aprender-o-que-e-outro-m
- RNN | Treinada no passado, ela funciona no futuro? | Para famílias conhecidas, sim (91% detectados). Para as novas, mal: 22%. | um-modelo-treinado-no-passado-funciona-no-futuro
- RNN | Mais dados corrigem o ponto fraco em 64 bits? | Só em parte: no MarauderMap, a detecção em 64 bits vai de 47% a 59%, e a de 32 bits fica em 76%. | o-ponto-fraco-em-64-bits-foi-corrigido

### 4. Quais são os limites?
- RNN | Editar o cabeçalho engana a rede? | Sim. Com 20 tentativas por arquivo, a detecção cai de 94% para 53%. | um-atacante-consegue-escapar-editando-o-cabecalho
- RNN | Alinhar os bytes protege do ataque? | Pouco. Com 20 tentativas, a detecção vai de 53% para 62%, sem diferença significativa. Análise posterior ao TCC. | alinhar-os-bytes-protege-contra-o-ataque
- RNN | Há defesa? | Contra esse ataque, sim. Treinada sem os campos editáveis, ela vai de 0,940 para 0,950 na mesma coleta. Contra um atacante que conhece a defesa, não foi testada. | ha-defesa
- RNN | Treinar com mais dados protege do ataque? | Não. Em 3 divisões, a detecção dos atacados cai de 68% para 43%. | mais-dados-no-treino-protegem-contra-o-ataque
- RNN | Serviria num antivírus, com pouco alarme falso? | Não. Com a meta de 1% de alarme falso, a detecção cai de 94% para 51%. | quanto-se-detecta-com-poucos-falsos-positivos
- RNN | E se ransomware for raro? | Com 1 ransomware em cada mil programas do RanDS, seriam 406 alarmes falsos para cada detecção. | ransomware-raro
- RNN | Arquivos quase iguais inflam o resultado? | Na média, sim: 0,929 na divisão comum e 0,837 com os quase iguais do mesmo lado, sem significância. | arquivos-quase-iguais-no-treino-e-no-teste-inflam-o-resultado
- RNN | Dá para dizer que RNN e GRU são equivalentes? | Só dentro de uma margem de 2,3 pontos na mesma coleta e de 10,2 com famílias nunca vistas. | equivalencia-e-bootstrap-em-dois-niveis
