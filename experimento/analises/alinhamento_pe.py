"""Alinhar os bytes pela assinatura PE aproxima os bytes dos campos interpretados? (A39). Ver ../DECISOES.md (A39).

Nos 1.024 bytes brutos, a posição de cada campo depende de onde começa a assinatura PE (e_lfanew, de 64 a
512 bytes no dataset original e de 12 a 752 nas bases externas). O mesmo campo cai em colunas diferentes de
um arquivo para outro, e um modelo sobre bytes precisa aprender cada posição separadamente. Os campos
interpretados resolvem isso por construção. Pergunta: quanto da vantagem dos campos vem só do alinhamento?

Definido ANTES de rodar:
  representações  BYTES      os 1.024 bytes (previsões já salvas na A34)
                  ALINHADO   a área DOS [0, e_lfanew) completada com zeros até 512 bytes, seguida de 768
                             bytes a partir da assinatura PE (completados com zeros após o byte 1.024):
                             a mesma informação, com o cabeçalho PE sempre nas mesmas colunas
                  SO_PE      só os 768 bytes a partir da assinatura PE (sem stub DOS e Rich header)
  modelos         Random Forest (500 árvores) e XGBoost, parâmetros padrão, como na A34
  divisões        seeds 42 a 61; testes: mesma coleta, 2024, RanDS e MarauderMap + Goodware
  comparações     ALINHADO − BYTES e SO_PE − BYTES (RF e XGB) e RF ALINHADO − RF CAMPOS: 5 comparações,
                  Holm em cada conjunto. Mesma coleta: t de Nadeau e Bengio; conjuntos fixos: bootstrap
                  em dois níveis da A37.
  previsão        se o desalinhamento explica parte da vantagem dos campos, ALINHADO > BYTES fora da coleta
                  e a distância para CAMPOS diminui.
  observação      quando e_lfanew passa de 512 (só em bases externas), a área DOS é cortada em 512 bytes.

Uso (a partir de experimento/; só CPU):
    python analises/alinhamento_pe.py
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

from analises.equivalencia import N_BOOTSTRAP, two_level  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "alinhamento_pe"
SEEDS = list(range(42, 62))
THREADS = 8
DOS, PE = 512, 768
COMPARISONS = [("RF_ALINHADO", "RF_BYTES"), ("XGB_ALINHADO", "XGB_BYTES"),
               ("RF_SO_PE", "RF_BYTES"), ("XGB_SO_PE", "XGB_BYTES"), ("RF_ALINHADO", "RF_CAMPOS")]


def align(x):
    """(ALINHADO, SO_PE) a partir dos 1.024 bytes."""
    x = np.asarray(x, dtype=np.uint8)
    pe = x[:, 0x3C:0x40].copy().view("<u4")[:, 0].astype(np.int64)
    padded = np.zeros((len(x), 1024 + PE), dtype=np.uint8)
    padded[:, :1024] = x
    columns = np.arange(PE)
    pe_part = padded[np.arange(len(x))[:, None], np.minimum(pe, 1024)[:, None] + columns]
    dos = x[:, :DOS].copy()
    dos[np.arange(DOS)[None, :] >= pe[:, None]] = 0
    return np.hstack([dos, pe_part]).astype(np.float32), pe_part.astype(np.float32)


def balanced_accuracy(y, p):
    hit = p >= 0.5
    return (hit[y == 1].mean() + 1 - hit[y == 0].mean()) / 2


def predict(model, x):
    return np.concatenate([model.predict_proba(x[i:i + 20000])[:, 1] for i in range(0, len(x), 20000)])


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    partial = OUTPUT_DIR / "parciais"
    partial.mkdir(exist_ok=True)
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x24, y24, info24 = load_2024(features)
    x_ext, info = load_external()
    base = dict(zip(["ALINHADO", "SO_PE"], align(features)))
    evaluation = dict(zip(["ALINHADO", "SO_PE"], align(np.concatenate([x24, x_ext]))))
    index = np.arange(len(labels)).reshape(-1, 1)

    # Conferência: o cabeçalho PE alinhado começa sempre com a assinatura "PE\0\0".
    assert (base["SO_PE"][:, :4] == [0x50, 0x45, 0, 0]).all()

    for seed in SEEDS:
        path = partial / f"{seed}.npz"
        if path.exists():
            continue
        start = time.perf_counter()
        split = split_dataset(index, labels, random_state=seed)
        tr, te = split.x_train[:, 0], split.x_test[:, 0]
        out = {}
        for rep in ["ALINHADO", "SO_PE"]:
            x_eval = np.concatenate([base[rep][te], evaluation[rep]])
            forest = RandomForestClassifier(n_estimators=500, random_state=seed, n_jobs=THREADS)
            out[f"RF_{rep}"] = predict(forest.fit(base[rep][tr], labels[tr]), x_eval).astype(np.float32)
            xgb = XGBClassifier(random_state=seed, n_jobs=THREADS, tree_method="hist")
            out[f"XGB_{rep}"] = predict(xgb.fit(base[rep][tr], labels[tr]), x_eval).astype(np.float32)
        np.savez_compressed(path, **out)
        print(f"seed {seed}: {time.perf_counter() - start:.0f} s", flush=True)

    loaded = [np.load(partial / f"{s}.npz") for s in SEEDS]
    cubes = {m: np.stack([l[m] for l in loaded]) for m in loaded[0].files}
    a34 = [np.load(RESULTS / "boosting_robustez" / "parciais" / f"previsoes_{s}.npz") for s in SEEDS]
    cubes["RF_BYTES"] = np.stack([d["RANDOM_FOREST"] for d in a34])
    cubes["XGB_BYTES"] = np.stack([d["XGBOOST"] for d in a34])
    cubes["RF_CAMPOS"] = np.stack([d["CAMPOS"] for d in a34])
    assert {c.shape for c in cubes.values()}.__len__() == 1, {m: c.shape for m, c in cubes.items()}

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
