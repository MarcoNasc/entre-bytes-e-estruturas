"""Boosting e vizinhos: incerteza fora da coleta, campos interpretados e adulteração (A34).
Ver ../DECISOES.md (A34). Completa a A33, que deixou três lacunas:
  1. nos conjuntos de teste fixos (2024, RanDS, MarauderMap + Goodware) a comparação foi só
     descritiva ("em quantas seeds A > B"), porque as previsões por amostra não foram salvas;
  2. o boosting não foi avaliado sobre os campos interpretados (A11);
  3. o boosting não foi atacado com a adulteração do cabeçalho (A18).

Definido ANTES de rodar:
  modelos      HIST_GB, XGBOOST, KNN_1, KNN_5   idênticos a modelos_classicos.py (A33), bytes crus
               RANDOM_FOREST, CAMPOS            recalculados com build_baselines (D6, A11); devem
                                                repetir as previsões salvas por testes_externos.py
                                                (conferido no início: diferença < 1e-5)
               XGB_CAMPOS                       XGBClassifier padrão sobre os 41 campos (A11)
               GRU                              previsões já salvas (testes_externos.py, A21;
                                                teste_externo_2024.py, A9)
               Sem ajuste de hiperparâmetros; treino só na parte de treino de cada divisão.
  divisões     seeds 42 a 61, as do experimento principal
  parte 1      bootstrap pareado da acurácia balanceada nos conjuntos fixos, com o método de A9 e A21:
               sorteia famílias inteiras de ransomware (no MarauderMap, que não tem família,
               amostras) e programas legítimos um a um; a métrica de cada sorteio é a média das
               20 seeds; 2.000 sorteios. Intervalo de 95% por percentis e p bilateral do bootstrap
               (2 x a menor cauda), com Holm sobre as COMPARISONS dentro de cada conjunto.
               Na mesma coleta, XGB_CAMPOS - CAMPOS e XGB_CAMPOS - XGBOOST pelo t de Nadeau e
               Bengio (as outras comparações da mesma coleta já estão na A33).
  parte 2      adulteração de A18 (adulteracao_cabecalho.py) contra XGBOOST, HIST_GB e XGB_CAMPOS:
               mesmos grupos, mesmos ataques e o mesmo gerador por seed, portanto os mesmos
               doadores sorteados de A18. Alvos: ransomwares do teste interno e do conjunto de
               2024. Descritiva, como A18.

Uso (a partir de experimento/, ambiente torch):
    python analises/boosting_robustez.py
Cada seed é salva ao terminar; rodar de novo retoma do que falta. Só CPU.
"""

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.neighbors import NearestNeighbors
from xgboost import XGBClassifier

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.adulteracao_cabecalho import GROUPS, N_DONORS, score, tamper  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import decode_fields_padded, load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.baselines import build_baselines  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402
from src.pe_fields import decode_fields  # noqa: E402

PROCESSED_DIR = EXPERIMENT_DIR / "data" / "processed"
RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "boosting_robustez"
SEEDS = list(range(42, 62))
N_BOOTSTRAP = 2000
BYTE_MODELS = ["HIST_GB", "XGBOOST", "KNN_1", "KNN_5", "RANDOM_FOREST"]
FIELD_MODELS = ["CAMPOS", "XGB_CAMPOS"]
ATTACKED = ["XGBOOST", "HIST_GB", "XGB_CAMPOS"]
COMPARISONS = [("HIST_GB", "RANDOM_FOREST"), ("HIST_GB", "GRU"), ("XGBOOST", "RANDOM_FOREST"), ("XGBOOST", "GRU"),
               ("KNN_1", "RANDOM_FOREST"), ("KNN_1", "GRU"), ("KNN_5", "RANDOM_FOREST"), ("KNN_5", "GRU"),
               ("XGB_CAMPOS", "CAMPOS"), ("XGB_CAMPOS", "XGBOOST"), ("CAMPOS", "XGBOOST")]


def xgboost(seed):
    return XGBClassifier(random_state=seed, n_jobs=-1, tree_method="hist")


def fit_bytes(x_train, y_train, x_eval, seed):
    """Os quatro modelos da A33 (mesma configuração de modelos_classicos.py) e o Random Forest."""
    out = {}
    out["HIST_GB"] = HistGradientBoostingClassifier(random_state=seed).fit(x_train, y_train).predict_proba(x_eval)[:, 1]
    out["XGBOOST"] = xgboost(seed).fit(x_train, y_train).predict_proba(x_eval)[:, 1]
    nn = NearestNeighbors(n_neighbors=5, metric="hamming", n_jobs=-1).fit(x_train)
    neighbors = np.concatenate([nn.kneighbors(x_eval[i:i + 5000], return_distance=False)
                                for i in range(0, len(x_eval), 5000)])
    out["KNN_1"] = y_train[neighbors[:, 0]].astype(float)
    out["KNN_5"] = y_train[neighbors].mean(axis=1)
    forest = build_baselines(seed)["RANDOM_FOREST"].fit(x_train, y_train)
    out["RANDOM_FOREST"] = np.concatenate([forest.predict_proba(x_eval[i:i + 20000])[:, 1]
                                           for i in range(0, len(x_eval), 20000)])
    return out


def fit_fields(f_train, y_train, f_eval, seed):
    forest = build_baselines(seed)["RANDOM_FOREST"].fit(f_train, y_train)
    return {"CAMPOS": forest.predict_proba(f_eval)[:, 1],
            "XGB_CAMPOS": xgboost(seed).fit(f_train, y_train).predict_proba(f_eval)[:, 1]}


# ---------------------------------------------------------------- parte 1: previsões e bootstrap

def predictions_for_seed(seed, features, fields, labels, x_eval, f_eval):
    """{modelo: probabilidades em [teste interno, 2024, externos]}."""
    index = np.arange(len(labels)).reshape(-1, 1)
    train = split_dataset(index, labels, random_state=seed).x_train[:, 0]
    out = fit_bytes(features[train].astype(float), labels[train], x_eval, seed)
    out |= fit_fields(fields[train], labels[train], f_eval, seed)
    return out


def check_against_saved(seed, p, n_test, n_2024):
    """O Random Forest recalculado deve repetir o salvo pela A21 (teste interno + externos)."""
    for model in ["RANDOM_FOREST", "CAMPOS"]:
        saved = np.load(RESULTS / "testes_externos" / "parciais" / f"{seed}_{model}.npy")
        mine = np.r_[p[model][:n_test], p[model][n_test + n_2024:]]
        gap = np.abs(saved - mine).max()
        assert gap < 1e-5, f"{model} seed {seed} não repete a A21 (diferença {gap:.2e})"


def load_gru(labels, n_2024):
    """Previsões da GRU já salvas, no mesmo formato [teste interno, 2024, externos], por seed."""
    p24 = pd.read_csv(RESULTS / "teste_externo_2024" / "previsoes.csv")
    p24 = p24[(p24.model == "GRU") & (p24.set == "externo")]
    out = {}
    for seed in SEEDS:
        saved = np.load(RESULTS / "testes_externos" / "parciais" / f"{seed}_GRU.npy")
        n_test = len(split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=seed).y_test)
        g = p24[p24.seed == seed].sort_values("sample").probability.to_numpy()
        assert len(g) == n_2024
        out[seed] = np.r_[saved[:n_test], g, saved[n_test:]]
    return out


def bootstrap(cube, positive, negative, groups, rng):
    """cube: {modelo: (seeds, amostras)}. Sorteios da acurácia balanceada média das seeds."""
    models = list(cube)
    detected = np.stack([(cube[m][:, positive] >= 0.5).mean(0) for m in models])
    correct = np.stack([(cube[m][:, negative] < 0.5).mean(0) for m in models])
    _, groups = np.unique(groups, return_inverse=True)
    n_groups = groups.max() + 1
    sums = np.stack([np.bincount(groups, weights=d, minlength=n_groups) for d in detected])
    sizes = np.bincount(groups, minlength=n_groups)
    draws = np.empty((N_BOOTSTRAP, len(models)))
    for b in range(N_BOOTSTRAP):
        g = np.bincount(rng.integers(0, n_groups, n_groups), minlength=n_groups)
        w = np.bincount(rng.integers(0, len(negative), len(negative)), minlength=len(negative))
        draws[b] = (sums @ g / (sizes @ g) + correct @ w / w.sum()) / 2
    observed = pd.Series((detected.mean(1) + correct.mean(1)) / 2, index=models)
    return observed, pd.DataFrame(draws, columns=models)


def intervals(cubes, info, info24, n_test, n_2024):
    """Intervalos por modelo e diferenças pareadas, com p do bootstrap e Holm por conjunto."""
    rng = np.random.default_rng(0)
    sets = {"2024": (np.flatnonzero(info24.GR == 1), np.flatnonzero(info24.GR == 0),
                     info24.family[info24.GR == 1].to_numpy())}
    for name, (pos, neg) in test_sets(info).items():
        families = np.arange(len(pos)) if name == "outras_fontes" else info.family.to_numpy()[pos]
        sets[name] = (pos, neg, families)
    offsets = {"2024": n_test, "rands": n_test + n_2024, "outras_fontes": n_test + n_2024}
    rows = []
    for name, (pos, neg, families) in sets.items():
        o = offsets[name]
        cube = {m: c[:, o:] for m, c in cubes.items()}  # pos e neg indexam a partir deste bloco
        observed, draws = bootstrap(cube, pos, neg, families, rng)
        part = []
        for m in cubes:
            low, high = np.percentile(draws[m], [2.5, 97.5])
            rows.append({"set": name, "item": m, "value": observed[m], "ci_low": low, "ci_high": high})
        for a, b in COMPARISONS:
            d = draws[a] - draws[b]
            low, high = np.percentile(d, [2.5, 97.5])
            p = max(2 * min((d <= 0).mean(), (d >= 0).mean()), 1 / N_BOOTSTRAP)
            part.append({"set": name, "item": f"{a} - {b}", "value": observed[a] - observed[b],
                         "ci_low": low, "ci_high": high, "p_bootstrap": min(p, 1.0)})
        part = pd.DataFrame(part)
        part["p_holm"] = holm(part.p_bootstrap)
        rows.extend(part.to_dict("records"))
    return pd.DataFrame(rows)


def same_collection(cubes, labels):
    """Acurácia balanceada por seed no teste interno e o t de Nadeau e Bengio para os campos."""
    rows = []
    for k, seed in enumerate(SEEDS):
        split = split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=seed)
        y = split.y_test
        for m, c in cubes.items():
            p = c[k, :len(y)] >= 0.5
            rows.append({"seed": seed, "model": m, "balanced_accuracy": (p[y == 1].mean() + 1 - p[y == 0].mean()) / 2})
    table = pd.DataFrame(rows)
    wide = table.pivot(index="seed", columns="model", values="balanced_accuracy")
    ratio = len(split.y_test) / len(split.y_train)
    tests = []
    for a, b in [("XGB_CAMPOS", "CAMPOS"), ("XGB_CAMPOS", "XGBOOST")]:
        t = corrected_paired_test((wide[a] - wide[b]).to_numpy(), ratio)
        tests.append({"a": a, "b": b, **{k: t[k] for k in ["mean_difference", "ci_low", "ci_high",
                                                          "p_corrected", "seeds_a_better"]}})
    tests = pd.DataFrame(tests)
    tests["p_holm"] = holm(tests.p_corrected)
    return table, tests


# ---------------------------------------------------------------- parte 2: adulteração

def attack_seed(seed, features, labels, x24, y24):
    """Repete run_seed de adulteracao_cabecalho.py com os modelos de boosting (mesmos doadores)."""
    split = split_dataset(features, labels, random_state=seed)
    xt, yt = split.x_train.astype(float), split.y_train
    hist = HistGradientBoostingClassifier(random_state=seed).fit(xt, yt)
    xgb = xgboost(seed).fit(xt, yt)
    xgb_fields = xgboost(seed).fit(decode_fields(split.x_train).to_numpy(), yt)
    predictors = {"XGBOOST": lambda x: xgb.predict_proba(x.astype(float))[:, 1],
                  "HIST_GB": lambda x: hist.predict_proba(x.astype(float))[:, 1],
                  "XGB_CAMPOS": lambda x: xgb_fields.predict_proba(decode_fields(x).to_numpy())[:, 1]}
    donors = split.x_train[split.y_train == 0]
    targets = {"interno": split.x_test[split.y_test == 1], "externo": x24[y24 == 1]}
    rng = np.random.default_rng(seed)  # a mesma sequência de sorteios de A18
    frames = []
    for set_name, x in targets.items():
        clean = {m: predictors[m](x) for m in ATTACKED}

        def add(group, attack, probabilities):
            for m, p in probabilities.items():
                frames.append(pd.DataFrame({"seed": seed, "set": set_name, "model": m, "group": group,
                                            "attack": attack, "sample": np.arange(len(x)),
                                            "clean": clean[m], "probability": p}))

        add("nenhum", "nenhum", clean)
        for group in GROUPS + ["tudo"]:
            groups = GROUPS if group == "tudo" else [group]
            zeroed = np.stack([tamper(row, groups) for row in x])
            add(group, "zerar", {m: predictors[m](zeroed) for m in ATTACKED})
            chosen = donors[rng.integers(0, len(donors), len(x))]
            copied = np.stack([tamper(row, groups, d) for row, d in zip(x, chosen)])
            add(group, "copiar", {m: predictors[m](copied) for m in ATTACKED})
        best = {m: np.ones(len(x)) for m in ATTACKED}
        for _ in range(N_DONORS):
            chosen = donors[rng.integers(0, len(donors), len(x))]
            copied = np.stack([tamper(row, GROUPS, d) for row, d in zip(x, chosen)])
            for m in ATTACKED:
                best[m] = np.minimum(best[m], predictors[m](copied))
        add("tudo", "melhor_de_20", best)
    return pd.concat(frames, ignore_index=True)


# ---------------------------------------------------------------- execução

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    partial = OUTPUT_DIR / "parciais"
    partial.mkdir(exist_ok=True)
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x24, y24, info24 = load_2024(features)
    x_ext, info = load_external()
    fields = decode_fields_padded(features).to_numpy()
    ext_fields = np.load(PROCESSED_DIR / "externos_campos.npy")
    fields24 = decode_fields_padded(x24).to_numpy()
    n_2024 = len(y24)

    cubes = {m: [] for m in BYTE_MODELS + FIELD_MODELS}
    n_tests = []
    for seed in SEEDS:
        split = split_dataset(features, labels, random_state=seed)
        n_test = len(split.y_test)
        n_tests.append(n_test)
        path = partial / f"previsoes_{seed}.npz"
        if not path.exists():
            start = time.perf_counter()
            x_eval = np.concatenate([split.x_test, x24, x_ext]).astype(float)
            test_fields = fields[split_dataset(np.arange(len(labels)).reshape(-1, 1), labels,
                                               random_state=seed).x_test[:, 0]]
            f_eval = np.concatenate([test_fields, fields24, ext_fields])
            p = predictions_for_seed(seed, features, fields, labels, x_eval, f_eval)
            check_against_saved(seed, p, n_test, n_2024)
            np.savez_compressed(path, **{m: v.astype(np.float32) for m, v in p.items()})
            print(f"seed {seed}: previsões em {time.perf_counter() - start:.0f} s", flush=True)
        saved = np.load(path)
        for m in cubes:
            cubes[m].append(saved[m])
    gru = load_gru(labels, n_2024)
    cubes["GRU"] = [gru[s] for s in SEEDS]

    # As seeds têm testes internos do mesmo tamanho (divisão estratificada): o cubo é retangular.
    assert len(set(n_tests)) == 1
    n_test = n_tests[0]
    cubes = {m: np.stack(v) for m, v in cubes.items()}

    table, field_tests = same_collection(cubes, labels)
    boot = intervals(cubes, info, info24, n_test, n_2024)

    # Conferência com a A33: mesma acurácia balanceada por seed no teste interno.
    a33 = pd.read_csv(RESULTS / "modelos_classicos" / "metricas_por_rodada.csv")
    a33 = a33[(a33.protocol == "mesma_coleta") & a33.model.isin(["HIST_GB", "XGBOOST", "KNN_1", "KNN_5"])]
    merged = a33.merge(table, on=["seed", "model"], suffixes=("_a33", ""))
    gap = (merged.balanced_accuracy_a33 - merged.balanced_accuracy).abs().max()
    print(f"Diferença máxima para a A33 na mesma coleta: {gap:.2e}")

    attack_parts = []
    for seed in SEEDS:
        path = partial / f"adulteracao_{seed}.csv"
        if not path.exists():
            frame = attack_seed(seed, features, labels, x24, y24)
            temporary = path.with_suffix(".tmp")
            frame.to_csv(temporary, index=False)
            temporary.replace(path)
            print(f"seed {seed}: adulteração concluída", flush=True)
        attack_parts.append(pd.read_csv(path))
    attacks = pd.concat(attack_parts, ignore_index=True)
    keys = ["set", "model", "group", "attack", "seed"]
    per_seed = pd.DataFrame([{**dict(zip(keys, k)), **score(g)} for k, g in attacks.groupby(keys)])
    a18 = pd.read_csv(RESULTS / "adulteracao_cabecalho" / "metricas_por_seed.csv")
    per_seed = pd.concat([a18, per_seed], ignore_index=True)
    attack_summary = (per_seed[per_seed.group.isin(["nenhum", "tudo"])]
                      .groupby(["set", "attack", "model"])[["recall", "evasion"]].agg(["mean", "std"]))

    summary = table.groupby("model").balanced_accuracy.agg(["mean", "std"])
    table.to_csv(OUTPUT_DIR / "mesma_coleta_por_seed.csv", index=False)
    field_tests.to_csv(OUTPUT_DIR / "testes_campos_mesma_coleta.csv", index=False)
    boot.to_csv(OUTPUT_DIR / "intervalos_bootstrap.csv", index=False)
    per_seed.to_csv(OUTPUT_DIR / "adulteracao_por_seed.csv", index=False)
    attack_summary.to_csv(OUTPUT_DIR / "adulteracao_resumo.csv")

    pd.set_option("display.width", 200)
    print("\nMesma coleta, acurácia balanceada:\n", summary.round(3))
    print("\nCampos na mesma coleta (Nadeau e Bengio, Holm):\n", field_tests.round(4).to_string(index=False))
    print("\nBootstrap nos conjuntos fixos:\n", boot.round(4).to_string(index=False))
    print("\nAdulteração (todos os campos editáveis):\n", attack_summary.round(3).to_string())
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
