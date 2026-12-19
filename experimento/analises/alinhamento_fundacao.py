"""O alinhamento ajuda os modelos de fundação tabulares? (A53). Ver ../DECISOES.md (A53).

O TabPFN e o TabICL tratam cada posição como uma coluna, como as árvores, mas só receberam bytes crus (A33) e campos (A35).

Feita a partir de 17/12/2026, DEPOIS de conhecidos A33, A35, A39 e A47: é uma extensão para o site e não está na monografia.

Definido ANTES de rodar:
  entrada       ALINHADO, a da A39: área DOS completada com zeros até 512 bytes + 768 bytes a partir da assinatura PE
  modelos       TABPFN e TABICL, parâmetros padrão, como na A33 (modelos_classicos.fit_predict_foundation)
  protocolos    os mesmos da A33: seeds 42 a 61 na mesma coleta, 2024 e MarauderMap + Goodware; RanDS com 20 seeds no
                TabICL e 5 no TabPFN (42 a 46), pelo tempo; famílias nunca vistas com 5 repetições x 5 partes (A5)
  comparações   ALINHADO - BYTES nos dois modelos, com as métricas da A33 nas mesmas divisões. Mesma coleta e famílias: t de
                Nadeau e Bengio (0,15/0,70 e 0,20/0,60), Holm sobre as 2 comparações de cada teste. Conjuntos fixos:
                descritiva (média e em quantas seeds ALINHADO > BYTES), como na A33, que não guardou previsões por arquivo.
  previsão      ganhos parecidos com os das árvores (A39), com o maior no RanDS.

Uso (a partir de experimento/, ambiente torch, GPU):
    python analises/alinhamento_fundacao.py            # roda o que falta e resume
    python analises/alinhamento_fundacao.py --resumo   # só resume
Cada rodada é salva ao terminar; rodar de novo retoma do que falta.
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.alinhamento_pe import align, balanced_accuracy  # noqa: E402
from analises.divisao_por_familia import N_FOLDS, assign_folds, load_families  # noqa: E402
from analises.divisao_por_familia import SEEDS as FAMILY_SEEDS  # noqa: E402
from analises.modelos_classicos import fit_predict_foundation  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "alinhamento_fundacao"
PARTIAL = OUTPUT_DIR / "parciais"
SEEDS = list(range(42, 62))
MODELS = ["TABICL", "TABPFN"]
RANDS_SEEDS = {"TABICL": SEEDS, "TABPFN": SEEDS[:5]}
TESTS = ["mesma_coleta", "familias", "2024", "rands", "outras_fontes"]


def run(features, labels, x24, y24, x_ext, info):
    """Um arquivo por modelo e rodada, com as probabilidades e os rótulos de cada teste."""
    PARTIAL.mkdir(parents=True, exist_ok=True)
    x = align(features)[0].astype(np.uint8)
    sets = {name: np.concatenate(pair) for name, pair in test_sets(info).items()}
    y_sets = {name: np.r_[np.ones(len(p)), np.zeros(len(n))].astype(int) for name, (p, n) in test_sets(info).items()}
    external = {name: align(x_ext[i])[0].astype(np.uint8) for name, i in sets.items()}
    x24 = align(x24)[0].astype(np.uint8)
    index = np.arange(len(labels)).reshape(-1, 1)
    families = load_families(features, labels)

    def execute(model, name, tr, blocks, seed):
        path = PARTIAL / f"{model}_{name}.npz"
        if path.exists():
            return
        start = time.perf_counter()
        x_eval = np.concatenate([b[0] for b in blocks.values()]).astype(float)
        p = fit_predict_foundation(x[tr].astype(float), labels[tr], x_eval, seed, model)[model]
        assert np.isfinite(p).all(), f"previsões inválidas em {path.name}"
        out, offset = {}, 0
        for test, (_, y) in blocks.items():
            out[f"p_{test}"], out[f"y_{test}"] = p[offset:offset + len(y)].astype(np.float32), y
            offset += len(y)
        np.savez_compressed(path, **out)
        print(f"{model} {name}: {time.perf_counter() - start:.0f} s", flush=True)

    for model in MODELS:
        for seed in SEEDS:
            split = split_dataset(index, labels, random_state=seed)
            tr, te = split.x_train[:, 0], split.x_test[:, 0]
            execute(model, f"{seed}", tr, {"mesma_coleta": (x[te], labels[te]), "2024": (x24, y24),
                                           "outras_fontes": (external["outras_fontes"], y_sets["outras_fontes"])}, seed)
        for seed in FAMILY_SEEDS:
            folds = assign_folds(labels, families, seed)["familia"]
            for k in range(N_FOLDS):
                te = np.flatnonzero(folds == k)
                tr = np.flatnonzero((folds != k) & (folds != (k + 1) % N_FOLDS))
                assert not (set(families[tr]) & set(families[te])) - {0}, "família do teste no treino"
                execute(model, f"familias_{seed}_{k}", tr, {"familias": (x[te], labels[te])}, seed)
    for model in MODELS:  # o RanDS por último: é a parte longa
        for seed in RANDS_SEEDS[model]:
            tr = split_dataset(index, labels, random_state=seed).x_train[:, 0]
            execute(model, f"rands_{seed}", tr, {"rands": (external["rands"], y_sets["rands"])}, seed)


def summarize():
    rows = []
    for path in sorted(PARTIAL.glob("*.npz")):
        model, _, name = path.stem.partition("_")
        data = np.load(path)
        round_name = name.removeprefix("familias_").removeprefix("rands_").replace("_", "-")
        rows += [{"teste": k[2:], "rodada": round_name, "model": f"{model}_ALINHADO",
                  "balanced_accuracy": balanced_accuracy(data[f"y_{k[2:]}"], data[k])} for k in data.files if k.startswith("p_")]
    raw = pd.read_csv(RESULTS / "modelos_classicos" / "metricas_por_rodada.csv")
    raw = raw[raw.model.isin(MODELS)]
    rows += [{"teste": r.protocol, "rodada": f"{r.seed}-{int(r.fold)}" if r.protocol == "familias" else str(r.seed),
              "model": f"{r.model}_BYTES", "balanced_accuracy": r.balanced_accuracy} for r in raw.itertuples()]
    table = pd.DataFrame(rows)
    tests = []
    for test in TESTS:
        wide = table[table.teste == test].pivot(index="rodada", columns="model", values="balanced_accuracy")
        for model in MODELS:
            a, b = f"{model}_ALINHADO", f"{model}_BYTES"
            expected = 25 if test == "familias" else len(RANDS_SEEDS[model]) if test == "rands" else 20
            pair = wide[[a, b]].dropna()
            assert len(pair) == expected == wide[a].notna().sum(), (test, model, len(pair), expected)
            d = (pair[a] - pair[b]).to_numpy()
            row = {"conjunto": test, "a": a, "b": b, "rodadas": len(d), "diferenca": d.mean(), "a_melhor": int((d > 0).sum())}
            if test in ("mesma_coleta", "familias"):
                t = corrected_paired_test(d, 0.15 / 0.70 if test == "mesma_coleta" else 0.20 / 0.60)
                row |= {"ic95_low": t["ci_low"], "ic95_high": t["ci_high"], "p": t["p_corrected"]}
            tests.append(row)
    tests = pd.DataFrame(tests)
    for test in ("mesma_coleta", "familias"):
        mask = tests.conjunto == test
        tests.loc[mask, "p_holm"] = holm(tests.loc[mask, "p"])
    summary = table.groupby(["model", "teste"]).balanced_accuracy.mean().unstack()[TESTS]
    table.to_csv(OUTPUT_DIR / "metricas_por_rodada.csv", index=False)
    tests.to_csv(OUTPUT_DIR / "comparacoes.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    with pd.option_context("display.width", 220):
        print("\nAcurácia balanceada média:\n", summary.round(3))
        print("\nComparações:\n", tests.round(4).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resumo", action="store_true")
    args = parser.parse_args()
    if not args.resumo:
        features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
        x24, y24, _ = load_2024(features)
        run(features, labels, x24, y24, *load_external())
    summarize()


if __name__ == "__main__":
    main()
