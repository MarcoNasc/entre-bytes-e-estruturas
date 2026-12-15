"""Os bytes alinhados trazem informação que os 41 campos não têm? (A42). Ver ../DECISOES.md (A42).

A A39 mostrou que alinhar os bytes pela assinatura PE recupera boa parte da distância para os campos, e que no
RanDS o XGBoost só com a parte PE alinhada passou o Random Forest com campos. Os campos são uma seleção: o resto
da tabela de seções, os diretórios de dados e o preenchimento ficam de fora. Aqui os dois entram juntos.

Definido ANTES de rodar:
  entrada       CAMPOS_PE = os 41 campos (decode_fields_padded) seguidos dos 768 bytes a partir da assinatura
                PE (SO_PE da A39)
  modelos       Random Forest (500 árvores) e XGBoost, parâmetros padrão
  divisões      seeds 42 a 61; testes: mesma coleta, 2024, RanDS e MarauderMap + Goodware
  comparações   RF_CAMPOS_PE − RF_CAMPOS e − RF_SO_PE; XGB_CAMPOS_PE − XGB_CAMPOS e − XGB_SO_PE:
                4 comparações, Holm em cada conjunto. Mesma coleta: t de Nadeau e Bengio; conjuntos fixos:
                bootstrap em dois níveis da A37. Referências salvas: A34 (RF_CAMPOS, XGB_CAMPOS) e A39 (SO_PE).
  leitura       se a combinação superar as duas partes fora da coleta, os bytes alinhados complementam os
                campos; se piorar no MarauderMap + Goodware, a informação extra é sobretudo de origem.

Uso (a partir de experimento/; só CPU):
    python analises/campos_e_alinhado.py
"""

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.alinhamento_pe import align, balanced_accuracy, predict  # noqa: E402
from analises.equivalencia import N_BOOTSTRAP, two_level  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import decode_fields_padded, load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

PROCESSED_DIR = EXPERIMENT_DIR / "data" / "processed"
RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "campos_e_alinhado"
SEEDS = list(range(42, 62))
THREADS = 10
COMPARISONS = [("RF_CAMPOS_PE", "RF_CAMPOS"), ("RF_CAMPOS_PE", "RF_SO_PE"),
               ("XGB_CAMPOS_PE", "XGB_CAMPOS"), ("XGB_CAMPOS_PE", "XGB_SO_PE")]


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    partial = OUTPUT_DIR / "parciais"
    partial.mkdir(exist_ok=True)
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x24, y24, info24 = load_2024(features)
    x_ext, info = load_external()
    base = np.hstack([decode_fields_padded(features).to_numpy(), align(features)[1]])
    evaluation = np.hstack([
        np.concatenate([decode_fields_padded(x24).to_numpy(), np.load(PROCESSED_DIR / "externos_campos.npy")]),
        align(np.concatenate([x24, x_ext]))[1]])
    index = np.arange(len(labels)).reshape(-1, 1)

    for seed in SEEDS:
        path = partial / f"{seed}.npz"
        if path.exists():
            continue
        start = time.perf_counter()
        split = split_dataset(index, labels, random_state=seed)
        tr, te = split.x_train[:, 0], split.x_test[:, 0]
        x_eval = np.concatenate([base[te], evaluation])
        forest = RandomForestClassifier(n_estimators=500, random_state=seed, n_jobs=THREADS).fit(base[tr], labels[tr])
        xgb = XGBClassifier(random_state=seed, n_jobs=THREADS, tree_method="hist").fit(base[tr], labels[tr])
        np.savez_compressed(path, RF_CAMPOS_PE=predict(forest, x_eval).astype(np.float32),
                            XGB_CAMPOS_PE=predict(xgb, x_eval).astype(np.float32))
        print(f"seed {seed}: {time.perf_counter() - start:.0f} s", flush=True)

    loaded = [np.load(partial / f"{s}.npz") for s in SEEDS]
    cubes = {m: np.stack([l[m] for l in loaded]) for m in loaded[0].files}
    a34 = [np.load(RESULTS / "boosting_robustez" / "parciais" / f"previsoes_{s}.npz") for s in SEEDS]
    a39 = [np.load(RESULTS / "alinhamento_pe" / "parciais" / f"{s}.npz") for s in SEEDS]
    cubes["RF_CAMPOS"] = np.stack([d["CAMPOS"] for d in a34])
    cubes["XGB_CAMPOS"] = np.stack([d["XGB_CAMPOS"] for d in a34])
    cubes["RF_SO_PE"] = np.stack([d["RF_SO_PE"] for d in a39])
    cubes["XGB_SO_PE"] = np.stack([d["XGB_SO_PE"] for d in a39])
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

    internal.to_csv(OUTPUT_DIR / "mesma_coleta_por_seed.csv", index=False)
    tests.to_csv(OUTPUT_DIR / "comparacoes.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    pd.set_option("display.width", 220)
    print("\nAcurácia balanceada média:\n", summary.round(3))
    print("\nComparações:\n", tests.round(4).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
