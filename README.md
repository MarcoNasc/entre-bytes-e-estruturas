# Entre bytes e estruturas: uma investigação experimental sobre representações para detecção estática de ransomwares

Código, resultados e registro de decisões do meu Trabalho de Conclusão de Curso em Ciência da Computação na UFPA,
orientado pelo Prof. Claudomiro de Souza de Sales Júnior.

Dá para saber se um programa é ransomware **sem executá-lo**, olhando só os primeiros 1.024 bytes do arquivo?

## Escopo

O trabalho começou como um estudo de redes neurais recorrentes: a ideia era ler os primeiros 1.024 bytes de executáveis
do Windows (formato PE) como uma sequência e verificar se uma RNN, uma LSTM ou uma GRU separam ransomwares de programas
legítimos. Com ajustes na representação (bytes agrupados em blocos, *embedding* e média das saídas), a RNN passou de
0,634 para 0,941 de acurácia balanceada, mas nem ela nem as outras redes superaram um Random Forest treinado sobre os
mesmos bytes.

Ao investigar o porquê, a pergunta mudou de lugar. O que mais pesava no resultado não era o modelo, e sim a forma de
apresentar o cabeçalho: como bytes crus, como bytes alinhados pela assinatura PE ou como campos interpretados. O trabalho
passou, então, a comparar essas representações em vários algoritmos (redes recorrentes, redes convolucionais, Transformer,
árvores, *boosting*, vizinhos mais próximos e modelos de fundação tabulares) e a medir quanto do desempenho se mantém fora
das condições de laboratório: com famílias de ransomware e origens de programas legítimos que o treino não viu, com dados
de outros grupos de pesquisa e com o cabeçalho adulterado.

Toda a análise é **estática**: nenhum arquivo foi executado, e a ordem dos bytes é a posição no arquivo, não a passagem
do tempo.

**Resposta curta:** dá, com ressalvas. Na mesma coleta, os modelos passam de 94% de acurácia balanceada, e a forma de
representar o cabeçalho importa mais que a arquitetura. Mas o desempenho cai bastante em dados de outras fontes, e editar
o cabeçalho engana os modelos.

*Python · PyTorch · scikit-learn*

## O que descobri

### 1. Dá para detectar só pelo cabeçalho?

Sim. A RNN chega a 0,941 de acurácia balanceada, sem diferença significativa para a GRU (0,944) e o Random Forest (0,951).
O melhor resultado veio de um Random Forest que recebe 41 campos interpretados do cabeçalho em vez dos bytes crus: **0,986**.
Olhar o arquivo inteiro não acrescentou nada.

Boa parte da vantagem dos campos vem só de cada um ocupar sempre a mesma posição: alinhar os bytes pela assinatura PE
fecha a maior parte da distância nos modelos de árvores, e uma rede simples sobre os campos alcança o Random Forest.
Neste problema, a forma de apresentar a entrada pesou mais que a arquitetura do modelo.

### 2. O resultado é confiável?

Em parte. Havia 308 amostras duplicadas, que vazavam do treino para o teste e foram removidas. E cerca de 60% dos programas
legítimos do dataset são componentes do Windows: diante de programas de outra origem, os modelos dão muitos alarmes falsos.
Com famílias de ransomware que não apareceram no treino, todos perdem desempenho. Quando o teste traz também programas
legítimos de origens que o treino não viu, o Random Forest com campos cai de 0,962 para 0,641, e os modelos sobre bytes
ficam perto do acaso.

![Acurácia na mesma coleta, com famílias nunca vistas e no conjunto de 2024](docs/figuras/comparacao_protocolos.png)

### 3. Funciona com dados de outros grupos?

Pior. Em três bases de outros autores, todos os modelos perdem desempenho. O Random Forest com campos fica entre os melhores,
com 0,83 e 0,87.

![Acurácia em dados de outros grupos](docs/figuras/testes_externos.png)

### 4. Mais dados resolvem?

Ajudam, mas não resolvem. Treinar também com o RanDS leva a RNN de 0,65 para 0,84 em fontes fora do treino. Famílias novas
continuam bem mais difíceis.

![Efeito de treinar com mais dados](docs/figuras/treino_ampliado.png)

*Círculo vazio: treino só com o dataset original. Círculo cheio: com o RanDS também.*

O ganho de acrescentar arquivos diminui rápido: de 15 mil para 34 mil, é de no máximo 4 pontos em fontes fora do treino.

![Acurácia conforme o tamanho do treino](docs/figuras/curva_aprendizado.png)

### 5. Dá para enganar o modelo?

Sim. O Windows ignora vários campos do cabeçalho; copiando-os de um programa legítimo, a detecção da GRU cai de 94% para 17%.
Apagar esses campos da entrada anula o ataque quase sem custo, mas não um atacante que conheça essa defesa: copiando
versões e tamanhos, a detecção do Random Forest com campos defendido cai para 69%. Treinar com mais dados não protege.

![Detecção antes e depois do ataque ao cabeçalho](docs/figuras/adulteracao.png)

## Onde ver mais

| O quê | Onde |
|---|---|
| Tabelas e gráficos, com as respostas em linguagem direta | [notebook de resultados](experimento/analises/resultados_TCC_ransomwares.ipynb) |
| Registro completo das decisões e das 50 análises, com testes estatísticos e limitações | [experimento/DECISOES.md](experimento/DECISOES.md) |
| Código, como rodar, índice das análises e ordem de execução | [experimento/](experimento/README.md) |
| Métricas por divisão e por rodada, configurações e logs de cada execução | [experimento/results/](experimento/results/README.md) |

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

## Licença

O código está sob a licença [MIT](LICENSE). Os dados seguem as licenças dos seus autores.

**Autor:** Marco Aurélio Lima do Nascimento Jr.
