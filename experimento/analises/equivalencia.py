"""Equivalência (TOST) e bootstrap em dois níveis (A37). Ver ../DECISOES.md (A37).

Perguntas:
  1. "Não houve diferença significativa" não é "são equivalentes". Dentro de que margem os modelos
     comparados podem ser considerados equivalentes?
  2. Os intervalos de A9, A21, A34 e A35 nos conjuntos fixos usam a média das 20 seeds e medem só a
     variação de quais amostras compõem o teste. Somando a variação do treino (sorteio das seeds), alguma
     conclusão muda?

Definido ANTES de rodar:
  parte 1      mesma coleta e famílias nunca vistas, com as diferenças por divisão ou rodada já salvas:
                 A6   GRU − RNN, RANDOM_FOREST − RNN, RANDOM_FOREST − GRU (comparacao_modelos.py)
                 A33  HIST_GB, XGBOOST, KNN_1, KNN_5 contra RANDOM_FOREST e GRU (modelos_classicos.py)
                 A35  modelos com campos contra CAMPOS, só mesma coleta (algoritmos_campos.py)
               TOST com o erro-padrão de Nadeau e Bengio (razão teste/treino 0,15/0,70 e 0,20/0,60):
               p = maior dos dois testes t unilaterais contra −Δ e +Δ, com Holm em cada análise e protocolo.
               Margens: Δ = 2 pontos na mesma coleta (a inflação produzida pelas cópias exatas, D1, foi de 0,7 a
               2,3 pontos: diferenças menores que um artefato conhecido da preparação dos dados não têm
               importância prática) e Δ = 5 pontos com famílias nunca vistas (o desvio entre rodadas é de 6 a
               9 pontos). As margens foram escolhidas depois de conhecidos os resultados; por isso, a saída
               principal é a MENOR MARGEM DE EQUIVALÊNCIA: o maior valor absoluto do intervalo de 90%, que não
               depende de escolha.
  parte 2      conjuntos fixos (2024, RanDS, MarauderMap + Goodware), com as previsões por amostra:
               bootstrap em dois níveis: em cada um dos 2.000 sorteios, sorteiam-se as 20 seeds com reposição,
               as famílias de ransomware (no MarauderMap, amostras) e os programas legítimos; a métrica é a
               média, entre as seeds sorteadas, da acurácia balanceada de cada seed nas amostras sorteadas.
               O de um nível (A34, A35) fixa as 20 seeds. Comparações: as 3 da A6, as 11 da A34 e as 5 da
               pergunta 1 da A35. Saídas: IC de 95% nos dois métodos, p do bootstrap com Holm por análise e
               conjunto, menor margem de equivalência (IC de 90% de dois níveis) e quais conclusões mudam.

Uso (a partir de experimento/; só CPU):
    python analises/equivalencia.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.boosting_robustez import COMPARISONS as A34  # noqa: E402
from analises.testes_externos import load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from analises.teste_estatistico import holm  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "equivalencia"
SEEDS = list(range(42, 62))
N_BOOTSTRAP = 2000
RATIO = {"mesma_coleta": 0.15 / 0.70, "familias": 0.20 / 0.60}
MARGIN = {"mesma_coleta": 0.02, "familias": 0.05, "fixo": 0.02}
A6 = [("GRU", "RNN"), ("RANDOM_FOREST", "RNN"), ("RANDOM_FOREST", "GRU")]
A33 = [(a, b) for a in ["HIST_GB", "XGBOOST", "KNN_1", "KNN_5"] for b in ["RANDOM_FOREST", "GRU"]]
A35 = [(m, "CAMPOS") for m in ["XGB_CAMPOS", "HGB_CAMPOS", "LOGREG_CAMPOS", "KNN1_CAMPOS", "KNN5_CAMPOS"]]


# ---------------------------------------------------------------- parte 1

def tost(d, ratio, margin):
    """TOST com o erro-padrão corrigido de Nadeau e Bengio; devolve p, IC de 90% e a menor margem."""
    d = np.asarray(d, float)
    k, mean = len(d), d.mean()
    se = d.std(ddof=1) * np.sqrt(1 / k + ratio)
    p_low = stats.t.sf((mean + margin) / se, k - 1)   # H0: diferença <= -margem
    p_high = stats.t.cdf((mean - margin) / se, k - 1)  # H0: diferença >= +margem
    half = stats.t.ppf(0.95, k - 1) * se
    return {"mean_difference": mean, "ci90_low": mean - half, "ci90_high": mean + half,
            "p_tost": max(p_low, p_high), "menor_margem": max(abs(mean - half), abs(mean + half))}


def part_one():
    sources = []
    a6 = pd.read_csv(RESULTS / "comparacao_modelos" / "metricas_por_rodada.csv")
    a6["protocol"] = a6.protocol.replace({"principal": "mesma_coleta", "familia": "familias"})
    a6["key"] = a6["round"].astype(str)
    sources.append(("A6", a6, A6, ["mesma_coleta", "familias"]))
    a33 = pd.read_csv(RESULTS / "modelos_classicos" / "metricas_por_rodada.csv")
    a33["key"] = a33.seed.astype(str) + "_" + a33.get("fold", pd.Series(index=a33.index)).fillna(-1).astype(int).astype(str)
    sources.append(("A33", a33, A33, ["mesma_coleta", "familias"]))
    a35 = pd.read_csv(RESULTS / "algoritmos_campos" / "mesma_coleta_por_seed.csv").assign(protocol="mesma_coleta")
    a35["key"] = a35.seed.astype(str)
    sources.append(("A35", a35, A35, ["mesma_coleta"]))

    rows = []
    for analysis, table, pairs, protocols in sources:
        for protocol in protocols:
            wide = table[table.protocol == protocol].pivot_table(index="key", columns="model", values="balanced_accuracy")
            part = []
            for a, b in pairs:
                d = (wide[a] - wide[b]).dropna()
                part.append({"analise": analysis, "protocolo": protocol, "a": a, "b": b, "rodadas": len(d),
                             "margem": MARGIN[protocol], **tost(d, RATIO[protocol], MARGIN[protocol])})
            part = pd.DataFrame(part)
            part["p_tost_holm"] = holm(part.p_tost)
            rows.append(part)
    return pd.concat(rows, ignore_index=True)


# ---------------------------------------------------------------- parte 2

def load_cubes(labels, n_2024):
    """{modelo: (seeds, [teste interno, 2024, externos])}, no formato de boosting_robustez.py."""
    cubes = {}
    for folder, prefix in [("boosting_robustez", "previsoes_"), ("algoritmos_campos", "classicos_")]:
        loaded = [np.load(RESULTS / folder / "parciais" / f"{prefix}{s}.npz") for s in SEEDS]
        for m in loaded[0].files:
            if m not in cubes:
                cubes[m] = np.stack([l[m] for l in loaded])
    p24 = pd.read_csv(RESULTS / "teste_externo_2024" / "previsoes.csv")
    p24 = p24[p24.set == "externo"]
    for m in ["GRU", "RNN"]:
        rows = []
        for seed in SEEDS:
            saved = np.load(RESULTS / "testes_externos" / "parciais" / f"{seed}_{m}.npy")
            n_test = len(split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=seed).y_test)
            g = p24[(p24.model == m) & (p24.seed == seed)].sort_values("sample").probability.to_numpy()
            assert len(g) == n_2024
            rows.append(np.r_[saved[:n_test], g, saved[n_test:]])
        cubes[m] = np.stack(rows)
    return cubes


def two_level(cube, pos, neg, groups, rng):
    """Sorteios da acurácia balanceada: um nível (seeds fixas) e dois níveis (seeds sorteadas)."""
    models = list(cube)
    detected = np.stack([cube[m][:, pos] >= 0.5 for m in models]).astype(float)   # (M, K, P)
    correct = np.stack([cube[m][:, neg] < 0.5 for m in models]).astype(float)     # (M, K, N)
    _, groups = np.unique(groups, return_inverse=True)
    G, K = groups.max() + 1, len(SEEDS)
    sums = np.stack([[np.bincount(groups, weights=detected[i, k], minlength=G) for k in range(K)]
                     for i in range(len(models))])                                # (M, K, G)
    sizes = np.bincount(groups, minlength=G)
    one, two = np.empty((N_BOOTSTRAP, len(models))), np.empty((N_BOOTSTRAP, len(models)))
    for b in range(N_BOOTSTRAP):
        g = np.bincount(rng.integers(0, G, G), minlength=G)
        w = np.bincount(rng.integers(0, len(neg), len(neg)), minlength=len(neg))
        s = np.bincount(rng.integers(0, K, K), minlength=K)
        ba = (sums @ g / (sizes @ g) + correct @ w / w.sum()) / 2                   # (M, K)
        one[b] = ba.mean(1)
        two[b] = ba @ s / s.sum()
    observed = (detected.mean((1, 2)) + correct.mean((1, 2))) / 2
    return pd.Series(observed, index=models), pd.DataFrame(one, columns=models), pd.DataFrame(two, columns=models)


def part_two(cubes, info, info24, n_test, n_2024):
    rng = np.random.default_rng(0)
    sets = {"2024": (np.flatnonzero(info24.GR == 1), np.flatnonzero(info24.GR == 0),
                     info24.family[info24.GR == 1].to_numpy(), n_test)}
    for name, (pos, neg) in test_sets(info).items():
        fam = np.arange(len(pos)) if name == "outras_fontes" else info.family.to_numpy()[pos]
        sets[name] = (pos, neg, fam, n_test + n_2024)
    families = {"A6": A6, "A34": A34, "A35": A35}
    rows = []
    for name, (pos, neg, fam, offset) in sets.items():
        observed, one, two = two_level({m: c[:, offset:] for m, c in cubes.items()}, pos, neg, fam, rng)
        for analysis, pairs in families.items():
            part = []
            for a, b in pairs:
                d1, d2 = one[a] - one[b], two[a] - two[b]
                row = {"conjunto": name, "analise": analysis, "a": a, "b": b, "diferenca": observed[a] - observed[b]}
                for tag, d in [("um_nivel", d1), ("dois_niveis", d2)]:
                    low, high = np.percentile(d, [2.5, 97.5])
                    row |= {f"ic95_low_{tag}": low, f"ic95_high_{tag}": high,
                            f"p_{tag}": max(2 * min((d <= 0).mean(), (d >= 0).mean()), 1 / N_BOOTSTRAP)}
                low90, high90 = np.percentile(d2, [5, 95])
                row |= {"ic90_low_dois_niveis": low90, "ic90_high_dois_niveis": high90,
                        "menor_margem": max(abs(low90), abs(high90)),
                        "equivalente_2_pontos": bool(low90 > -MARGIN["fixo"] and high90 < MARGIN["fixo"])}
                part.append(row)
            part = pd.DataFrame(part)
            for tag in ["um_nivel", "dois_niveis"]:
                part[f"p_holm_{tag}"] = holm(part[f"p_{tag}"])
            part["muda"] = (part.p_holm_um_nivel < 0.05) != (part.p_holm_dois_niveis < 0.05)
            rows.append(part)
    return pd.concat(rows, ignore_index=True)


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    one = part_one()
    one.to_csv(OUTPUT_DIR / "tost_divisoes.csv", index=False)

    from analises.teste_externo_2024 import load_external as load_2024
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    _, _, info24 = load_2024(features)
    _, info = load_external()
    n_test = len(split_dataset(features, labels, random_state=42).y_test)
    cubes = load_cubes(labels, len(info24))
    needed = {m for pairs in (A6, A34, A35) for pair in pairs for m in pair}
    cubes = {m: c for m, c in cubes.items() if m in needed}
    two = part_two(cubes, info, info24, n_test, len(info24))
    two.to_csv(OUTPUT_DIR / "bootstrap_dois_niveis.csv", index=False)

    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 200)
    cols1 = ["analise", "protocolo", "a", "b", "mean_difference", "ci90_low", "ci90_high", "menor_margem", "margem", "p_tost_holm"]
    print("Parte 1, TOST (pontos = x100):\n", one[cols1].round(4).to_string(index=False))
    cols2 = ["conjunto", "analise", "a", "b", "diferenca", "ic95_low_um_nivel", "ic95_high_um_nivel",
             "ic95_low_dois_niveis", "ic95_high_dois_niveis", "p_holm_um_nivel", "p_holm_dois_niveis", "menor_margem", "muda"]
    print("\nParte 2, bootstrap:\n", two[cols2].round(4).to_string(index=False))
    width = ((two.ic95_high_dois_niveis - two.ic95_low_dois_niveis) / (two.ic95_high_um_nivel - two.ic95_low_um_nivel))
    print(f"\nLargura do IC de dois níveis / um nível: mediana {width.median():.2f} (de {width.min():.2f} a {width.max():.2f})")
    print(f"Conclusões que mudam: {int(two.muda.sum())} de {len(two)}")
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
