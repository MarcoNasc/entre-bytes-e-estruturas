"""Famílias nunca vistas para os modelos que só tinham o teste na mesma coleta (A47). Ver ../DECISOES.md (A47).

Uma tabela de cobertura dos modelos por protocolo mostrou que o protocolo de famílias
nunca vistas (A5) só cobria os bytes e o Random Forest com campos. A conclusão "campos e alinhamento ajudam mais do
que a arquitetura" foi apoiada, nesse protocolo, só pelo Random Forest. A A47 roda o mesmo protocolo nos demais.

Definido ANTES de rodar:
  protocolo    o de A5 (analises/divisao_por_familia.py): 5 repetições (seeds 42 a 46) x 5 partes, com as famílias
               inteiras em uma parte; teste = parte k, validação = parte k+1, treino = as outras 3 (25 rodadas)
  modelos      campos (41 e sem os 6 de origem)  XGBoost, HistGradientBoosting, regressão logística, 1 e 5 vizinhos,
                                                 MLP, TabPFN, TabICL; RNN e GRU com um campo por passo (ordem real
                                                 e embaralhada)
               bytes alinhados (A39, A43)        Random Forest e XGBoost (ALINHADO, SO_PE), Random Forest com campos
                                                 e alinhado, RNN e GRU (ALINHADO, SO_PE)
               CNN (A46)                         CNN 1D e 2D sobre bytes crus, alinhados e com posições embaralhadas;
                                                 GRU e Random Forest com posições embaralhadas
               hiperparâmetros: os das análises de origem; nada é reajustado
  referências  das previsões já salvas, nas mesmas rodadas: Random Forest, GRU, RNN, LSTM, regressão logística,
               Random Forest com campos (campos_decodificados) e XGBoost, HGB, kNN, TabPFN e TabICL com bytes
               (modelos_classicos)
  hipóteses    cinco blocos de comparações (BLOCKS); em cada um, acurácia balanceada e AUC, com t pareado corrigido
               (Nadeau e Bengio, razão 0,20/0,60) e Holm sobre o bloco e a métrica
    B1  campos x Random Forest com campos      a vantagem do Random Forest vale entre algoritmos?
    B2  campos x bytes, mesmo algoritmo        a vantagem dos campos vale entre algoritmos com famílias novas?
    B3  ordem dos campos nas redes             a ordem real importa para famílias novas (A44 só viu 2024 e conjuntos fixos)?
    B4  alinhado x bytes crus                  o alinhamento ajuda as árvores mais do que as redes também aqui?
    B5  CNN 1D x 2D, alinhado, permutação      os três testes da A46 com famílias novas
  previsão     (a) campos acima dos bytes nos algoritmos; (b) ordem real sem diferença; (c) alinhamento ajuda as
               árvores mais que as redes; (d) permutação derruba as redes e não o Random Forest. Se alguma falhar, é
               informação nova, e vai para o texto.

Uso (a partir de experimento/, ambiente torch):
    python analises/familias_restantes.py            # roda o que falta e resume
    python analises/familias_restantes.py --teste    # 1 repetição, 1 parte, 1 época; só confere o código
    python analises/familias_restantes.py --resumo   # só resume
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import RandomForestClassifier

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises import treino_ampliado_faltantes as a45  # noqa: E402
from analises.alinhamento_pe import align  # noqa: E402
from analises.cnn_formato import fit_cnn  # noqa: E402
from analises.divisao_por_familia import N_FOLDS, SEEDS, assign_folds, load_families  # noqa: E402
from analises.modelos_classicos import fit_predict_foundation  # noqa: E402
from analises.recorrentes_alinhadas import fit_predict as fit_aligned_network  # noqa: E402
from analises.teste_estatistico import ALPHA, corrected_paired_test, holm  # noqa: E402
from analises.testes_externos import ORIGIN_FIELDS, decode_fields_padded  # noqa: E402
from analises.treino_ampliado_resumo import metrics  # noqa: E402
from analises.vieses_redes import DATA_PATH, TRAIN_CONFIG  # noqa: E402
from src.dataset import load_csv_dataset  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "familias_restantes"
TEST_TRAIN_RATIO = 0.20 / 0.60

# Modelos novos da A47 (nome -> (tipo, representação, argumento)); os da A45 reaproveitam o código dela.
EXTRA = {
    "XGB_CAMPOS_SO": ("xgb", "CAMPOS_SO", None), "HGB_CAMPOS_SO": ("hgb", "CAMPOS_SO", None),
    "LOGREG_CAMPOS_SO": ("logreg", "CAMPOS_SO", None), "KNN_CAMPOS_SO": ("knn", "CAMPOS_SO", None),
    "TABPFN_CAMPOS": ("tab", "CAMPOS", "TABPFN"), "TABICL_CAMPOS": ("tab", "CAMPOS", "TABICL"),
    "TABPFN_CAMPOS_SO": ("tab", "CAMPOS_SO", "TABPFN"), "TABICL_CAMPOS_SO": ("tab", "CAMPOS_SO", "TABICL"),
    "CNN2D_BYTES": ("cnn", "BYTES", "2d"), "CNN1D_BYTES": ("cnn", "BYTES", "1d"),
    "CNN2D_ALINHADO": ("cnn", "ALINHADO", "2d"), "CNN1D_ALINHADO": ("cnn", "ALINHADO", "1d"),
    "CNN2D_PERM": ("cnn", "PERM", "2d"), "CNN1D_PERM": ("cnn", "PERM", "1d"),
    "GRU_PERM": ("net_bytes", "PERM", "gru"), "RF_PERM": ("rf500", "PERM", None),
}
A45_MODELS = [n for n in a45.MODELS if not n.endswith("_BYTES")]
a45.MODELS.update(EXTRA)  # fit_one da A45 despacha pelos tipos que ela conhece
ALL_MODELS = A45_MODELS + list(EXTRA)


def output_names(model):
    return [model.replace("KNN", "KNN1"), model.replace("KNN", "KNN5")] if model.startswith("KNN_") else [model]


# Comparações fixadas antes de rodar: (a, b), com a - b.
BLOCKS = {
    "B1 campos x Random Forest com campos": [
        (m, "CAMPOS") for m in ["XGB_CAMPOS", "HGB_CAMPOS", "LOGREG_CAMPOS", "KNN1_CAMPOS", "KNN5_CAMPOS", "MLP_CAMPOS",
                                "TABPFN_CAMPOS", "TABICL_CAMPOS", "GRU_SEQ_CAMPOS", "RNN_SEQ_CAMPOS"]],
    "B2 campos x bytes, mesmo algoritmo": [
        ("XGB_CAMPOS", "XGBOOST"), ("HGB_CAMPOS", "HIST_GB"), ("LOGREG_CAMPOS", "LOGREG"), ("KNN1_CAMPOS", "KNN_1"),
        ("KNN5_CAMPOS", "KNN_5"), ("TABPFN_CAMPOS", "TABPFN"), ("TABICL_CAMPOS", "TABICL"),
        ("GRU_SEQ_CAMPOS", "GRU"), ("RNN_SEQ_CAMPOS", "RNN")],
    "B3 ordem dos campos nas redes": [
        ("GRU_SEQ_CAMPOS", "GRU_SEQ_EMBARALHADO"), ("RNN_SEQ_CAMPOS", "RNN_SEQ_EMBARALHADO"),
        ("GRU_SEQ_CAMPOS", "MLP_CAMPOS")],
    "B4 alinhado x bytes crus": [
        ("RF_ALINHADO", "RANDOM_FOREST"), ("RF_SO_PE", "RANDOM_FOREST"), ("XGB_ALINHADO", "XGBOOST"),
        ("XGB_SO_PE", "XGBOOST"), ("GRU_ALINHADO", "GRU"), ("GRU_SO_PE", "GRU"), ("RNN_ALINHADO", "RNN"),
        ("RNN_SO_PE", "RNN"), ("RF_ALINHADO", "CAMPOS"), ("RF_CAMPOS_ALINHADO", "CAMPOS")],
    "B5 CNN 1D x 2D, alinhado e permutação": [
        ("CNN1D_BYTES", "CNN2D_BYTES"), ("CNN1D_BYTES", "GRU"), ("CNN2D_ALINHADO", "CNN2D_BYTES"),
        ("CNN1D_ALINHADO", "CNN1D_BYTES"), ("CNN2D_PERM", "CNN2D_BYTES"), ("CNN1D_PERM", "CNN1D_BYTES"),
        ("GRU_PERM", "GRU"), ("RF_PERM", "RANDOM_FOREST")],
}


def fit_model(name, matrices, labels, train, val, seed, device, train_config):
    """Probabilidades (todas as amostras) de um modelo; devolve dict saída -> vetor."""
    kind, representation, argument = a45.MODELS[name]
    x = matrices[representation]
    if kind == "tab":
        return {name: fit_predict_foundation(x[train].astype(np.float32), labels[train], x.astype(np.float32), seed,
                                             argument)[argument]}
    if kind == "cnn":
        x8 = x.astype(np.uint8)
        return {name: fit_cnn(argument, x8[train], labels[train], x8[val], labels[val], x8, seed, device, train_config)}
    if kind == "rf500":
        forest = RandomForestClassifier(n_estimators=500, random_state=seed, n_jobs=8).fit(x[train], labels[train])
        return {name: forest.predict_proba(x)[:, 1]}
    if kind == "net_bytes" and representation == "PERM":
        x8 = x.astype(np.uint8)
        return {name: fit_aligned_network(argument, x8[train], labels[train], x8[val], labels[val], x8, seed, device,
                                          train_config)}
    return a45.fit_one(name, matrices, labels, train, val, seed, device, train_config)


def run(args):
    device = torch.device("cuda" if torch.cuda.is_available() and not args.teste else "cpu")
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    families = load_families(features, labels)
    columns = decode_fields_padded(features[:1]).columns
    fields = decode_fields_padded(features).to_numpy()
    keep = np.flatnonzero(~np.array([c in ORIGIN_FIELDS for c in columns]))
    aligned, only_pe = align(features)
    train_config = dict(TRAIN_CONFIG, epochs=1) if args.teste else TRAIN_CONFIG
    partial = OUTPUT_DIR / ("parciais_teste" if args.teste else "parciais")
    partial.mkdir(parents=True, exist_ok=True)
    print(f"dispositivo: {device}; {len(ALL_MODELS)} modelos x 25 rodadas", flush=True)

    for seed in (SEEDS[:1] if args.teste else SEEDS):
        folds = assign_folds(labels, families, seed)["familia"]
        permutation = np.random.default_rng(seed).permutation(features.shape[1])
        matrices = {"BYTES": features, "CAMPOS": fields, "CAMPOS_SO": fields[:, keep], "ALINHADO": aligned,
                    "SO_PE": only_pe, "CAMPOS_ALINHADO": np.hstack([fields, aligned]),
                    "PERM": features[:, permutation]}
        for k in (range(1) if args.teste else range(N_FOLDS)):
            path = partial / f"{seed}_{k}.npz"
            if path.exists():
                continue
            te = np.flatnonzero(folds == k)
            va = np.flatnonzero(folds == (k + 1) % N_FOLDS)
            tr = np.flatnonzero((folds != k) & (folds != (k + 1) % N_FOLDS))
            assert not (set(families[tr]) & set(families[te])) - {0}, "família do teste no treino"
            out, start = {"te": te}, time.perf_counter()
            for name in ALL_MODELS:
                t0 = time.perf_counter()
                for key, p in fit_model(name, matrices, labels, tr, va, seed, device, train_config).items():
                    assert np.isfinite(p).all(), f"previsões inválidas em {key}"
                    out[key] = np.asarray(p, dtype=np.float32)[te]
                print(f"  {seed}-{k} {name}: {time.perf_counter() - t0:.0f} s", flush=True)
                if device.type == "cuda":
                    torch.cuda.empty_cache()
            np.savez_compressed(path, **out)
            print(f"rodada {seed}-{k}: {time.perf_counter() - start:.0f} s", flush=True)
    if args.teste:
        loaded = np.load(partial / f"{SEEDS[0]}_0.npz")
        print({m: loaded[m].shape for m in loaded.files})


def reference_scores():
    """Rodadas de A5 (campos_decodificados) e de A33 (modelos_classicos), no formato (round, model, métricas)."""
    rows = []
    d = pd.read_csv(RESULTS / "campos_decodificados" / "metricas_por_rodada.csv", dtype={"round": str})
    rows.append(d[d.protocol == "familia"][["round", "model", "balanced_accuracy", "auc"]])
    for f in sorted((RESULTS / "modelos_classicos" / "parciais").glob("familias_*.csv")):
        c = pd.read_csv(f)
        rows.append(pd.DataFrame({"round": c.seed.astype(str) + "-" + c.fold.astype(str), "model": c.model,
                                  "balanced_accuracy": c.balanced_accuracy, "auc": c.auc}))
    return pd.concat(rows, ignore_index=True)


def summarize():
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    rows = []
    for f in sorted((OUTPUT_DIR / "parciais").glob("*.npz")):
        seed, k = f.stem.split("_")
        data = np.load(f)
        y = labels[data["te"]]
        rows += [{"round": f"{seed}-{k}", "model": m, **{c: v for c, v in metrics(y, data[m]).items()
                                                         if c in ("balanced_accuracy", "auc")}}
                 for m in data.files if m != "te"]
    scores = pd.concat([pd.DataFrame(rows), reference_scores()], ignore_index=True)
    scores = scores.drop_duplicates(["round", "model"], keep="first")
    n_rounds = scores.groupby("model")["round"].nunique()
    tests = []
    for block, pairs in BLOCKS.items():
        for metric in ("balanced_accuracy", "auc"):
            table = scores.pivot(index="round", columns="model", values=metric)
            part = []
            for a, b in pairs:
                if a not in table or b not in table:
                    print(f"faltam modelos para {a} - {b}")
                    continue
                pair = table[[a, b]].dropna()
                result = corrected_paired_test(pair[a] - pair[b], TEST_TRAIN_RATIO)
                result["rounds_a_better"] = result.pop("seeds_a_better")
                part.append({"bloco": block, "metric": metric, "a": a, "b": b, "rounds": len(pair),
                             "mean_a": pair[a].mean(), "mean_b": pair[b].mean(), **result})
            part = pd.DataFrame(part)
            part["p_holm"] = holm(part.p_corrected)
            part["significant"] = part.p_holm < ALPHA
            tests.append(part)
    tests = pd.concat(tests, ignore_index=True)
    summary = scores.groupby("model")[["balanced_accuracy", "auc"]].agg(["mean", "std"])
    summary["rounds"] = n_rounds
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    scores.to_csv(OUTPUT_DIR / "metricas_por_rodada.csv", index=False)
    tests.to_csv(OUTPUT_DIR / "comparacoes.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    with pd.option_context("display.width", 250, "display.max_rows", 300):
        print("\nAcurácia balanceada média por modelo:\n", summary.round(3).sort_values(("balanced_accuracy", "mean")))
        shown = tests[tests.metric == "balanced_accuracy"][["bloco", "a", "b", "rounds", "mean_a", "mean_b",
                                                            "mean_difference", "ci_low", "ci_high", "p_holm"]]
        print("\nComparações (acurácia balanceada):\n", shown.round(4).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teste", action="store_true")
    parser.add_argument("--resumo", action="store_true")
    args = parser.parse_args()
    if not args.resumo:
        run(args)
    if not args.teste:
        summarize()


if __name__ == "__main__":
    main()
