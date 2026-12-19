---
titulo: Random Forest
subtitulo: 500 árvores fazem perguntas sobre os valores do cabeçalho, e cada uma dá um voto.
modelos: RANDOM_FOREST
leitura: RANDOM_FOREST
foco: RANDOM_FOREST
ataque: CAMPOS, RF_ALINHADO, RANDOM_FOREST
campos:
  - e_lfanew | Início do cabeçalho PE | num
  - machine | Código do processador | num
  - n_secoes | Número de seções | num
  - timestamp | Data de compilação | data
  - tam_cab_opcional | Tamanho do cabeçalho opcional | num
  - characteristics | Características do arquivo | num
  - magic | Formato do cabeçalho opcional | num
  - linker | Versão do linker | versao
  - linker_major | Versão principal do linker | num
  - size_of_code | Tamanho do código | num
  - entry_point | Ponto de entrada | num
  - image_base | Endereço de carga | num
  - section_alignment | Alinhamento das seções na memória | num
  - file_alignment | Alinhamento das seções no disco | num
  - os_major | Versão mínima do sistema | num
  - subsystem_major | Versão do subsistema | num
  - size_of_image | Tamanho na memória | num
  - size_of_headers | Tamanho dos cabeçalhos | num
  - checksum | Checksum | num
  - subsystem | Subsistema | num
  - dll_characteristics | Permissões de segurança | num
  - rich | Rich header | sim
  - rich_entradas | Ferramentas no Rich header | num
  - secoes_exec_e_gravavel | Seções executáveis e graváveis | num
  - secoes_incomuns | Seções de nome incomum | num
  - stub_borland | stub da Borland | sim
  - dir_export | tabela de exportação | sim
  - dir_import | tabela de importação | sim
  - dir_resource | recursos | sim
  - dir_exception | tabela de exceções | sim
  - dir_security | assinatura digital | sim
  - dir_reloc | tabela de realocação | sim
  - dir_debug | dados de depuração | sim
  - dir_architecture | dados de arquitetura | sim
  - dir_globalptr | ponteiro global | sim
  - dir_tls | dados por thread (TLS) | sim
  - dir_load_config | configuração de carga | sim
  - dir_bound_import | importação vinculada | sim
  - dir_iat | tabela de endereços de importação | sim
  - dir_delay_import | importação adiada | sim
  - dir_clr | cabeçalho .NET | sim
---

## leitura: Como a floresta decide

Em vez dos bytes, este Random Forest recebe **41 valores lidos do cabeçalho**: datas, versões, tamanhos, permissões. Cada árvore faz
uma sequência de perguntas sobre eles, e a resposta de uma define a próxima. No fim do caminho está o **voto**. A floresta tem 500
árvores, cada uma treinada com uma amostra diferente dos arquivos, e a decisão é a fração delas que vota em ransomware.

{{leitura}}

Não é um desenho: são as 500 árvores de uma das 20 rodadas, com os mesmos dois arquivos reais das outras páginas. O modelo foi treinado
de novo para esta página, porque não tinha sido salvo, e repetiu exatamente as previsões registradas. São dois arquivos e uma rodada:
mostram **como** a floresta decide, e não o quanto ela acerta.

## desempenho: Como ele se sai

O mesmo algoritmo recebeu três versões da mesma informação. Troque a entrada e veja os pontos se moverem: é o resultado central do
trabalho. São cinco testes, os mesmos para todos os modelos, e o primeiro é o mais fácil. Cada ponto claro é uma rodada de treino e
teste; o ponto maior é a média. A medida é a **acurácia balanceada**: 0,5 é sorteio e 1,0 é acertar tudo.

{{desempenho}}

## foco: Para onde ele olha

Esta análise usa o Random Forest que recebe os **bytes crus**. Cada barra é um bloco de 16 bytes, e a altura mostra quanto ele piora
quando aquele bloco é embaralhado entre os arquivos do teste.

{{foco}}

Repare na escala: aqui a maior queda é de 0,2 ponto de AUC, bem menos que na [GRU](gru.html#foco) ou na [RNN](rnn.html#foco). O Random
Forest distribui a decisão, e nenhum bloco sozinho faz muita falta. [Como os modelos se comparam →](../completo.html#em-que-partes-do-arquivo-os-modelos-se-apoiam)

## ataque: Sob ataque

O autor de um ransomware pode editar partes do cabeçalho que o Windows ignora. De cada 100 ransomwares, quantos o Random Forest ainda
detecta?

{{ataque}}

Com os 41 campos ou com os bytes alinhados, ele resiste bem mais que com os bytes crus, mas também perde. As edições foram feitas só em memória, e não foi verificado se o
ransomware editado continua funcionando. [O ataque e a defesa na versão completa →](../completo.html#da-para-enganar-os-modelos-editando-o-cabecalho)

## experimentos: Os experimentos com ele

Cada item traz a pergunta, a resposta para este modelo e o caminho para os dados na versão completa.

### 1. A RNN funciona, e por quê?
- RANDOM_FOREST | Com os mesmos bytes, ele supera a RNN? | Em média, por 1,0 ponto: 0,951 contra 0,941 na mesma coleta, sem diferença significativa. | a-rnn-se-compara-aos-outros-modelos

### 2. O que pesa mais: o modelo ou a representação?
- RANDOM_FOREST | Bytes crus ou campos? | Campos. Eles rendem 3,5 pontos na mesma coleta e 14,8 com famílias nunca vistas, as duas diferenças significativas. | bytes-crus-ou-campos-interpretados
- RANDOM_FOREST | Por que os campos ganham? | Em grande parte, pela posição. Só alinhar os bytes rende 2,4 pontos na mesma coleta e 13,5 no RanDS. | por-que-os-campos-ganham-a-posicao-dos-bytes
- RANDOM_FOREST | O ganho vem de jogar fora os bytes que o alinhamento descarta? | Não. Zerar esses bytes sem alinhar muda no máximo 0,2 ponto. | o-ganho-do-alinhamento-vem-dos-bytes-que-ele-descarta
- RANDOM_FOREST | Juntar campos e bytes alinhados ajuda? | Depende do teste: no MarauderMap + Goodware, vai de 0,866 a 0,885; em 2024, cai de 0,944 para 0,922. | campos-e-bytes-alinhados-juntos
- RANDOM_FOREST | Os outros modelos que leem cada posição como uma coluna também ganham com o alinhamento? | Sim, todos: no RanDS, de 2,9 pontos (5 vizinhos) a 18,0 (HistGradientBoosting). Nas redes, o ganho é bem menor. Análise posterior ao TCC. | o-alinhamento-ajuda-os-outros-modelos
- RANDOM_FOREST | Ele depende de bytes vizinhos ficarem juntos? | Não. Com as posições trocadas, o resultado é o mesmo; as redes pioram. | a-vantagem-da-cnn-vem-da-imagem
- RANDOM_FOREST | Olhar o arquivo inteiro ajuda? | Não. Com características do arquivo inteiro, ele tem 0,983 na mesma coleta; com os 41 campos do início, 0,986. | olhar-o-arquivo-inteiro-ajuda
- RANDOM_FOREST | Outro algoritmo aproveita melhor os campos? | Sem pré-treinamento, nenhum. O TabPFN e o TabICL ganham no RanDS, por 4,9 e 3,9 pontos, e perdem no MarauderMap + Goodware. | outros-algoritmos-sobre-os-campos
- RANDOM_FOREST | Ajustar os parâmetros muda algo? | Não: 0,984 ajustado e 0,986 com os parâmetros padrão, na mesma coleta. | boosting-com-o-mesmo-orcamento-de-ajuste
- RANDOM_FOREST | Juntar com a CNN do grupo ajuda? | Não. No RanDS, a média dos dois fica em 0,799, e ele sozinho, em 0,832. | juntar-o-random-forest-com-campos-e-a-cnn-ajuda
- RANDOM_FOREST | Em que partes do arquivo ele se apoia? | Com bytes crus, em várias ao mesmo tempo: nenhum bloco sozinho custa mais de 0,2 ponto de AUC. | em-que-partes-do-arquivo-os-modelos-se-apoiam

### 3. O resultado vale fora da coleta?
- RANDOM_FOREST | Ele reconhece famílias que nunca viu? | Com os campos, bem: 0,960. Com os bytes crus, cai para 0,812. | bytes-crus-ou-campos-interpretados
- RANDOM_FOREST | Funciona em arquivos de outros grupos? | Menos, mas fica entre os melhores. No RanDS, com campos, detecta 94% dos ransomwares e acusa 28% dos programas legítimos. | os-modelos-funcionam-em-dados-de-outros-grupos
- RANDOM_FOREST | Treinar com muito mais arquivos resolve? | Em parte. Com campos, vai de 0,868 a 0,897 no MarauderMap + Goodware, mas cai de 0,953 para 0,922 em 2024, em 3 divisões. | o-que-muda-com-mais-dados-no-treino
- RANDOM_FOREST | Quantos arquivos de treino bastam? | Poucos. Com 5 mil, a versão com campos já tem 0,866 nas outras fontes, mais que a GRU com 34 mil. | quantos-dados-bastam
- RANDOM_FOREST | Ele reconhece ransomware ou a origem dos programas? | Parte é a origem. Diante de programas legítimos de origem nova, a versão com campos cai de 0,962 para 0,641. | o-modelo-reconhece-ransomware-ou-a-origem-dos-programas
- RANDOM_FOREST | Com mais origens no treino, isso diminui? | Parece que sim: no RanDS, com campos, vai de 0,942 a 0,881, queda sem significância. | com-mais-origens-no-treino-a-dependencia-diminui
- RANDOM_FOREST | Vale mais ter muitos programas legítimos ou muitas origens? | Muitas origens. Com 500 programas, passar de 1 para 8 origens leva de 0,572 a 0,878. | com-mais-origens-no-treino-a-dependencia-diminui
- RANDOM_FOREST | E treinado só com programas do Windows? | Acusa quase todos os outros: com bytes crus, 92,6% dos programas legítimos de outras fontes. | o-vies-de-origem-dos-goodwares
- RANDOM_FOREST | Ele separa ransomware de outros malwares? | Não. Com campos, acusa 80% dos outros malwares e 94% dos ransomwares. | os-modelos-acusam-tambem-outros-tipos-de-malware
- RANDOM_FOREST | E se ele treinar também com outros malwares? | Separa dentro do RanDS, mas no MarauderMap a detecção de ransomware cai de 82% para 41%. | da-para-separar-ransomware-de-outro-malware-se-o-modelo-aprender-o-que-e-outro-m
- RANDOM_FOREST | Dá para reduzir o alarme falso mudando o limiar? | Com campos, sim: no RanDS, de 28% para 10%, com a detecção indo de 94% para 87%. | da-para-reduzir-o-alarme-falso-so-mudando-o-limiar
- RANDOM_FOREST | Treinado no passado, ele funciona no futuro? | Com campos, detecta 97% das famílias conhecidas e 55% das novas, a maior taxa entre os testados. | um-modelo-treinado-no-passado-funciona-no-futuro
- RANDOM_FOREST | Mais dados corrigem o ponto fraco em 64 bits? | Não fora da coleta: no MarauderMap, com campos, a detecção em 64 bits cai de 70% para 62%. | o-ponto-fraco-em-64-bits-foi-corrigido

### 4. Quais são os limites?
- RANDOM_FOREST | Editar o cabeçalho engana o modelo? | Sim. Com 20 tentativas por arquivo, a detecção cai de 99% para 83% com campos, e de 95% para 63% com bytes crus. | um-atacante-consegue-escapar-editando-o-cabecalho
- RANDOM_FOREST | Alinhar os bytes protege do ataque? | Sim. Com 20 tentativas, a detecção vai de 63% com bytes crus para 81% com bytes alinhados, perto dos 83% com campos. Análise posterior ao TCC. | alinhar-os-bytes-protege-contra-o-ataque
- RANDOM_FOREST | Há defesa? | Contra esse ataque, sim. Sem os campos editáveis, a versão com campos fica em 0,985 na mesma coleta, mas perde em 2024: de 0,944 para 0,918. | ha-defesa
- RANDOM_FOREST | E se o atacante conhecer a defesa? | Ele edita outros bytes e leva a versão com campos a 69% de detecção. A versão com bytes crus quase não sente. | um-atacante-que-conhece-a-defesa
- RANDOM_FOREST | Treinar com mais dados protege do ataque? | Não. Em 3 divisões, a detecção dos atacados cai de 86% para 53% com campos. | mais-dados-no-treino-protegem-contra-o-ataque
- RANDOM_FOREST | Serviria num antivírus, com pouco alarme falso? | Com campos, é o que menos perde: com a meta de 1% de alarme falso, vai de 99% para 98%. Com bytes crus, de 95% para 80%. | quanto-se-detecta-com-poucos-falsos-positivos
- RANDOM_FOREST | E se ransomware for raro? | Com 1 ransomware em cada mil programas do RanDS, a versão com campos daria 294 alarmes falsos para cada detecção. | ransomware-raro
- RANDOM_FOREST | Arquivos quase iguais inflam o resultado? | Pouco com campos: 0,988 na divisão comum e 0,972 com os quase iguais do mesmo lado. Com bytes crus, de 0,950 para 0,859. | arquivos-quase-iguais-no-treino-e-no-teste-inflam-o-resultado
