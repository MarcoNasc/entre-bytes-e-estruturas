"""Com o mesmo orçamento de ajuste, o boosting alcança o Random Forest fora da coleta? (A38).
Ver ../DECISOES.md (A38).

A A35 mostrou que, com os campos interpretados, o boosting empata com o Random Forest na mesma coleta e
perde fora dela, e que os campos de origem explicam só parte disso. Hipótese que sobrou: com parâmetros
padrão, o boosting se ajusta demais ao treino. Se for isso, regularizá-lo deve fechar a distância.
Para a comparação ser justa, o Random Forest recebe o mesmo orçamento de ajuste.

Definido ANTES de rodar:
  representações  campos (41, decode_fields_padded, como na A21) e bytes (1.024)
  grades          16 configurações por algoritmo, escolhidas pela acurácia balanceada na VALIDAÇÃO
                  (empate: AUC) em cada seed; o teste nunca participa da escolha.
                  XGB_REG  300 árvores, subsample 0,8, taxa {0,03; 0,1}, profundidade {3; 6},
                           colsample_bytree {0,5; 1,0}, min_child_weight {1; 5}
                  HGB_REG  300 iterações, taxa {0,03; 0,1}, profundidade {3; sem limite},
                           l2_regularization {0; 1}, min_samples_leaf {5; 20}
                  RF_REG   500 árvores, max_features {sqrt; log2; 0,2; 0,5}, min_samples_leaf {1; 2; 5; 10}
  divisões        seeds 42 a 61; treino na parte de treino; testes: mesma coleta, 2024, RanDS e
                  MarauderMap + Goodware
  comparações     campos: XGB_REG − RF_REG, HGB_REG − RF_REG (a pergunta), XGB_REG − XGB padrão e
                  RF_REG − RF padrão (o efeito do ajuste em cada um); bytes: XGB_REG − RF_REG,
                  HGB_REG − RF_REG. Mesma coleta: t de Nadeau e Bengio; conjuntos fixos: bootstrap em dois
                  níveis da A37. Holm sobre as 6 comparações em cada conjunto.
  previsão        a hipótese é apoiada se, nos campos, XGB_REG e HGB_REG deixarem de ficar abaixo de
                  RF_REG fora da coleta (intervalo incluindo o zero ou a favor do boosting).

Uso (a partir de experimento/; só CPU, threads limitadas a THREADS para não disputar com outras rodadas):
    python analises/boosting_regularizado.py
"""

import itertools
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import roc_auc_score
from xgboost import XGBClassifier

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.equivalencia import N_BOOTSTRAP, two_level  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import decode_fields_padded, load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

PROCESSED_DIR = EXPERIMENT_DIR / "data" / "processed"
RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "boosting_regularizado"
SEEDS = list(range(42, 62))
THREADS = 12
GRIDS = {
    "XGB_REG": [dict(learning_rate=a, max_depth=b, colsample_bytree=c, min_child_weight=d)
                for a, b, c, d in itertools.product([0.03, 0.1], [3, 6], [0.5, 1.0], [1, 5])],
    "HGB_REG": [dict(learning_rate=a, max_depth=b, l2_regularization=c, min_samples_leaf=d)
                for a, b, c, d in itertools.product([0.03, 0.1], [3, None], [0.0, 1.0], [5, 20])],
    "RF_REG": [dict(max_features=a, min_samples_leaf=b)
               for a, b in itertools.product(["sqrt", "log2", 0.2, 0.5], [1, 2, 5, 10])],
}
COMPARISONS = [("campos", "XGB_REG", "RF_REG"), ("campos", "HGB_REG", "RF_REG"),
               ("campos", "XGB_REG", "XGB_PADRAO"), ("campos", "RF_REG", "RF_PADRAO"),
               ("bytes", "XGB_REG", "RF_REG"), ("bytes", "HGB_REG", "RF_REG")]


def build(name, params, seed):
    if name == "XGB_REG":
        return XGBClassifier(n_estimators=300, subsample=0.8, random_state=seed, n_jobs=THREADS,
                             tree_method="hist", **params)
    if name == "HGB_REG":
        return HistGradientBoostingClassifier(max_iter=300, random_state=seed, **params)
    return RandomForestClassifier(n_estimators=500, random_state=seed, n_jobs=THREADS, **params)


def balanced_accuracy(y, p):
    hit = p >= 0.5
    return (hit[y == 1].mean() + 1 - hit[y == 0].mean()) / 2


def tune(name, x_tr, y_tr, x_val, y_val, seed):
    """Treina as 16 configurações e devolve o modelo com melhor acurácia balanceada na validação."""
    best, best_key, chosen = None, None, None
    for i, params in enumerate(GRIDS[name]):
        model = build(name, params, seed).fit(x_tr, y_tr)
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
    x_ext, info = load_external()
    inputs = {"campos": (decode_fields_padded(features).to_numpy(), decode_fields_padded(x24).to_numpy(),
                         np.load(PROCESSED_DIR / "externos_campos.npy")),
              "bytes": (features.astype(float), x24.astype(float), x_ext.astype(float))}
    index = np.arange(len(labels)).reshape(-1, 1)

    choices = []
    for seed in SEEDS:
        path = partial / f"{seed}.npz"
        if path.exists():
            continue
        start = time.perf_counter()
        split = split_dataset(index, labels, random_state=seed)
        tr, va, te = (s[:, 0] for s in (split.x_train, split.x_val, split.x_test))
        out = {}
        for rep, (base, f24, fext) in inputs.items():
            x_eval = np.concatenate([base[te], f24, fext])
            for name in GRIDS:
                model, chosen, (ba, auc) = tune(name, base[tr], labels[tr], base[va], labels[va], seed)
                out[f"{rep}_{name}"] = np.concatenate([model.predict_proba(x_eval[i:i + 20000])[:, 1]
                                                       for i in range(0, len(x_eval), 20000)]).astype(np.float32)
                choices.append({"seed": seed, "representacao": rep, "modelo": name, "config": chosen,
                                **GRIDS[name][chosen], "ba_validacao": ba, "auc_validacao": auc})
        np.savez_compressed(path, **out)
        pd.DataFrame([c for c in choices if c["seed"] == seed]).to_csv(partial / f"escolhas_{seed}.csv", index=False)
        print(f"seed {seed}: {time.perf_counter() - start:.0f} s", flush=True)

    loaded = [np.load(partial / f"{s}.npz") for s in SEEDS]
    cubes = {m: np.stack([l[m] for l in loaded]) for m in loaded[0].files}
    # Referências com parâmetros padrão, nas mesmas divisões (A35 e A34).
    defaults = [np.load(RESULTS / "algoritmos_campos" / "parciais" / f"classicos_{s}.npz") for s in SEEDS]
    cubes["campos_XGB_PADRAO"] = np.stack([d["XGB_CAMPOS"] for d in defaults])
    cubes["campos_RF_PADRAO"] = np.stack([d["CAMPOS"] for d in defaults])
    choices = pd.concat([pd.read_csv(partial / f"escolhas_{s}.csv") for s in SEEDS], ignore_index=True)

    n_test = len(split_dataset(features, labels, random_state=42).y_test)
    rows, internal = [], []
    for k, seed in enumerate(SEEDS):
        y = split_dataset(index, labels, random_state=seed).y_test
        for m, c in cubes.items():
            internal.append({"seed": seed, "model": m, "balanced_accuracy": balanced_accuracy(y, c[k, :len(y)])})
    internal = pd.DataFrame(internal)
    wide = internal.pivot(index="seed", columns="model", values="balanced_accuracy")
    tests = []
    for rep, a, b in COMPARISONS:
        t = corrected_paired_test((wide[f"{rep}_{a}"] - wide[f"{rep}_{b}"]).to_numpy(), 0.15 / 0.70)
        tests.append({"conjunto": "mesma_coleta", "representacao": rep, "a": a, "b": b,
                      "diferenca": t["mean_difference"], "ic95_low": t["ci_low"], "ic95_high": t["ci_high"],
                      "p": t["p_corrected"]})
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
        for rep, a, b in COMPARISONS:
            d = two[f"{rep}_{a}"] - two[f"{rep}_{b}"]
            low, high = np.percentile(d, [2.5, 97.5])
            tests.append({"conjunto": name, "representacao": rep, "a": a, "b": b,
                          "diferenca": observed[f"{rep}_{a}"] - observed[f"{rep}_{b}"], "ic95_low": low,
                          "ic95_high": high, "p": max(2 * min((d <= 0).mean(), (d >= 0).mean()), 1 / N_BOOTSTRAP)})
    tests = pd.DataFrame(tests)
    tests["p_holm"] = tests.groupby("conjunto").p.transform(holm)
    summary = pd.DataFrame(means)
    summary["mesma_coleta"] = internal.groupby("model").balanced_accuracy.mean()

    internal.to_csv(OUTPUT_DIR / "mesma_coleta_por_seed.csv", index=False)
    tests.to_csv(OUTPUT_DIR / "comparacoes.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    choices.to_csv(OUTPUT_DIR / "configuracoes_escolhidas.csv", index=False)
    pd.set_option("display.width", 220)
    print("\nAcurácia balanceada média:\n", summary[["mesma_coleta", "2024", "rands", "outras_fontes"]].round(3))
    print("\nComparações (pontos = x100):\n", tests.round(4).to_string(index=False))
    print("\nConfigurações escolhidas (frequência):")
    for (rep, name), g in choices.groupby(["representacao", "modelo"]):
        cols = list(GRIDS[name][0])
        print(f"  {rep} {name}:", g[cols].astype(object).fillna("None").astype(str).agg(" ".join, axis=1).value_counts().head(3).to_dict())
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
