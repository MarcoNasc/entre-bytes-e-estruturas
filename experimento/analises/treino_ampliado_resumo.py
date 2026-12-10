"""Tabelas de A24 a A27, a partir das previsões de treino_ampliado.py. Não treina nada.

Definido ANTES de ver os resultados:
  métricas   acurácia balanceada (limiar 0,5), recall, especificidade e AUC
  A24        antes (só o original) x depois (com o RanDS), nos MESMOS arquivos de teste; intervalo de
             95% da diferença por bootstrap pareado das amostras; e o mesmo sem as amostras a até 32
             bytes de alguma do RanDS (quase-duplicatas entre treino e teste)
  A25        sem x com outro malware no treino: o que cada modelo acusa, e a AUC ransomware x outro
  A26        famílias fora do treino x partes aleatórias: recall, média por família e AUC por parte
  A27        passado x futuro, e no futuro o recall em famílias vistas e não vistas no treino

Uso (a partir de experimento/, ambiente torch):
    python analises/treino_ampliado_resumo.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import roc_auc_score

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.treino_ampliado import (ALL_FAST, N_FOLDS, OUTPUT_DIR, SEEDS, SUBSET, indices,  # noqa: E402
                                      load_pool, partial, plan)

MEANS = {"CNN+RNN": "RNN", "CNN+LSTM": "LSTM", "CNN+GRU": "GRU"}
MIN_FAMILY = 20
NEAR_DUPLICATE = 32
N_BOOTSTRAP = 2000


def load(experiment, run, model):
    if model in MEANS:
        a, b = load(experiment, run, "XCEPTION"), load(experiment, run, MEANS[model])
        return None if a is None or b is None else (a + b) / 2
    path = partial(experiment, run, model)
    return np.load(path) if path.exists() else None


def metrics(y, p):
    recall, specificity = (p[y == 1] >= 0.5).mean(), (p[y == 0] < 0.5).mean()
    return {"balanced_accuracy": (recall + specificity) / 2, "recall": recall,
            "specificity": specificity, "auc": roc_auc_score(y, p)}


def near_rands(features, meta, targets):
    """Máscara (no conjunto geral) das amostras de `targets` a até 32 bytes de alguma do RanDS."""
    cache = OUTPUT_DIR / "quase_duplicatas_rands.npy"
    if cache.exists():
        return np.load(cache)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    reference = torch.tensor(features[indices(meta, "rands", 0, 1)], device=device)
    near = np.zeros(len(meta), bool)
    for i in range(0, len(targets), 8):
        batch = torch.tensor(features[targets[i:i + 8]], device=device)[:, None, :]
        best = torch.full((len(batch),), 1025, device=device)
        for j in range(0, len(reference), 4000):
            best = torch.minimum(best, (batch != reference[None, j:j + 4000]).sum(2).amin(1))
        near[targets[i:i + 8]] = (best <= NEAR_DUPLICATE).cpu().numpy()
    np.save(cache, near)
    return near


def a24(features, meta, runs, labels):
    fixed = {"outras_fontes": np.r_[indices(meta, "maraudermap", 1), indices(meta, "goodware_ds", 0)],
             "2024": indices(meta, "2024", 0, 1)}
    near = near_rands(features, meta, np.r_[fixed["outras_fontes"], fixed["2024"]])
    others = indices(meta, "rands", 2)
    rows, intervals = [], []
    for model in ALL_FAST + ["XCEPTION"] + list(MEANS):
        seeds = [s for s in SEEDS if load("ampliado", s, model) is not None]
        if not seeds:
            continue
        stored = {}
        for phase, experiment in [("antes", "antes"), ("depois", "ampliado")]:
            for seed in seeds:
                p = load(experiment, seed, model)
                tests = runs["ampliado", seed]["tests"]
                sets = {"original": tests["original"], "rands": tests["rands"], **fixed}
                sets |= {f"{n} sem quase-duplicatas": i[~near[i]] for n, i in fixed.items()}
                for name, i in sets.items():
                    rows.append({"model": model, "fase": phase, "set": name, "seed": seed, "amostras": len(i),
                                 **metrics(labels[i], p[i]), "outro_malware_acusado": (p[others] >= 0.5).mean()})
                stored.setdefault(phase, []).append(p)
        rng = np.random.default_rng(0)
        for name, i in fixed.items():
            correct = {phase: np.mean([(p[i] >= 0.5) == (labels[i] == 1) for p in v], axis=0)
                       for phase, v in stored.items()}
            difference = correct["depois"] - correct["antes"]
            ransom, legit = difference[labels[i] == 1], difference[labels[i] == 0]
            draws = [(rng.choice(ransom, len(ransom)).mean() + rng.choice(legit, len(legit)).mean()) / 2
                     for _ in range(N_BOOTSTRAP)]
            low, high = np.percentile(draws, [2.5, 97.5])
            intervals.append({"model": model, "set": name, "diferenca": (ransom.mean() + legit.mean()) / 2,
                              "ic_baixo": low, "ic_alto": high, "seeds": len(seeds)})
    return pd.DataFrame(rows), pd.DataFrame(intervals)


def a25(meta, runs, labels):
    types = pd.read_csv(EXPERIMENT_DIR / "analises" / "familias_outros_malwares.csv")
    types = types[types.usar == "sim"].assign(family=lambda t: t.familia.str.lower().replace({"njrat": "bladabindi"}))
    types = types.drop_duplicates("family").set_index("family").tipo
    outside = np.r_[indices(meta, "maraudermap", 1), indices(meta, "goodware_ds", 0)]
    rows, kinds = [], []
    marauder, new_2024 = indices(meta, "maraudermap", 1), indices(meta, "2024", 1)
    for model in SUBSET:
        for phase, experiment in [("sem", "ampliado"), ("com", "outro_malware")]:
            for seed in SEEDS:
                p = load(experiment, seed, model)
                if p is None:
                    continue
                tests = runs["outro_malware", seed]["tests"]
                rands, other = tests["rands"], tests["outro_malware"]
                ransom, legit = rands[labels[rands] == 1], rands[labels[rands] == 0]
                y = np.r_[np.ones(len(ransom)), np.zeros(len(other))]
                rows.append({"model": model, "treino": phase, "seed": seed,
                             "ransomware_detectado": (p[ransom] >= 0.5).mean(),
                             "outro_malware_acusado": (p[other] >= 0.5).mean(),
                             "legitimo_acusado": (p[legit] >= 0.5).mean(),
                             "auc_ransomware_x_outro": roc_auc_score(y, np.r_[p[ransom], p[other]]),
                             "maraudermap_detectado": (p[marauder] >= 0.5).mean(),
                             "2024_detectado": (p[new_2024] >= 0.5).mean(),
                             "outras_fontes_acuracia_balanceada":
                                 metrics(labels[outside], p[outside])["balanced_accuracy"]})
                family = meta.family.iloc[other]
                flagged = pd.Series(p[other] >= 0.5).groupby(types.reindex(family).to_numpy()).agg(["mean", "size"])
                kinds += [{"model": model, "treino": phase, "seed": seed, "tipo": k,
                           "acusado": r["mean"], "amostras": r["size"]} for k, r in flagged.iterrows()]
    return pd.DataFrame(rows), pd.DataFrame(kinds)


def a26(meta, runs, labels):
    rows, by_family = [], {}
    for model in SUBSET:
        for protocol in ["aleatorio", "familias"]:
            predictions, aucs, tested = np.full(len(meta), np.nan), [], []
            for k in range(N_FOLDS):
                p = load(protocol, k, model)
                if p is None:
                    break
                i = runs[protocol, k]["tests"]["teste"]
                predictions[i] = p[i]
                aucs.append(roc_auc_score(labels[i], p[i]))
                tested.append(i)
            if len(tested) < N_FOLDS:
                continue
            i = np.concatenate(tested)
            ransom, legit = i[labels[i] == 1], i[labels[i] == 0]
            families = pd.Series(predictions[ransom] >= 0.5).groupby(meta.family.iloc[ransom].to_numpy())
            families = families.agg(["mean", "size"])
            large = families[families["size"] >= MIN_FAMILY]
            by_family[f"{model} {protocol}"] = large["mean"]
            rows.append({"model": model, "protocolo": protocol, "recall": (predictions[ransom] >= 0.5).mean(),
                         "especificidade": (predictions[legit] < 0.5).mean(),
                         "recall_medio_por_familia": large["mean"].mean(),
                         "familias": len(large), "familias_abaixo_de_50": int((large["mean"] < 0.5).sum()),
                         "auc_media_por_parte": np.mean(aucs)})
    return pd.DataFrame(rows), pd.DataFrame(by_family).reset_index(names="familia")


def a27(meta, runs, labels):
    rows = []
    for model in SUBSET:
        for seed in SEEDS:
            p = load("tempo", seed, model)
            if p is None:
                continue
            run = runs["tempo", seed]
            train = run["train"]
            seen = set(meta.family.iloc[train[labels[train] == 1]])
            for period, i in run["tests"].items():
                ransom = i[labels[i] == 1]
                known = meta.family.iloc[ransom].isin(seen).to_numpy()
                rows.append({"model": model, "seed": seed, "periodo": period, "ransomwares": len(ransom),
                             "legitimos": int((labels[i] == 0).sum()), **metrics(labels[i], p[i]),
                             "recall_familias_vistas": (p[ransom[known]] >= 0.5).mean() if known.any() else np.nan,
                             "recall_familias_novas": (p[ransom[~known]] >= 0.5).mean() if (~known).any() else np.nan,
                             "amostras_familias_novas": int((~known).sum())})
    return pd.DataFrame(rows)


def main():
    features, meta, _, _ = load_pool()
    runs, labels = plan(meta)
    directory = OUTPUT_DIR / "tabelas"
    directory.mkdir(parents=True, exist_ok=True)
    scores, intervals = a24(features, meta, runs, labels)
    other, kinds = a25(meta, runs, labels)
    families, by_family = a26(meta, runs, labels)
    time_table = a27(meta, runs, labels)
    for name, table in {"a24_por_seed": scores, "a24_intervalos": intervals, "a25_por_seed": other,
                        "a25_por_tipo": kinds, "a26_resumo": families, "a26_por_familia": by_family,
                        "a27_por_seed": time_table}.items():
        table.to_csv(directory / f"{name}.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 300):
        if len(scores):
            for column in ["balanced_accuracy", "recall", "specificity", "auc"]:
                print(f"\n== A24 {column}")
                print(scores.pivot_table(index="model", columns=["set", "fase"], values=column).round(3).T)
            print("\n== A24 outro malware acusado\n",
                  scores.groupby(["model", "fase"]).outro_malware_acusado.mean().unstack().round(3))
            print("\n== A24 diferença depois - antes\n", intervals.round(3).to_string(index=False))
        if len(other):
            print("\n== A25\n", other.drop(columns="seed").groupby(["model", "treino"]).mean().round(3))
            print("\n== A25 por tipo\n", kinds.pivot_table(index="tipo", columns=["model", "treino"],
                                                          values="acusado").round(2).T)
        if len(families):
            print("\n== A26\n", families.round(3).to_string(index=False))
        if len(time_table):
            print("\n== A27\n", time_table.drop(columns="seed").groupby(["model", "periodo"]).mean().round(3).T)
    print(f"\nTabelas em {directory}")


if __name__ == "__main__":
    main()
