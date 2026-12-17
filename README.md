# Entre bytes e estruturas: uma investigação experimental sobre representações para detecção estática de ransomwares

Código, resultados e registro de decisões do meu Trabalho de Conclusão de Curso em Ciência da Computação na UFPA,
orientado pelo Prof. Claudomiro de Souza de Sales Júnior.

Dá para saber se um programa é ransomware **sem executá-lo**, olhando só os primeiros 1.024 bytes do arquivo?

> 📖 **Para ler os resultados sem código:** a [versão curta](https://marconasc.github.io/entre-bytes-e-estruturas/) traz as
> quatro perguntas do trabalho e as respostas em poucos minutos de leitura; a
> [versão completa](https://marconasc.github.io/entre-bytes-e-estruturas/completo.html) organiza as 50 análises por essas
> perguntas, com cada uma explicada em linguagem direta.

*English summary [below](#in-english).*

## Escopo

O trabalho começou como um estudo de redes neurais recorrentes: a ideia era ler os primeiros 1.024 bytes de executáveis
do Windows (formato PE) como uma sequência e verificar se uma RNN, uma LSTM ou uma GRU separam ransomwares de programas
legítimos. A primeira versão da RNN ficou perto do acaso (0,634 de acurácia balanceada). O que a levou a 0,941 foram
escolhas sobre como entregar os bytes à rede: representar cada byte por um *embedding*, lê-los em blocos de 16 e decidir
pela média das saídas de todos os passos.

![Caminho de um arquivo pela rede recorrente, com o tamanho dos dados depois de cada etapa](docs/imagens/pipeline.png)

*Caminho de um arquivo pela rede recorrente. Embaixo de cada etapa, o tamanho dos dados depois dela.*

Mesmo assim, nem a RNN nem as outras redes superaram um Random Forest treinado sobre os mesmos bytes. Ao investigar o
porquê, a pergunta mudou de lugar. O que mais pesava no resultado não era o modelo, e sim a forma de apresentar o
cabeçalho: como bytes crus, como imagem, como bytes alinhados pela assinatura PE ou como campos interpretados. O trabalho
passou, então, a comparar essas representações em vários algoritmos (redes recorrentes, redes convolucionais, Transformer,
árvores, *boosting*, vizinhos mais próximos e modelos de fundação tabulares) e a medir quanto do desempenho se mantém fora
das condições de laboratório: com famílias de ransomware e origens de programas legítimos que o treino não viu, com dados
de outros grupos de pesquisa e com o cabeçalho adulterado.

| Representação | O que o modelo recebe |
|---|---|
| Bytes crus | os 1.024 bytes como estão no arquivo, um após o outro |
| Bytes como imagem | os mesmos bytes dispostos em 32 × 32 pixels |
| Bytes alinhados | os bytes deslocados para que o cabeçalho PE comece sempre na mesma posição |
| Campos interpretados | 41 valores lidos do cabeçalho: versões, tamanhos, datas, permissões |
| Campos em sequência | os mesmos 41 campos, um por passo de uma rede recorrente |

Toda a análise é **estática**: nenhum arquivo foi executado, e a ordem dos bytes é a posição no arquivo, não a passagem
do tempo.

**Resposta curta:** dá, com ressalvas. Na mesma coleta, os modelos passam de 94% de acurácia balanceada, e a forma de
representar o cabeçalho importa mais que a arquitetura. Mas o desempenho cai bastante em dados de outras fontes, parte do
que os modelos aprendem é a origem dos programas, e editar o cabeçalho engana os modelos.

*Python · PyTorch · scikit-learn*

## O que descobri

*Acurácia balanceada é a média entre a fração de ransomwares detectados e a fração de programas legítimos reconhecidos:
0,5 é o acaso e 1,0 é acertar tudo. As figuras são as da [página de resultados](https://marconasc.github.io/entre-bytes-e-estruturas/),
onde dá para passar o mouse e ver cada número.*

### 1. Dá para detectar só pelo cabeçalho?

Sim. A RNN chega a 0,941 de acurácia balanceada, sem diferença significativa para a GRU (0,944) e o Random Forest (0,951).
O melhor resultado veio de um Random Forest que recebe 41 campos interpretados do cabeçalho em vez dos bytes crus: **0,986**.
Olhar o arquivo inteiro (entropia, DLLs importadas, instruções) não acrescentou nada.

### 2. O que pesa mais: o modelo ou a representação?

A representação. Com o mesmo algoritmo, trocar bytes crus por campos rendeu mais do que trocar de algoritmo com os mesmos
bytes. Uma série de testes mostrou de onde vem essa vantagem:

- **Boa parte é posição.** O cabeçalho PE não começa sempre no mesmo byte, então o mesmo campo cai em posições diferentes
  de um arquivo para outro. Alinhar os bytes pela assinatura PE fecha a maior parte da distância para os campos nos
  modelos de árvores. O ganho vem de alinhar, e não dos bytes que o alinhamento descarta.
- **As redes precisam de valores decodificados.** Alinhar ajuda pouco as redes recorrentes, mas uma rede simples (MLP)
  sobre os campos alcança o Random Forest na maior parte dos testes.
- **A ordem não importa.** Uma RNN que lê os campos um por passo não supera a MLP, e embaralhar a ordem dos campos não
  muda o resultado.
- **A imagem também não.** A vantagem da CNN que trata os bytes como imagem não vem da imagem: a mesma rede em uma
  dimensão rende o mesmo. O que a ajuda é a convolução, que tolera o deslocamento dos campos.

![Posição de um mesmo campo em dois arquivos, antes e depois do alinhamento](docs/imagens/alinhamento.png)

*O traço vermelho é o mesmo campo em dois arquivos. Nos bytes crus, ele cai na posição 168 num e na 280 no outro; depois
do alinhamento, na 552 nos dois.*

### 3. O resultado é confiável?

Em parte. Havia 308 amostras duplicadas, que vazavam do treino para o teste e foram removidas. E cerca de 60% dos programas
legítimos do dataset são componentes do Windows: diante de programas de outra origem, os modelos dão muitos alarmes falsos.
Com famílias de ransomware que não apareceram no treino, todos perdem desempenho.

O teste mais duro deixa fora do treino também a origem dos programas legítimos, aproximada pela ferramenta que os
compilou. Nele, o Random Forest com campos cai de 0,962 para 0,641, e os modelos sobre bytes ficam perto do acaso: parte do
que os modelos aprendem é a marca da ferramenta, e não o que torna um programa ransomware. Numa base com muito mais origens
de programas legítimos, a queda é menor e não significativa, e a variedade de origens no treino pesa mais que a quantidade
de arquivos.

![Acurácia na mesma coleta, com famílias nunca vistas e no conjunto de 2024](docs/imagens/comparacao_protocolos.png)

*Cada ponto claro é uma rodada; o ponto cheio e a barra são a média e o desvio-padrão.*

### 4. Funciona com dados de outros grupos?

Pior. Em três bases de outros autores, todos os modelos perdem desempenho. O Random Forest com campos fica entre os melhores,
com 0,83 e 0,87. Os modelos também acusam outros tipos de malware e não os separam de ransomware: descrevem melhor
"executável suspeito" do que "ransomware".

![Acurácia em dados de outros grupos](docs/imagens/testes_externos.png)

### 5. Mais dados resolvem?

Ajudam, mas não resolvem. Treinar também com o RanDS leva a RNN de 0,65 para 0,84 em fontes fora do treino. Famílias novas
continuam bem mais difíceis.

![Efeito de treinar com mais dados](docs/imagens/treino_ampliado.png)

*Em cinza, o treino só com o dataset original; em laranja, com o RanDS também.*

O ganho de acrescentar arquivos diminui rápido: de 15 mil para 34 mil, é de no máximo 4 pontos em fontes fora do treino.

![Acurácia conforme o tamanho do treino](docs/imagens/curva_aprendizado.png)

### 6. Dá para enganar o modelo?

Sim. O Windows ignora vários campos do cabeçalho; copiando-os de um programa legítimo, a detecção da GRU cai de 94% para 17%.
Apagar esses campos da entrada anula o ataque quase sem custo, mas não um atacante que conheça essa defesa: copiando
versões e tamanhos, a detecção do Random Forest com campos defendido cai para 69%. Treinar com mais dados não protege.

![Detecção antes e depois do ataque ao cabeçalho](docs/imagens/adulteracao.png)

## Onde ver mais

| O quê | Onde |
|---|---|
| As quatro perguntas e as respostas, em poucos minutos | [versão curta](https://marconasc.github.io/entre-bytes-e-estruturas/) ([`docs/index.html`](docs/index.html)) |
| Todas as análises, organizadas pelas quatro perguntas, com tabelas e gráficos, sem código | [versão completa](https://marconasc.github.io/entre-bytes-e-estruturas/completo.html) ([`docs/completo.html`](docs/completo.html)) |
| Código, como rodar, índice das análises e ordem de execução | [experimento/](experimento/README.md) |
| Métricas por divisão e por rodada, configurações e logs de cada execução | [experimento/results/](experimento/results/README.md) |

A monografia é a versão concisa e formal do trabalho; este repositório guarda o caminho completo, com as análises que
não couberam nela.

**Registro.** O [notebook de resultados](experimento/analises/resultados_TCC_ransomwares.ipynb) traz o código que gera cada
tabela e figura das páginas, e o [DECISOES.md](experimento/DECISOES.md) registra as decisões e as 50 análises na ordem em
que foram feitas. Servem para conferir de onde vem um número; para ler os resultados, as páginas acima são mais claras.
O notebook está salvo já executado, com todas as saídas. Para rodá-lo de novo, é preciso antes recriar as previsões por
arquivo (`previsoes.csv`), que não foram publicadas por causa do tamanho; veja
[experimento/results/README.md](experimento/results/README.md#o-que-não-está-aqui).

## Como rodar

```bash
cd experimento
pip install -r requirements.txt
python main.py
```

O comando treina as redes recorrentes e os modelos de referência a partir do CSV incluído no repositório. As análises com
dados de outros grupos exigem baixar as bases (ver [experimento/data/README.md](experimento/data/README.md)). As versões
exatas das bibliotecas e da GPU usadas estão em `experimento/ambiente/`.

> **Atenção.** As bases originais contêm ransomware e outros malwares ativos. **Nenhum executável é distribuído aqui**, só
> os primeiros bytes de cada arquivo, em forma de números. Se for baixar as bases, não extraia os arquivos fora de um
> ambiente isolado.

## Dados

- *Ransomware PE Header Feature Dataset* — Moreira, Moreira e Sales Jr. (2023),
  [10.17632/p3v94dft2y.1](https://doi.org/10.17632/p3v94dft2y.1), CC BY 4.0. O CSV está em `experimento/data/raw/`.
- *Ransomware Combined Structural Feature Dataset* — mesmo grupo (2024),
  [10.17632/yzhcvn7sj5.3](https://doi.org/10.17632/yzhcvn7sj5.3), CC BY 4.0.
- RanDS, [MarauderMap](https://github.com/THU-WingTecher/MarauderMap) e
  [Goodware Dataset](https://data.mendeley.com/datasets/cv3v9szdn7/3), usados na validação externa e no treino ampliado.

## In English

**Between bytes and structures: an experimental investigation of representations for static ransomware detection.**
Undergraduate thesis in Computer Science, Federal University of Pará (UFPA), Brazil, 2026.

Can a program be identified as ransomware without running it, using only the first 1,024 bytes of the file? The work
started as a study of recurrent neural networks (RNN, LSTM, GRU) reading those bytes as a sequence. The plain RNN went
from near chance (0.634 balanced accuracy) to 0.941 once each byte was represented by an embedding, the bytes were read in
blocks of 16 and the decision averaged the outputs of all steps, but it did not outperform a Random Forest on the same
bytes (0.951). The question then shifted from the model to the representation of the input: raw bytes, bytes as an image,
bytes aligned at the PE signature, 41 parsed header fields, and those fields as a sequence, compared across recurrent
and convolutional networks, a Transformer, tree ensembles, boosting, nearest neighbors and tabular foundation models.

Main findings: the representation mattered more than the architecture (Random Forest on parsed fields: 0.986); much of the
advantage of the fields comes from each one always being in the same position, and aligning the bytes closes most of the
gap for tree models; neither field order nor the 2D image layout explains the results. Performance dropped on unseen
families and on data from other research groups, and when the origin of the legitimate programs was also held out of
training, the Random Forest on fields fell from 0.962 to 0.641: part of what the models learn is the toolchain that built
the program. Copying header fields that Windows ignores from legitimate programs evades the models (GRU detection: 94% to
17%). The text of the repository is in Portuguese; the code, results and figures are documented in the links above.

## Como citar

> NASCIMENTO JÚNIOR, Marco Aurélio Lima do. **Entre bytes e estruturas**: uma investigação experimental sobre representações
> para detecção estática de ransomwares. 2026. Trabalho de Conclusão de Curso (Bacharelado em Ciência da Computação) –
> Universidade Federal do Pará, Belém, 2026.

O arquivo [CITATION.cff](CITATION.cff) traz os mesmos dados, e o GitHub mostra a citação pronta em "Cite this repository".

## Licença

O código está sob a licença [MIT](LICENSE). Os textos, as figuras e as páginas (pasta `docs/`) estão sob a licença
[Creative Commons Atribuição 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/deed.pt-br): podem ser
copiados e adaptados para qualquer fim, desde que o trabalho seja citado. Os dados seguem as licenças dos seus autores.

**Autor:** Marco Aurélio Lima do Nascimento Jr.
