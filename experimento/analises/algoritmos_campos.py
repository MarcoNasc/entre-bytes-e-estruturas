"""Outros algoritmos sobre os campos interpretados e o papel dos campos de origem (A35).
Ver ../DECISOES.md (A35).

Perguntas:
  1. A vantagem dos campos interpretados (A11) vale para outros algoritmos além do Random Forest?
     Na A34, o XGBoost com campos empatou com o Random Forest com campos na mesma coleta e perdeu
     fora dela.
  2. Hipótese da A34: o boosting se apoia mais que o Random Forest nos campos que marcam a origem
     do arquivo (ORIGIN_FIELDS, os mesmos de testes_externos.py), que funcionam dentro da coleta e
     falham fora dela.

Definido ANTES de rodar:
  modelos      sobre os 41 campos de src/pe_fields.py (decode_fields_padded, como na A21):
               CAMPOS         Random Forest (D6, A11); deve repetir a A21 (conferido)
               XGB_CAMPOS     XGBoost padrão (A34)
               HGB_CAMPOS     HistGradientBoosting padrão
               LOGREG_CAMPOS  padronização (média e desvio do treino) + regressão logística
               KNN1_CAMPOS    1 vizinho, distância de Hamming (fração de campos diferentes)
               KNN5_CAMPOS    5 vizinhos, mesma distância
               TABPFN_CAMPOS, TABICL_CAMPOS   modelos de fundação, parâmetros padrão, GPU (grupo
                              "fundacao", rodado à parte com --fundacao, porque a GPU pode estar ocupada)
               As mesmas versões sem os 6 campos de origem, com o sufixo _SO (35 campos).
               Sem ajuste de hiperparâmetros; treino só na parte de treino.
  divisões     seeds 42 a 61; testes: mesma coleta, 2024 (A9), RanDS e MarauderMap + Goodware (A21)
  pergunta 1   cada modelo novo com campos contra CAMPOS. Mesma coleta: t de Nadeau e Bengio;
               conjuntos fixos: bootstrap pareado de A34 (famílias inteiras, média das 20 seeds,
               2.000 sorteios). Holm sobre essas comparações em cada conjunto.
  pergunta 2   (a) importância por permutação no teste interno e no conjunto de 2024: queda média
                   da AUC ao embaralhar cada campo (5 repetições), somada nos campos de origem,
                   como fração da queda total; RF contra XGB e HGB, por seed (descritivo, com a
                   média e em quantas seeds o boosting > RF).
               (b) a previsão da hipótese: tirar os campos de origem ajuda mais (ou atrapalha menos)
                   o boosting que o Random Forest fora da coleta. Estatística: diferença das
                   diferenças, (XGB_SO − XGB) − (RF_SO − RF), e o mesmo para HGB, pelo bootstrap
                   pareado em cada conjunto fixo; e o que sobra da distância, XGB_SO − RF_SO.
                   Holm sobre essas 3 comparações em cada conjunto. A hipótese é apoiada se a
                   diferença das diferenças for positiva fora da coleta.

Uso (a partir de experimento/, ambiente torch):
    python analises/algoritmos_campos.py               modelos clássicos (CPU) e análise
    python analises/algoritmos_campos.py --fundacao    acrescenta TabPFN e TabICL (GPU)
Cada seed é salva ao terminar; rodar de novo retoma do que falta.
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.boosting_robustez import N_BOOTSTRAP, bootstrap, xgboost  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import ORIGIN_FIELDS, decode_fields_padded, load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.baselines import build_baselines  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

PROCESSED_DIR = EXPERIMENT_DIR / "data" / "processed"
RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "algoritmos_campos"
SEEDS = list(range(42, 62))
CLASSIC = ["CAMPOS", "XGB_CAMPOS", "HGB_CAMPOS", "LOGREG_CAMPOS", "KNN1_CAMPOS", "KNN5_CAMPOS"]
FOUNDATION = ["TABPFN_CAMPOS", "TABICL_CAMPOS"]
BASES = CLASSIC + FOUNDATION
HYPOTHESIS = [("XGB", "XGB_CAMPOS"), ("HGB", "HGB_CAMPOS")]  # boosting contra CAMPOS (Random Forest)


def fit_predict(name, f_train, y_train, f_eval, seed):
    base = name.removesuffix("_SO")
    if base == "CAMPOS":
        model = build_baselines(seed)["RANDOM_FOREST"]
    elif base == "XGB_CAMPOS":
        model = xgboost(seed)
    elif base == "HGB_CAMPOS":
        model = HistGradientBoostingClassifier(random_state=seed)
    elif base == "LOGREG_CAMPOS":
        model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000))
    elif base in ("KNN1_CAMPOS", "KNN5_CAMPOS"):
        k = 1 if base == "KNN1_CAMPOS" else 5
        nn = NearestNeighbors(n_neighbors=k, metric="hamming", n_jobs=-1).fit(f_train)
        idx = np.concatenate([nn.kneighbors(f_eval[i:i + 5000], return_distance=False)
                              for i in range(0, len(f_eval), 5000)])
        return y_train[idx].mean(axis=1), None
    elif base == "TABPFN_CAMPOS":
        from tabpfn import TabPFNClassifier
        model = TabPFNClassifier(device="cuda", random_state=seed)
    elif base == "TABICL_CAMPOS":
        from tabicl import TabICLClassifier
        model = TabICLClassifier(device="cuda", random_state=seed)
    else:
        raise ValueError(name)
    model.fit(f_train, y_train)
    p = np.concatenate([model.predict_proba(f_eval[i:i + 2000])[:, 1] for i in range(0, len(f_eval), 2000)])
    return p, model


def origin_share(model, f, y, origin, seed):
    """Fração da queda total de AUC (permutação) que vem dos campos de origem."""
    r = permutation_importance(model, f, y, scoring="roc_auc", n_repeats=5, random_state=seed, n_jobs=1)
    drop = np.clip(r.importances_mean, 0, None)
    return drop[origin].sum() / max(drop.sum(), 1e-12)


def run_seed(seed, names, features, labels, fields, fields24, y24, ext_fields, origin, keep):
    index = np.arange(len(labels)).reshape(-1, 1)
    split = split_dataset(index, labels, random_state=seed)
    train, test = split.x_train[:, 0], split.x_test[:, 0]
    f_eval = np.concatenate([fields[test], fields24, ext_fields])
    probabilities, shares = {}, []
    for name in names:
        cols = keep if name.endswith("_SO") else slice(None)
        start = time.perf_counter()
        p, model = fit_predict(name, fields[train][:, cols], labels[train], f_eval[:, cols], seed)
        print(f"  {name}: {time.perf_counter() - start:.0f} s", flush=True)
        probabilities[name] = p.astype(np.float32)
        if name in ("CAMPOS", "XGB_CAMPOS", "HGB_CAMPOS"):
            for set_name, (f, y) in {"mesma_coleta": (fields[test], labels[test]), "2024": (fields24, y24)}.items():
                shares.append({"seed": seed, "model": name, "set": set_name,
                               "origin_share": origin_share(model, f, y, origin, seed)})
    return probabilities, pd.DataFrame(shares)


def check_against_saved(seed, p, n_test, n_2024):
    for mine, saved_name in [("CAMPOS", "CAMPOS"), ("CAMPOS_SO", "CAMPOS_SEM_ORIGEM")]:
        saved = np.load(RESULTS / "testes_externos" / "parciais" / f"{seed}_{saved_name}.npy")
        gap = np.abs(saved - np.r_[p[mine][:n_test], p[mine][n_test + n_2024:]]).max()
        assert gap < 1e-5, f"{mine} seed {seed} não repete a A21 ({gap:.2e})"


def diff_bootstrap(cubes, info, info24, n_test, n_2024, comparisons, contrasts):
    """Bootstrap de A34 para diferenças simples e diferenças de diferenças, Holm por família e conjunto."""
    rng = np.random.default_rng(0)
    sets = {"2024": (np.flatnonzero(info24.GR == 1), np.flatnonzero(info24.GR == 0),
                     info24.family[info24.GR == 1].to_numpy(), n_test)}
    for name, (pos, neg) in test_sets(info).items():
        fam = np.arange(len(pos)) if name == "outras_fontes" else info.family.to_numpy()[pos]
        sets[name] = (pos, neg, fam, n_test + n_2024)
    rows = []
    for name, (pos, neg, fam, offset) in sets.items():
        observed, draws = bootstrap({m: c[:, offset:] for m, c in cubes.items()}, pos, neg, fam, rng)
        for m in cubes:
            low, high = np.percentile(draws[m], [2.5, 97.5])
            rows.append({"set": name, "family": "modelo", "item": m, "value": observed[m],
                         "ci_low": low, "ci_high": high})
        for family, items in [("pergunta_1", {f"{a} - {b}": (a, b, None, None) for a, b in comparisons}),
                              ("pergunta_2", contrasts)]:
            part = []
            for item, (a, b, c, d) in items.items():
                value = observed[a] - observed[b] - (observed[c] - observed[d] if c else 0)
                series = draws[a] - draws[b] - (draws[c] - draws[d] if c else 0)
                low, high = np.percentile(series, [2.5, 97.5])
                p = max(2 * min((series <= 0).mean(), (series >= 0).mean()), 1 / N_BOOTSTRAP)
                part.append({"set": name, "family": family, "item": item, "value": value,
                             "ci_low": low, "ci_high": high, "p_bootstrap": min(p, 1.0)})
            part = pd.DataFrame(part)
            part["p_holm"] = holm(part.p_bootstrap)
            rows.extend(part.to_dict("records"))
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fundacao", action="store_true", help="roda também TabPFN e TabICL (GPU)")
    parser.add_argument("--seeds", type=int, nargs="+", help="treina só estas seeds (para cronometrar)")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    partial = OUTPUT_DIR / "parciais"
    partial.mkdir(exist_ok=True)
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x24, y24, info24 = load_2024(features)
    _, info = load_external()
    columns = decode_fields_padded(features[:1]).columns
    fields = decode_fields_padded(features).to_numpy()
    fields24 = decode_fields_padded(x24).to_numpy()
    ext_fields = np.load(PROCESSED_DIR / "externos_campos.npy")
    origin = np.array([c in ORIGIN_FIELDS for c in columns])
    keep = np.flatnonzero(~origin)
    assert origin.sum() == len(ORIGIN_FIELDS)
    n_2024 = len(y24)

    groups = {"classicos": CLASSIC + [m + "_SO" for m in CLASSIC]}
    if args.fundacao:
        groups["fundacao"] = FOUNDATION + [m + "_SO" for m in FOUNDATION]
    for group, names in groups.items():
        for seed in args.seeds or SEEDS:
            path = partial / f"{group}_{seed}.npz"
            if path.exists():
                continue
            start = time.perf_counter()
            p, shares = run_seed(seed, names, features, labels, fields, fields24, y24, ext_fields, origin, keep)
            n_test = len(split_dataset(features, labels, random_state=seed).y_test)
            if group == "classicos":
                check_against_saved(seed, p, n_test, n_2024)
                shares.to_csv(partial / f"importancia_{seed}.csv", index=False)
            np.savez_compressed(path, **p)
            print(f"seed {seed} {group}: {time.perf_counter() - start:.0f} s", flush=True)

    cubes = {}
    for group in ["classicos", "fundacao"]:
        files = [partial / f"{group}_{s}.npz" for s in SEEDS]
        if all(f.exists() for f in files):
            loaded = [np.load(f) for f in files]
            cubes |= {m: np.stack([l[m] for l in loaded]) for m in loaded[0].files}
    n_test = len(split_dataset(features, labels, random_state=42).y_test)
    models = list(cubes)

    # Mesma coleta: acurácia balanceada por seed e t de Nadeau e Bengio contra CAMPOS.
    rows = []
    for k, seed in enumerate(SEEDS):
        split = split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=seed)
        y = split.y_test
        for m in models:
            hit = cubes[m][k, :len(y)] >= 0.5
            rows.append({"seed": seed, "model": m, "balanced_accuracy": (hit[y == 1].mean() + 1 - hit[y == 0].mean()) / 2})
    table = pd.DataFrame(rows)
    wide = table.pivot(index="seed", columns="model", values="balanced_accuracy")
    ratio = len(split.y_test) / len(split.y_train)
    comparisons = [(m, "CAMPOS") for m in BASES if m in models and m != "CAMPOS"]
    internal = []
    for a, b in comparisons:
        t = corrected_paired_test((wide[a] - wide[b]).to_numpy(), ratio)
        internal.append({"a": a, "b": b, **{k: t[k] for k in ["mean_difference", "ci_low", "ci_high",
                                                              "p_corrected", "seeds_a_better"]}})
    internal = pd.DataFrame(internal)
    internal["p_holm"] = holm(internal.p_corrected)

    contrasts = {}
    for short, name in HYPOTHESIS:
        contrasts[f"({short}_SO - {short}) - (RF_SO - RF)"] = (f"{name}_SO", name, "CAMPOS_SO", "CAMPOS")
    contrasts["XGB_SO - RF_SO"] = ("XGB_CAMPOS_SO", "CAMPOS_SO", None, None)
    boot = diff_bootstrap(cubes, info, info24, n_test, n_2024, comparisons, contrasts)

    shares = pd.concat([pd.read_csv(partial / f"importancia_{s}.csv") for s in SEEDS], ignore_index=True)
    share_wide = shares.pivot_table(index=["set", "seed"], columns="model", values="origin_share")
    share_summary = shares.groupby(["set", "model"]).origin_share.agg(["mean", "std"])
    share_counts = pd.DataFrame({f"{m} > CAMPOS": (share_wide[m] > share_wide["CAMPOS"]).groupby("set").sum()
                                 for m in ["XGB_CAMPOS", "HGB_CAMPOS"]})

    table.to_csv(OUTPUT_DIR / "mesma_coleta_por_seed.csv", index=False)
    internal.to_csv(OUTPUT_DIR / "testes_mesma_coleta.csv", index=False)
    boot.to_csv(OUTPUT_DIR / "intervalos_bootstrap.csv", index=False)
    shares.to_csv(OUTPUT_DIR / "importancia_origem_por_seed.csv", index=False)

    pd.set_option("display.width", 220)
    print("\nMesma coleta, acurácia balanceada:\n", table.groupby("model").balanced_accuracy.agg(["mean", "std"]).round(3))
    print("\nContra CAMPOS na mesma coleta (Nadeau e Bengio, Holm):\n", internal.round(4).to_string(index=False))
    print("\nBootstrap nos conjuntos fixos:\n", boot.round(4).to_string(index=False))
    print("\nFração da importância nos campos de origem:\n", share_summary.round(3))
    print("\nSeeds em que o boosting depende mais da origem que o Random Forest:\n", share_counts)
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
