# Dados do experimento

## Origem

*Ransomware PE Header Feature Dataset* (Moreira, Moreira e Sales Jr., 2023), Mendeley Data,
DOI [10.17632/p3v94dft2y.1](https://doi.org/10.17632/p3v94dft2y.1).

- 2.157 amostras: 1.134 benignas (goodware) e 1.023 de ransomware
- 25 famílias de ransomware
- 1.024 bytes iniciais de cada executável PE como características

Distribuído pelos autores sob licença [CC BY 4.0](http://creativecommons.org/licenses/by/4.0). Este repositório inclui
só o CSV e a lista de hashes, sem alterações.

## Organização

```
data/
├── raw/                                   dados originais, nunca editados
│   ├── pe_header_dataset_original.zip     download original (~877 MB)
│   └── pe_header_dataset/                 conteúdo extraído do ZIP
│       ├── Ransomware_headers.csv         ← único arquivo usado pelo experimento
│       ├── IDs_sha256sum.txt              hashes SHA-256 das amostras
│       └── Executable Files/              ⚠️ executáveis reais (ver aviso abaixo)
├── interim/                               (criar se precisar) dados intermediários
└── processed/                             (criar se precisar) dados prontos para o modelo
```

## Colunas do CSV

| Coluna | Conteúdo | Uso no modelo |
|---|---|---|
| `ID` | identificador da amostra | **excluir** (faixas diferentes por classe → vazamento) |
| `filename` | nome / hash do executável | **excluir** |
| `GR` | rótulo: `0` = goodware, `1` = ransomware | alvo |
| `family` | família do ransomware | **excluir** (revela a classe) |
| `0` … `1023` | valor de cada byte (0–255) | entradas |

`src/dataset.py` já remove `ID`, `filename`, `GR` e `family` das entradas.

## Conjunto de teste de 2024

*Ransomware Combined Structural Feature Dataset*, mesmo grupo de pesquisa,
DOI [10.17632/yzhcvn7sj5.3](https://doi.org/10.17632/yzhcvn7sj5.3). Só o conjunto de teste é usado (A9 em `../../docs/DECISOES.md`).
`analises/extrair_teste_2024.py` lê o ZIP em memória e grava em `processed/`:

- `teste_2024_headers.csv`: os 1.024 primeiros bytes das 518 amostras
- `teste_2024_metadados.csv`: informações de cada amostra

⚠️ O ZIP original (ignorado pelo Git) também contém ransomware de verdade. Não extrair nem versionar.

## Bases de outros grupos (A21 e A22)

RanDS, MarauderMap e Goodware Dataset, guardadas fora do repositório. `analises/extrair_testes_externos.py` lê os ZIPs em
memória e grava em `processed/`:

- `externos_headers.npy`: os 1.024 primeiros bytes das 58.471 amostras mantidas
- `externos_metadados.csv`: fonte, rótulo (0 legítimo, 1 ransomware, 2 outro malware), família e outras informações
- `externos_filtros.csv`: quantos arquivos saíram por cada motivo

⚠️ As três bases contêm malware ativo. Não extrair os ZIPs.

## ⚠️ Executáveis reais

`raw/pe_header_dataset/Executable Files/Ransomware/Ransomware.zip` contém **ransomware de verdade**
(senha no `DANGER.txt`). Não extrair fora de uma máquina virtual isolada. O experimento não precisa
desses arquivos: ele treina só a partir do CSV.
