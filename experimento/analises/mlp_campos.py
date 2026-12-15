"""Uma rede neural sobre os campos interpretados alcança o Random Forest? (A40). Ver ../DECISOES.md (A40).

As redes deste trabalho leram bytes, e os modelos com campos foram árvores, regressão logística e vizinhos
(A21, A35). Falta separar "rede neural" de "bytes": uma rede simples (MLP) sobre os mesmos 41 campos.

Definido ANTES de rodar:
  entrada       os 41 campos (decode_fields_padded, como na A35) e os 35 sem os campos de origem (_SO);
                transformação por quantis para distribuição normal, ajustada só no treino (os campos têm
                escalas muito diferentes: datas, tamanhos e indicadores)
  modelo        MLPClassifier (scikit-learn, CPU), Adam, até 300 épocas com parada antecipada interna;
                4 configurações: camadas {(128,), (256, 128)} x alpha {1e-4, 1e-2}, escolhidas pela
                acurácia balanceada na VALIDAÇÃO (empate: AUC)
  divisões      seeds 42 a 61; testes: mesma coleta, 2024, RanDS e MarauderMap + Goodware
  comparações   MLP_CAMPOS − CAMPOS (Random Forest, A35), MLP_CAMPOS_SO − CAMPOS_SO e MLP_CAMPOS − GRU
                (a melhor rede sobre bytes): 3 comparações, Holm em cada conjunto. Mesma coleta: t de Nadeau
                e Bengio; conjuntos fixos: bootstrap em dois níveis da A37.
  leitura       se MLP_CAMPOS ficar perto de CAMPOS e acima da GRU, a desvantagem das redes era da entrada
                (bytes), não do tipo de modelo.

Uso (a partir de experimento/; só CPU):
    python analises/mlp_campos.py
"""

import itertools
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import QuantileTransformer

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.equivalencia import N_BOOTSTRAP, load_cubes, two_level  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import ORIGIN_FIELDS, decode_fields_padded, load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

PROCESSED_DIR = EXPERIMENT_DIR / "data" / "processed"
RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "mlp_campos"
SEEDS = list(range(42, 62))
GRID = [dict(hidden_layer_sizes=h, alpha=a) for h, a in itertools.product([(128,), (256, 128)], [1e-4, 1e-2])]
COMPARISONS = [("MLP_CAMPOS", "CAMPOS"), ("MLP_CAMPOS_SO", "CAMPOS_SO"), ("MLP_CAMPOS", "GRU")]


def balanced_accuracy(y, p):
    hit = p >= 0.5
    return (hit[y == 1].mean() + 1 - hit[y == 0].mean()) / 2


def build(params, seed, n_train):
    return make_pipeline(
        QuantileTransformer(n_quantiles=min(1000, n_train), output_distribution="normal", random_state=seed),
        MLPClassifier(max_iter=300, early_stopping=True, n_iter_no_change=20, random_state=seed, **params))


def tune(x_tr, y_tr, x_val, y_val, seed):
    best, best_key, chosen = None, None, None
    for i, params in enumerate(GRID):
        model = build(params, seed, len(x_tr)).fit(x_tr, y_tr)
        p = model.predict_proba(x_val)[:, 1]
        key = (balanced_accuracy(y_val, p), roc_auc_score(y_val, p))
        if best_key is None or key > best_key:
            best, best_key, chosen = model, key, i
    return best, chosen, best_key


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    partial = OUTPUT_DIR / "parciais"
    partial.mkdir(exist_ok=True)
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x24, y24, info24 = load_2024(features)
    _, info = load_external()
    columns = decode_fields_padded(features[:1]).columns
    fields = decode_fields_padded(features).to_numpy()
    evaluation = np.concatenate([decode_fields_padded(x24).to_numpy(), np.load(PROCESSED_DIR / "externos_campos.npy")])
    keep = np.flatnonzero(~np.array([c in ORIGIN_FIELDS for c in columns]))
    variants = {"MLP_CAMPOS": slice(None), "MLP_CAMPOS_SO": keep}
    index = np.arange(len(labels)).reshape(-1, 1)

    for seed in SEEDS:
        path = partial / f"{seed}.npz"
        if path.exists():
            continue
        start = time.perf_counter()
        split = split_dataset(index, labels, random_state=seed)
        tr, va, te = (s[:, 0] for s in (split.x_train, split.x_val, split.x_test))
        out, choices = {}, []
        for name, cols in variants.items():
            f = fields[:, cols]
            model, chosen, (ba, auc) = tune(f[tr], labels[tr], f[va], labels[va], seed)
            x_eval = np.concatenate([f[te], evaluation[:, cols]])
            out[name] = np.concatenate([model.predict_proba(x_eval[i:i + 20000])[:, 1]
                                        for i in range(0, len(x_eval), 20000)]).astype(np.float32)
            choices.append({"seed": seed, "modelo": name, "config": chosen, **GRID[chosen],
                            "ba_validacao": ba, "auc_validacao": auc})
        np.savez_compressed(path, **out)
        pd.DataFrame(choices).to_csv(partial / f"escolhas_{seed}.csv", index=False)
        print(f"seed {seed}: {time.perf_counter() - start:.0f} s", flush=True)

    loaded = [np.load(partial / f"{s}.npz") for s in SEEDS]
    cubes = {m: np.stack([l[m] for l in loaded]) for m in loaded[0].files}
    a35 = [np.load(RESULTS / "algoritmos_campos" / "parciais" / f"classicos_{s}.npz") for s in SEEDS]
    cubes["CAMPOS"] = np.stack([d["CAMPOS"] for d in a35])
    cubes["CAMPOS_SO"] = np.stack([d["CAMPOS_SO"] for d in a35])
    cubes["GRU"] = load_cubes(labels, len(y24))["GRU"]
    assert len({c.shape for c in cubes.values()}) == 1, {m: c.shape for m, c in cubes.items()}

    n_test = len(split_dataset(features, labels, random_state=42).y_test)
    internal = []
    for k, seed in enumerate(SEEDS):
        y = split_dataset(index, labels, random_state=seed).y_test
        for m, c in cubes.items():
            internal.append({"seed": seed, "model": m, "balanced_accuracy": balanced_accuracy(y, c[k, :len(y)])})
    internal = pd.DataFrame(internal)
    wide = internal.pivot(index="seed", columns="model", values="balanced_accuracy")
    tests = []
    for a, b in COMPARISONS:
        t = corrected_paired_test((wide[a] - wide[b]).to_numpy(), 0.15 / 0.70)
        tests.append({"conjunto": "mesma_coleta", "a": a, "b": b, "diferenca": t["mean_difference"],
                      "ic95_low": t["ci_low"], "ic95_high": t["ci_high"], "p": t["p_corrected"]})
    rng = np.random.default_rng(0)
    sets = {"2024": (np.flatnonzero(info24.GR == 1), np.flatnonzero(info24.GR == 0),
                     info24.family[info24.GR == 1].to_numpy(), n_test)}
    for name, (pos, neg) in test_sets(info).items():
        fam = np.arange(len(pos)) if name == "outras_fontes" else info.family.to_numpy()[pos]
        sets[name] = (pos, neg, fam, n_test + len(y24))
    means = {}
    for name, (pos, neg, fam, offset) in sets.items():
        observed, _, two = two_level({m: c[:, offset:] for m, c in cubes.items()}, pos, neg, fam, rng)
        means[name] = observed
        for a, b in COMPARISONS:
            d = two[a] - two[b]
            low, high = np.percentile(d, [2.5, 97.5])
            tests.append({"conjunto": name, "a": a, "b": b, "diferenca": observed[a] - observed[b],
                          "ic95_low": low, "ic95_high": high,
                          "p": max(2 * min((d <= 0).mean(), (d >= 0).mean()), 1 / N_BOOTSTRAP)})
    tests = pd.DataFrame(tests)
    tests["p_holm"] = tests.groupby("conjunto").p.transform(holm)
    summary = pd.DataFrame(means)
    summary.insert(0, "mesma_coleta", internal.groupby("model").balanced_accuracy.mean())
    choices = pd.concat([pd.read_csv(partial / f"escolhas_{s}.csv") for s in SEEDS], ignore_index=True)

    internal.to_csv(OUTPUT_DIR / "mesma_coleta_por_seed.csv", index=False)
    tests.to_csv(OUTPUT_DIR / "comparacoes.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    choices.to_csv(OUTPUT_DIR / "configuracoes_escolhidas.csv", index=False)
    pd.set_option("display.width", 220)
    print("\nAcurácia balanceada média:\n", summary.round(3))
    print("\nComparações:\n", tests.round(4).to_string(index=False))
    print("\nConfigurações escolhidas:\n", choices.groupby(["modelo", "config"]).size())
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
