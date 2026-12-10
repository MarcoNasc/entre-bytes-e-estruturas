"""Quanto do desempenho vem de arquivos quase iguais no treino e no teste? Ver ../DECISOES.md (A20).

D1 remove só cópias idênticas. Dois cabeçalhos que diferem em poucos bytes ainda podem cair um no
treino e outro no teste. Aqui eles são agrupados: duas amostras são vizinhas se diferem em até k
posições dos 1.024 bytes, e um grupo reúne todas as ligadas por uma cadeia de vizinhas.

Protocolos, todos em validação cruzada de 5 partes (3 treino, 1 validação, 1 teste), 5 repetições:
  aleatorio        controle: divisão estratificada que ignora os grupos
  agrupado_k       cada grupo fica inteiro em uma parte (nada é descartado)
  um_por_grupo_k   as quase-duplicatas são removidas: fica a primeira amostra de cada grupo

Definido ANTES de rodar:
  k          16 (o corte já usado em A9) e 32. Escolhidos olhando só o tamanho dos grupos, sem
             nenhum resultado de modelo; até 32 nenhum grupo mistura goodware e ransomware
  modelos    RANDOM_FOREST, CAMPOS, RNN e GRU (modelos_robustez.py)
  métricas   acurácia balanceada (limiar 0,5) e AUC
  teste      t pareado corrigido de Nadeau e Bengio, agrupado_k x aleatorio, com Holm sobre
             8 hipóteses por k (4 modelos x 2 métricas). um_por_grupo é só descritivo, porque
             muda as amostras e a proporção das classes

Uso (a partir de experimento/, ambiente torch):
    python analises/quase_duplicatas.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components
from scipy.spatial.distance import pdist, squareform
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.modelos_robustez import MODELS, device_available, fit_models, save_partial, specificity  # noqa: E402
from analises.teste_estatistico import ALPHA, corrected_paired_test, holm  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset  # noqa: E402
from src.evaluate import compute_metrics  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "quase_duplicatas"
SEEDS = [42, 43, 44, 45, 46]
N_FOLDS = 5
THRESHOLDS = [16, 32]
METRICS = ["balanced_accuracy", "auc"]


def distances(features):
    """Número de posições diferentes entre cada par de amostras."""
    d = np.rint(squareform(pdist(features, "hamming")) * features.shape[1]).astype(int)
    np.fill_diagonal(d, features.shape[1] + 1)
    return d


def assign_folds(labels, groups, seed):
    """Parte (0 a 4) de cada amostra; com groups, cada grupo fica inteiro em uma parte."""
    if groups is None:
        splitter = StratifiedKFold(N_FOLDS, shuffle=True, random_state=seed)
    else:
        splitter = StratifiedGroupKFold(N_FOLDS, shuffle=True, random_state=seed)
    folds = np.empty(len(labels), dtype=int)
    for k, (_, test) in enumerate(splitter.split(labels, labels, groups)):
        folds[test] = k
    return folds


def run_repetition(protocol, seed, features, labels, samples, groups, device):
    """samples: índices usados; groups: grupo de cada um deles, ou None para divisão aleatória."""
    folds = assign_folds(labels[samples], groups, seed)
    frames = []
    for k in range(N_FOLDS):
        te = samples[folds == k]
        va = samples[folds == (k + 1) % N_FOLDS]
        tr = samples[(folds != k) & (folds != (k + 1) % N_FOLDS)]
        if groups is not None:
            g = pd.Series(groups, index=samples)
            assert not set(g[te]) & set(g[tr]) and not set(g[va]) & set(g[tr]), "grupo dividido"
        predictors = fit_models(seed, features[tr], labels[tr], features[va], labels[va], device)
        for m in MODELS:
            frames.append(pd.DataFrame({
                "protocol": protocol, "seed": seed, "fold": k, "model": m, "sample": te,
                "label": labels[te], "probability": predictors[m](features[te]),
            }))
    return pd.concat(frames, ignore_index=True)


def neighbor_effect(predictions, d, labels):
    """Na divisão aleatória: acerto nas amostras de teste com e sem vizinha no treino."""
    rows = []
    random = predictions[predictions.protocol == "aleatorio"]
    for (seed, fold), g in random.groupby(["seed", "fold"]):
        folds = assign_folds(labels, None, seed)
        train = np.flatnonzero((folds != fold) & (folds != (fold + 1) % N_FOLDS))
        nearest = d[:, train].min(axis=1)
        for k in THRESHOLDS:
            rows.append(g.assign(k=k, has_neighbor=nearest[g["sample"]] <= k))
    table = pd.concat(rows)
    table["correct"] = (table.probability >= 0.5) == (table.label == 1)
    return table.groupby(["k", "model", "label", "has_neighbor"]).correct.agg(["mean", "size"])


def main():
    device = device_available()
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    d = distances(features)
    everything = np.arange(len(labels))

    plans = {"aleatorio": (everything, None)}
    description = []
    for k in THRESHOLDS:
        _, groups = connected_components(d <= k, directed=False)
        first = np.sort(np.unique(groups, return_index=True)[1])
        plans[f"agrupado_{k}"] = (everything, groups)
        plans[f"um_por_grupo_{k}"] = (first, None)
        mixed = int((pd.Series(labels).groupby(groups).nunique() > 1).sum())
        has_neighbor = d.min(axis=1) <= k
        description.append({
            "k": k, "groups": int(groups.max() + 1), "largest_group": int(np.bincount(groups).max()),
            "mixed_groups": mixed, "goodware_with_neighbor": has_neighbor[labels == 0].mean(),
            "ransomware_with_neighbor": has_neighbor[labels == 1].mean(),
            "goodware_one_per_group": int((labels[first] == 0).sum()),
            "ransomware_one_per_group": int((labels[first] == 1).sum()),
        })
    description = pd.DataFrame(description)
    print(description.round(3).to_string(index=False), flush=True)

    partial_dir = OUTPUT_DIR / "parciais"
    partial_dir.mkdir(parents=True, exist_ok=True)
    description.to_csv(OUTPUT_DIR / "grupos.csv", index=False)
    parts = []
    for seed in SEEDS:
        for protocol, (samples, groups) in plans.items():
            path = partial_dir / f"{seed}_{protocol}.csv"
            if not path.exists():
                save_partial(run_repetition(protocol, seed, features, labels, samples, groups, device), path)
                print(f"repetição {seed} | {protocol} concluída", flush=True)
            parts.append(pd.read_csv(path))
    predictions = pd.concat(parts, ignore_index=True)

    rows = []
    for (protocol, model, seed, fold), g in predictions.groupby(["protocol", "model", "seed", "fold"]):
        m = compute_metrics(g.label, g.probability)
        rows.append({"protocol": protocol, "model": model, "seed": seed, "fold": fold,
                     "balanced_accuracy": m["balanced_accuracy"], "recall": m["recall"],
                     "specificity": specificity(g.label, g.probability >= 0.5),
                     "auc": roc_auc_score(g.label, g.probability)})
    scores = pd.DataFrame(rows)
    summary = scores.groupby(["model", "protocol"])[["balanced_accuracy", "recall", "specificity", "auc"]].agg(
        ["mean", "std"])

    tests = []
    for k in THRESHOLDS:
        family = []
        for metric in METRICS:
            table = scores.pivot(index=["seed", "fold"], columns=["model", "protocol"], values=metric)
            for m in MODELS:
                difference = table[(m, f"agrupado_{k}")] - table[(m, "aleatorio")]
                family.append({"k": k, "metric": metric, "model": m,
                               **corrected_paired_test(difference, 1 / 3)})
        family = pd.DataFrame(family)
        family["p_holm"] = holm(family.p_corrected)
        family["significant"] = family.p_holm < ALPHA
        tests.append(family)
    tests = pd.concat(tests, ignore_index=True)
    neighbors = neighbor_effect(predictions, d, labels)

    scores.to_csv(OUTPUT_DIR / "metricas_por_rodada.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    tests.to_csv(OUTPUT_DIR / "testes.csv", index=False)
    neighbors.to_csv(OUTPUT_DIR / "com_e_sem_vizinha.csv")
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 200):
        print(scores.groupby(["model", "protocol"])[["balanced_accuracy", "recall", "specificity", "auc"]]
              .mean().round(3))
        print(tests[["k", "metric", "model", "mean_difference", "ci_low", "ci_high", "p_holm"]].round(4)
              .to_string(index=False))
        print(neighbors.round(3))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
