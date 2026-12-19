"""Alinhar os bytes protege contra a adulteração do cabeçalho? E a MLP? (A54). Ver ../DECISOES.md (A54).

O ataque da A18 foi testado em RNN, GRU, Random Forest (bytes e campos), XGBoost (bytes e campos) e HistGradientBoosting
(A18 e A34). Nenhum modelo com bytes alinhados e nenhuma MLP foram atacados.

Feita em 17/12/2026, DEPOIS de conhecidos A18, A34, A39, A40 e A43: é uma extensão para o site e não está na monografia.

Definido ANTES de rodar:
  ataque        o da A18, sem mudança: os mesmos grupos, doadores e sorteios (mesmo gerador por seed), sobre os 1.024 bytes
                crus; a representação (alinhar, interpretar campos) vem depois, como faria um detector. Só em memória:
                nenhum executável é gravado ou executado
  modelos       RF_ALINHADO e XGB_ALINHADO (A39), RNN_ALINHADO e GRU_ALINHADO (A43), MLP_CAMPOS (A40), MLP_BYTES e
                MLP_ALINHADO (A51), com as receitas de origem; seeds 42 a 61
  alvos         ransomwares do teste interno e do conjunto de 2024
  comparações   ransomwares detectados (limiar 0,5) depois do melhor de 20 doadores, no teste interno: ALINHADO - BYTES em
                Random Forest, XGBoost, RNN, GRU e MLP, e MLP campos - MLP BYTES. t de Nadeau e Bengio (0,15/0,70), Holm
                sobre as 6. Os BYTES já atacados são os de A18 e A34. O resto, inclusive 2024 e a evasão, é descritivo
  previsão      (a) nas árvores o alinhamento aumenta a detecção sob ataque, porque elas passam a usar mais o cabeçalho PE,
                que tem menos bytes editáveis que o stub; (b) nas recorrentes muda pouco, e a GRU continua a mais frágil;
                (c) a MLP com campos detecta mais sob ataque que a MLP com bytes; (d) todos perdem detecção
  conferência   sem ataque, as probabilidades têm de repetir as já salvas (A39, A40, A43 e A51)

Mudança feita depois da primeira tentativa, que parou na conferência da seed 42 antes de qualquer ataque: a RNN e a GRU não se
repetem número a número entre execuções, nem na CPU (a da A43) nem na GPU. A conferência exata vale para os outros cinco
modelos; nas duas redes, compara-se a acurácia balanceada no teste interno, seed a seed e na média. Elas são treinadas na CPU,
como na A43. Modelos, ataque, comparações e previsões não mudaram.

Uso (a partir de experimento/, ambiente torch, depois da A51):
    python analises/adulteracao_restantes.py            # roda o que falta e resume
    python analises/adulteracao_restantes.py --teste    # 1 seed, 1 época e 2 doadores, em parciais_teste/; só confere o código
    python analises/adulteracao_restantes.py --resumo   # só resume
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import RandomForestClassifier
from torch.utils.data import DataLoader, TensorDataset
from xgboost import XGBClassifier

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.adulteracao_cabecalho import GROUPS, N_DONORS, score, tamper  # noqa: E402
from analises.alinhamento_pe import align, balanced_accuracy  # noqa: E402
from analises.mlp_campos import tune  # noqa: E402
from analises.modelos_robustez import save_partial  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import decode_fields_padded  # noqa: E402
from analises.vieses_redes import BATCH_SIZE, DATA_PATH, MODEL_CONFIG, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.dataset import DatasetSplit, load_csv_dataset, make_dataloaders, split_dataset, to_model_tensor  # noqa: E402
from src.evaluate import predict_probabilities  # noqa: E402
from src.models import build_model  # noqa: E402
from src.train import train_model  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "adulteracao_restantes"
SEEDS = list(range(42, 62))
MODELS = ["RF_ALINHADO", "XGB_ALINHADO", "RNN_ALINHADO", "GRU_ALINHADO", "MLP_CAMPOS", "MLP_BYTES", "MLP_ALINHADO"]
NETWORKS = ["RNN_ALINHADO", "GRU_ALINHADO"]
SAVED = {"RF_ALINHADO": "alinhamento_pe", "XGB_ALINHADO": "alinhamento_pe", "RNN_ALINHADO": "recorrentes_alinhadas",
         "GRU_ALINHADO": "recorrentes_alinhadas", "MLP_CAMPOS": "mlp_campos", "MLP_BYTES": "alinhamento_restantes",
         "MLP_ALINHADO": "alinhamento_restantes"}
COMPARISONS = [("RF_ALINHADO", "RANDOM_FOREST"), ("XGB_ALINHADO", "XGBOOST"), ("RNN_ALINHADO", "RNN"),
               ("GRU_ALINHADO", "GRU"), ("MLP_ALINHADO", "MLP_BYTES"), ("MLP_CAMPOS", "MLP_BYTES")]


def aligned(x):
    return align(x)[0]


def fields(x):
    return decode_fields_padded(x).to_numpy()


def fit_models(seed, split, device, train_config):
    """{modelo: função que recebe os 1.024 bytes e devolve a probabilidade de ransomware}."""
    xt, yt, xv, yv = split.x_train, split.y_train, split.x_val, split.y_val
    predictors = {}

    def add(name, model, represent):
        predictors[name] = lambda x: model.predict_proba(represent(x))[:, 1]

    add("RF_ALINHADO", RandomForestClassifier(n_estimators=500, random_state=seed, n_jobs=-1).fit(aligned(xt), yt), aligned)
    add("XGB_ALINHADO", XGBClassifier(random_state=seed, n_jobs=-1, tree_method="hist").fit(aligned(xt), yt), aligned)
    for name, represent in [("MLP_CAMPOS", fields), ("MLP_BYTES", lambda x: x.astype(float)),
                            ("MLP_ALINHADO", lambda x: aligned(x).astype(float))]:
        add(name, tune(represent(xt), yt, represent(xv), yv, seed)[0], represent)

    representation = MODEL_CONFIG["representation"]
    at, av = aligned(xt).astype(np.uint8), aligned(xv).astype(np.uint8)
    for name in ("rnn", "gru"):  # receita de recorrentes_alinhadas.fit_predict, guardando a rede
        loaders = make_dataloaders(DatasetSplit(at, yt, av, yv, av, yv), BATCH_SIZE, representation, at.shape[1], seed)
        set_seed(seed)
        net = build_model(name, **MODEL_CONFIG)
        train_model(net, loaders[0], loaders[1], device=device, verbose=False, **train_config)

        def predict(x, net=net):
            data = TensorDataset(to_model_tensor(aligned(x).astype(np.uint8), representation, at.shape[1]), torch.zeros(len(x)))
            return predict_probabilities(net, DataLoader(data, batch_size=1024), device)[1]

        predictors[f"{name.upper()}_ALINHADO"] = predict
    assert set(predictors) == set(MODELS)
    return predictors


def check(seed, predictors, x_test, y_test):
    """Uma linha por modelo: diferença para as probabilidades salvas no teste interno e as duas acurácias balanceadas."""
    rows = []
    for m, folder in SAVED.items():
        saved = np.load(RESULTS / folder / "parciais" / f"{seed}.npz")[m][:len(x_test)]
        p = predictors[m](x_test)
        gap = float(np.abs(saved - p).max())
        assert gap < 1e-4 or m in NETWORKS, f"{m}, seed {seed}: não repete as previsões salvas ({gap:.1e})"
        rows.append({"seed": seed, "model": m, "max_gap": gap, "ba_salva": balanced_accuracy(y_test, saved),
                     "ba_nova": balanced_accuracy(y_test, p)})
    return pd.DataFrame(rows)


def attack_seed(seed, features, labels, x24, y24, device, test):
    """O ataque de adulteracao_cabecalho.run_seed, com os mesmos doadores."""
    split = split_dataset(features, labels, random_state=seed)
    predictors = fit_models(seed, split, device, dict(TRAIN_CONFIG, epochs=1) if test else TRAIN_CONFIG)
    gaps = None if test else check(seed, predictors, split.x_test, split.y_test)
    donors = split.x_train[split.y_train == 0]
    targets = {"interno": split.x_test[split.y_test == 1], "externo": x24[y24 == 1]}
    rng = np.random.default_rng(seed)  # a mesma sequência de sorteios de A18
    frames = []
    for set_name, x in targets.items():
        clean = {m: predictors[m](x) for m in MODELS}

        def add(group, attack, probabilities):
            for m, p in probabilities.items():
                frames.append(pd.DataFrame({"seed": seed, "set": set_name, "model": m, "group": group, "attack": attack,
                                            "sample": np.arange(len(x)), "clean": clean[m], "probability": p}))

        add("nenhum", "nenhum", clean)
        for group in GROUPS + ["tudo"]:
            groups = GROUPS if group == "tudo" else [group]
            zeroed = np.stack([tamper(row, groups) for row in x])
            add(group, "zerar", {m: predictors[m](zeroed) for m in MODELS})
            chosen = donors[rng.integers(0, len(donors), len(x))]
            copied = np.stack([tamper(row, groups, d) for row, d in zip(x, chosen)])
            add(group, "copiar", {m: predictors[m](copied) for m in MODELS})
        best = {m: np.ones(len(x)) for m in MODELS}
        for _ in range(2 if test else N_DONORS):
            chosen = donors[rng.integers(0, len(donors), len(x))]
            copied = np.stack([tamper(row, GROUPS, d) for row, d in zip(x, chosen)])
            for m in MODELS:
                best[m] = np.minimum(best[m], predictors[m](copied))
        add("tudo", "melhor_de_20", best)
    return pd.concat(frames, ignore_index=True), gaps


def summarize():
    predictions = pd.concat([pd.read_csv(OUTPUT_DIR / "parciais" / f"{s}.csv") for s in SEEDS], ignore_index=True)
    keys = ["set", "model", "group", "attack", "seed"]
    per_seed = pd.DataFrame([{**dict(zip(keys, k)), **score(g)} for k, g in predictions.groupby(keys)])
    old = pd.read_csv(RESULTS / "boosting_robustez" / "adulteracao_por_seed.csv")  # A18 e A34
    table = pd.concat([old, per_seed], ignore_index=True)
    assert (table.groupby(["set", "model", "group", "attack"]).seed.nunique() == 20).all()
    summary = (table[table.group.isin(["nenhum", "tudo"])].groupby(["set", "attack", "model"])[["recall", "evasion"]]
               .agg(["mean", "std"]))
    tests = []
    for set_name in ("interno", "externo"):
        worst = table[(table.set == set_name) & (table.attack == "melhor_de_20")].pivot(index="seed", columns="model", values="recall")
        for a, b in COMPARISONS:
            d = (worst[a] - worst[b]).to_numpy()
            row = {"conjunto": set_name, "a": a, "b": b, "diferenca": d.mean(), "a_melhor": int((d > 0).sum())}
            if set_name == "interno":
                t = corrected_paired_test(d, 0.15 / 0.70)
                row |= {"ic95_low": t["ci_low"], "ic95_high": t["ci_high"], "p": t["p_corrected"]}
            tests.append(row)
    tests = pd.DataFrame(tests)
    mask = tests.conjunto == "interno"
    tests.loc[mask, "p_holm"] = holm(tests.loc[mask, "p"])

    per_seed.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    tests.to_csv(OUTPUT_DIR / "comparacoes.csv", index=False)
    checks = pd.concat([pd.read_csv(OUTPUT_DIR / "parciais" / f"conferencia_{s}.csv") for s in SEEDS])
    checks.to_csv(OUTPUT_DIR / "conferencia.csv", index=False)
    with pd.option_context("display.width", 220, "display.max_rows", 200):
        print("\nConferência com as previsões salvas:\n",
              checks.groupby("model").agg({"max_gap": "max", "ba_salva": "mean", "ba_nova": "mean"}).round(4))
        print("\nRansomwares detectados:\n", summary.recall["mean"].unstack("attack").round(3))
        print("\nEvasão:\n", summary.evasion["mean"].unstack("attack").round(3))
        groups = per_seed[(per_seed.set == "interno") & (per_seed.attack == "copiar")]
        print("\nInterno, copiar cada grupo:\n", groups.groupby(["model", "group"]).recall.mean().unstack().round(3))
        print("\nComparações, melhor de 20:\n", tests.round(4).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teste", action="store_true")
    parser.add_argument("--resumo", action="store_true")
    args = parser.parse_args()
    if not args.resumo:
        device = torch.device("cpu")
        features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
        x24, y24, _ = load_2024(features)
        partial = OUTPUT_DIR / ("parciais_teste" if args.teste else "parciais")
        partial.mkdir(parents=True, exist_ok=True)
        for seed in SEEDS[:1] if args.teste else SEEDS:
            path = partial / f"{seed}.csv"
            if path.exists():
                continue
            start = time.perf_counter()
            frame, gaps = attack_seed(seed, features, labels, x24, y24, device, args.teste)
            if gaps is not None:
                save_partial(gaps, partial / f"conferencia_{seed}.csv")
            save_partial(frame, path)
            print(f"seed {seed}: {time.perf_counter() - start:.0f} s", flush=True)
    if not args.teste:
        summarize()


if __name__ == "__main__":
    main()
