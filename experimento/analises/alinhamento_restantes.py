"""O alinhamento ajuda qualquer modelo que lê cada posição como uma coluna? (A51). Ver ../DECISOES.md (A51).

Na A39, alinhar os bytes pela assinatura PE ajudou muito o Random Forest e o XGBoost; nas redes recorrentes (A43) e nas
CNNs (A46) o ganho foi menor. A explicação dada foi que as árvores tratam cada posição como uma variável separada. Outros
modelos fazem o mesmo e nunca receberam os bytes alinhados: regressão logística, HistGradientBoosting, vizinhos mais
próximos e MLP. A MLP também nunca recebeu bytes crus (A40: só campos).

Feita em 17/12/2026, DEPOIS de conhecidos A39, A40, A43, A46 e A47: é uma extensão para o site e não está na monografia.

Definido ANTES de rodar:
  entradas      BYTES     os 1.024 bytes
                ALINHADO  área DOS completada com zeros até 512 bytes + 768 bytes a partir da assinatura PE (A39)
  modelos       LOGREG    regressão logística sobre byte/255 (a de src/baselines.py)
                HGB       HistGradientBoosting, parâmetros padrão (A33)
                KNN1/5    1 e 5 vizinhos, distância de Hamming (A33)
                MLP       a receita da A40, sem mudança: quantis para normal ajustados no treino, 4 configurações
                          escolhidas na validação. Só a entrada muda em relação à MLP com campos.
                MLP255    verificação descritiva: a mesma MLP e a mesma grade com byte/255 no lugar dos quantis,
                          caso a transformação por quantis prejudique os bytes
  treino        LOGREG, HGB e KNN com BYTES não são refeitos: valem as previsões salvas (A21, A9, A34 e, por família, A47)
  protocolos    os de sempre: seeds 42 a 61 na mesma coleta, 2024, RanDS e MarauderMap + Goodware; famílias nunca
                vistas com 5 repetições x 5 partes (A5)
  comparações   ALINHADO - BYTES em LOGREG, HGB, KNN1, KNN5 e MLP; MLP campos - MLP BYTES; MLP campos - MLP ALINHADO:
                7 comparações de acurácia balanceada, Holm em cada um dos 5 testes. Mesma coleta e famílias: t de Nadeau
                e Bengio (0,15/0,70 e 0,20/0,60); conjuntos fixos: bootstrap em dois níveis da A37.
  previsão      (a) ALINHADO acima de BYTES nos 5 modelos, com o maior ganho no RanDS, como nas árvores;
                (b) a MLP com campos acima da MLP com BYTES em todos os testes, menos talvez no MarauderMap + Goodware,
                    onde a MLP com campos já tinha desabado (A40);
                (c) a MLP ALINHADO entre as duas.
  leitura       se (a) falhar em algum modelo, "ler por coluna" não basta para explicar o ganho das árvores.

Uso (a partir de experimento/, ambiente torch; só CPU):
    python analises/alinhamento_restantes.py            # roda o que falta e resume
    python analises/alinhamento_restantes.py --teste    # 1 seed e 1 parte, saída em parciais_teste/; só confere o código
    python analises/alinhamento_restantes.py --resumo   # só resume
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.neighbors import NearestNeighbors
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.alinhamento_pe import align, balanced_accuracy  # noqa: E402
from analises.divisao_por_familia import N_FOLDS, assign_folds, load_families  # noqa: E402
from analises.divisao_por_familia import SEEDS as FAMILY_SEEDS  # noqa: E402
from analises.equivalencia import N_BOOTSTRAP, two_level  # noqa: E402
from analises.mlp_campos import GRID, tune  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.baselines import build_baselines  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "alinhamento_restantes"
SEEDS = list(range(42, 62))
COMPARISONS = [("LOGREG_ALINHADO", "LOGREG_BYTES"), ("HGB_ALINHADO", "HGB_BYTES"), ("KNN1_ALINHADO", "KNN1_BYTES"),
               ("KNN5_ALINHADO", "KNN5_BYTES"), ("MLP_ALINHADO", "MLP_BYTES"), ("MLP_CAMPOS", "MLP_BYTES"),
               ("MLP_CAMPOS", "MLP_ALINHADO")]
# Nomes das referências por família em familias_restantes/metricas_por_rodada.csv
FAMILY_REFERENCES = {"LOGREG": "LOGREG_BYTES", "HIST_GB": "HGB_BYTES", "KNN_1": "KNN1_BYTES", "KNN_5": "KNN5_BYTES",
                     "MLP_CAMPOS": "MLP_CAMPOS"}


def in_chunks(model, x, size=20000):
    return np.concatenate([model.predict_proba(x[i:i + size])[:, 1] for i in range(0, len(x), size)])


def tune_255(x_tr, y_tr, x_val, y_val, seed):
    """A mesma grade e a mesma escolha de mlp_campos.tune, com byte/255 no lugar da transformação por quantis."""
    best, best_key, chosen = None, None, None
    for i, params in enumerate(GRID):
        model = make_pipeline(FunctionTransformer(lambda x: x / 255.0),
                              MLPClassifier(max_iter=300, early_stopping=True, n_iter_no_change=20, random_state=seed,
                                            **params)).fit(x_tr, y_tr)
        p = model.predict_proba(x_val)[:, 1]
        key = (balanced_accuracy(y_val, p), roc_auc_score(y_val, p))
        if best_key is None or key > best_key:
            best, best_key, chosen = model, key, i
    return best, chosen, best_key


def fit_all(base, labels, tr, va, evaluation, seed):
    """({modelo: probabilidades em evaluation}, configurações escolhidas) para os modelos que faltam."""
    out, choices = {}, []
    x, x_eval, y = base["ALINHADO"], evaluation["ALINHADO"], labels[tr]
    logreg = build_baselines(seed)["LOGREG"].fit(x[tr].astype(float), y)
    assert logreg[-1].n_iter_.max() < 5000, "regressão logística sem convergir"
    out["LOGREG_ALINHADO"] = in_chunks(logreg, x_eval.astype(float))
    hgb = HistGradientBoostingClassifier(random_state=seed).fit(x[tr].astype(float), y)
    out["HGB_ALINHADO"] = in_chunks(hgb, x_eval.astype(float))
    nn = NearestNeighbors(n_neighbors=5, metric="hamming", n_jobs=-1).fit(x[tr].astype(float))
    neighbors = np.concatenate([nn.kneighbors(x_eval[i:i + 5000].astype(float), return_distance=False)
                                for i in range(0, len(x_eval), 5000)])
    out["KNN1_ALINHADO"] = y[neighbors[:, 0]].astype(float)
    out["KNN5_ALINHADO"] = y[neighbors].mean(axis=1)
    for rep in ["BYTES", "ALINHADO"]:
        f = base[rep].astype(float)
        for name, search in [(f"MLP_{rep}", tune), (f"MLP255_{rep}", tune_255)]:
            model, chosen, (ba, auc) = search(f[tr], y, f[va], labels[va], seed)
            out[name] = in_chunks(model, evaluation[rep].astype(float))
            choices.append({"modelo": name, "config": chosen, **GRID[chosen], "ba_validacao": ba, "auc_validacao": auc})
    for name, p in out.items():
        assert np.isfinite(p).all(), f"previsões inválidas em {name}"
    return {m: p.astype(np.float32) for m, p in out.items()}, choices


def run(features, labels, x24, x_ext, test):
    partial = OUTPUT_DIR / ("parciais_teste" if test else "parciais")
    partial.mkdir(parents=True, exist_ok=True)
    base = {"BYTES": features, "ALINHADO": align(features)[0].astype(np.uint8)}
    outside = np.concatenate([x24, x_ext])
    if test:
        outside = outside[:500]
    external = {"BYTES": outside, "ALINHADO": align(outside)[0].astype(np.uint8)}
    index = np.arange(len(labels)).reshape(-1, 1)

    def execute(name, tr, va, te, evaluation, seed, extra):
        path = partial / f"{name}.npz"
        if path.exists():
            return
        start = time.perf_counter()
        out, choices = fit_all(base, labels, tr, va, evaluation, seed)
        pd.DataFrame(choices).assign(rodada=name).to_csv(partial / f"escolhas_{name}.csv", index=False)
        np.savez_compressed(path, **out, **extra)
        print(f"{name}: {time.perf_counter() - start:.0f} s", flush=True)

    families = load_families(features, labels)
    for seed in FAMILY_SEEDS[:1] if test else FAMILY_SEEDS:
        folds = assign_folds(labels, families, seed)["familia"]
        for k in range(1 if test else N_FOLDS):
            te = np.flatnonzero(folds == k)
            va = np.flatnonzero(folds == (k + 1) % N_FOLDS)
            tr = np.flatnonzero((folds != k) & (folds != (k + 1) % N_FOLDS))
            assert not (set(families[tr]) & set(families[te])) - {0}, "família do teste no treino"
            execute(f"familias_{seed}_{k}", tr, va, te, {r: x[te] for r, x in base.items()}, seed, {"te": te})
    for seed in SEEDS[:1] if test else SEEDS:
        split = split_dataset(index, labels, random_state=seed)
        tr, va, te = (s[:, 0] for s in (split.x_train, split.x_val, split.x_test))
        execute(f"{seed}", tr, va, te, {r: np.concatenate([base[r][te], external[r]]) for r in base}, seed, {})


def load_cubes(labels, n_2024):
    """{modelo: (seeds, [teste interno, 2024, externos])}: os novos e as referências já salvas."""
    loaded = [np.load(OUTPUT_DIR / "parciais" / f"{s}.npz") for s in SEEDS]
    cubes = {m: np.stack([d[m] for d in loaded]) for m in loaded[0].files}
    a34 = [np.load(RESULTS / "boosting_robustez" / "parciais" / f"previsoes_{s}.npz") for s in SEEDS]
    for saved, name in [("HIST_GB", "HGB_BYTES"), ("KNN_1", "KNN1_BYTES"), ("KNN_5", "KNN5_BYTES")]:
        cubes[name] = np.stack([d[saved] for d in a34])
    cubes["MLP_CAMPOS"] = np.stack([np.load(RESULTS / "mlp_campos" / "parciais" / f"{s}.npz")["MLP_CAMPOS"] for s in SEEDS])
    p24 = pd.read_csv(RESULTS / "teste_externo_2024" / "previsoes.csv")
    p24 = p24[(p24.set == "externo") & (p24.model == "LOGREG")]
    rows = []
    for seed in SEEDS:
        saved = np.load(RESULTS / "testes_externos" / "parciais" / f"{seed}_LOGREG.npy")
        n_test = len(split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=seed).y_test)
        g = p24[p24.seed == seed].sort_values("sample").probability.to_numpy()
        assert len(g) == n_2024
        rows.append(np.r_[saved[:n_test], g, saved[n_test:]])
    cubes["LOGREG_BYTES"] = np.stack(rows)
    assert len({c.shape for c in cubes.values()}) == 1, {m: c.shape for m, c in cubes.items()}
    return cubes


def paired(wide, test, ratio):
    rows = []
    for a, b in COMPARISONS:
        t = corrected_paired_test((wide[a] - wide[b]).to_numpy(), ratio)
        rows.append({"conjunto": test, "a": a, "b": b, "diferenca": t["mean_difference"], "ic95_low": t["ci_low"],
                     "ic95_high": t["ci_high"], "p": t["p_corrected"]})
    return rows


def summarize(labels, y24, info24, info):
    cubes = load_cubes(labels, len(y24))
    index = np.arange(len(labels)).reshape(-1, 1)
    rows, tests = [], []
    for k, seed in enumerate(SEEDS):
        y = split_dataset(index, labels, random_state=seed).y_test
        rows += [{"teste": "mesma_coleta", "rodada": str(seed), "model": m, "balanced_accuracy": balanced_accuracy(y, c[k, :len(y)])}
                 for m, c in cubes.items()]
    n_test = len(y)
    for f in sorted((OUTPUT_DIR / "parciais").glob("familias_*.npz")):
        data = np.load(f)
        rows += [{"teste": "familias", "rodada": f.stem[len("familias_"):].replace("_", "-"), "model": m,
                  "balanced_accuracy": balanced_accuracy(labels[data["te"]], data[m])} for m in data.files if m != "te"]
    saved = pd.read_csv(RESULTS / "familias_restantes" / "metricas_por_rodada.csv")
    saved = saved[saved.model.isin(FAMILY_REFERENCES)]
    rows += [{"teste": "familias", "rodada": r, "model": FAMILY_REFERENCES[m], "balanced_accuracy": b}
             for r, m, b in zip(saved["round"], saved.model, saved.balanced_accuracy)]

    rng = np.random.default_rng(0)
    sets = {"2024": (np.flatnonzero(info24.GR == 1), np.flatnonzero(info24.GR == 0),
                     info24.family[info24.GR == 1].to_numpy(), n_test)}
    for name, (pos, neg) in test_sets(info).items():
        fam = np.arange(len(pos)) if name == "outras_fontes" else info.family.to_numpy()[pos]
        sets[name] = (pos, neg, fam, n_test + len(y24))
    for name, (pos, neg, fam, offset) in sets.items():
        observed, _, two = two_level({m: c[:, offset:] for m, c in cubes.items()}, pos, neg, fam, rng)
        for m, c in cubes.items():
            p = c[:, offset:] >= 0.5
            ba = (p[:, pos].mean(1) + 1 - p[:, neg].mean(1)) / 2
            rows += [{"teste": name, "rodada": str(s), "model": m, "balanced_accuracy": v} for s, v in zip(SEEDS, ba)]
        for a, b in COMPARISONS:
            d = two[a] - two[b]
            low, high = np.percentile(d, [2.5, 97.5])
            tests.append({"conjunto": name, "a": a, "b": b, "diferenca": observed[a] - observed[b], "ic95_low": low,
                          "ic95_high": high, "p": max(2 * min((d <= 0).mean(), (d >= 0).mean()), 1 / N_BOOTSTRAP)})
    table = pd.DataFrame(rows)
    counts = table.groupby(["teste", "model"]).rodada.nunique().unstack(0)
    assert (counts["familias"] == 25).all() and (counts.drop(columns="familias") == 20).all().all(), counts
    for test, ratio in [("mesma_coleta", 0.15 / 0.70), ("familias", 0.20 / 0.60)]:
        tests += paired(table[table.teste == test].pivot(index="rodada", columns="model", values="balanced_accuracy"), test, ratio)
    tests = pd.DataFrame(tests)
    tests["p_holm"] = tests.groupby("conjunto").p.transform(holm)
    order = ["mesma_coleta", "familias", "2024", "rands", "outras_fontes"]
    summary = table.groupby(["model", "teste"]).balanced_accuracy.mean().unstack()[order]
    choices = pd.concat([pd.read_csv(f, dtype={"rodada": str}) for f in sorted((OUTPUT_DIR / "parciais").glob("escolhas_*.csv"))])

    table.to_csv(OUTPUT_DIR / "metricas_por_rodada.csv", index=False)
    tests.to_csv(OUTPUT_DIR / "comparacoes.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    choices.to_csv(OUTPUT_DIR / "configuracoes_escolhidas.csv", index=False)
    with pd.option_context("display.width", 220):
        print("\nAcurácia balanceada média:\n", summary.round(3))
        print("\nComparações:\n", tests.round(4).to_string(index=False))
        print("\nConfigurações escolhidas:\n", choices.groupby(["modelo", "config"]).size().unstack(fill_value=0))
    print(f"\nSaídas em {OUTPUT_DIR}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teste", action="store_true")
    parser.add_argument("--resumo", action="store_true")
    args = parser.parse_args()
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x24, y24, info24 = load_2024(features)
    x_ext, info = load_external()
    if not args.resumo:
        run(features, labels, x24, x_ext, args.teste)
    if not args.teste:
        summarize(labels, y24, info24, info)


if __name__ == "__main__":
    main()
