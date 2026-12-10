# Detecção de ransomware pelo cabeçalho de executáveis

Dá para saber se um programa é ransomware **sem executá-lo**, olhando só os primeiros 1.024 bytes do arquivo?

Este é o experimento do meu Trabalho de Conclusão de Curso na UFPA, orientado pelo Prof. Claudomiro de Souza de Sales Júnior.
Comparei redes neurais recorrentes (RNN, LSTM, GRU), redes convolucionais e modelos tradicionais, e depois tentei derrubar
os meus próprios resultados: com duplicatas removidas, famílias nunca vistas, dados de outros grupos e um ataque ao cabeçalho.

**Resposta curta:** dá, com ressalvas. O teste de laboratório passa de 94% de acurácia balanceada, mas cai bastante em
dados de outras fontes, e editar o cabeçalho engana os modelos.

*Python · PyTorch · scikit-learn*

## O que descobri

### 1. Dá para detectar só pelo cabeçalho?

Sim. A RNN chega a 0,941 de acurácia balanceada, sem diferença significativa para a GRU (0,944) e o Random Forest (0,951).
O melhor resultado veio de um Random Forest que recebe 41 campos interpretados do cabeçalho em vez dos bytes crus: **0,986**.
Olhar o arquivo inteiro não acrescentou nada.

### 2. O resultado é confiável?

Em parte. Havia 308 amostras duplicadas, que vazavam do treino para o teste e foram removidas. E cerca de 60% dos programas
legítimos do dataset são componentes do Windows: diante de programas de outra origem, os modelos dão muitos alarmes falsos.
Com famílias de ransomware que não apareceram no treino, todos perdem desempenho.

![Acurácia no teste interno, com famílias nunca vistas e no conjunto de 2024](docs/figuras/comparacao_protocolos.png)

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
Apagar esses campos da entrada anula o ataque quase sem custo. Treinar com mais dados não protege.

![Detecção antes e depois do ataque ao cabeçalho](docs/figuras/adulteracao.png)

## Onde ver mais

| O quê | Onde |
|---|---|
| Tabelas e gráficos, com as respostas em linguagem direta | [notebook de resultados](experimento/analises/resultados_TCC_ransomwares.ipynb) |
| Registro completo das decisões e das 32 análises, com testes estatísticos e limitações | [docs/DECISOES.md](docs/DECISOES.md) |
| Código, como rodar e índice das análises | [experimento/](experimento/README.md) |

## Como rodar

```bash
cd experimento
pip install -r requirements.txt
python main.py
```

O comando treina as redes recorrentes e os modelos de referência a partir do CSV incluído no repositório. As análises com
dados de outros grupos exigem baixar as bases (ver [experimento/data/README.md](experimento/data/README.md)).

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
