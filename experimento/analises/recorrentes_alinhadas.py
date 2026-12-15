"""As redes recorrentes também ganham com os bytes alinhados pela assinatura PE? (A43). Ver ../DECISOES.md (A43).

Na A39, alinhar os bytes pela assinatura PE melhorou o Random Forest e o XGBoost em 2 a 3 pontos na mesma
coleta e em 13 a 18 no RanDS. As redes recorrentes são o objeto do trabalho: se elas também ganharem, a
fraqueza das redes sobre bytes vinha em boa parte do desalinhamento; se não, a explicação da A39 vale só para
árvores, que tratam cada coluna como uma variável separada.

Definido ANTES de rodar:
  entradas    ALINHADO  área DOS completada com zeros até 512 bytes + 768 bytes a partir da assinatura PE
                        (1.280 bytes, 80 passos de 16 bytes)
              SO_PE     só os 768 bytes a partir da assinatura PE (48 passos)
              (as mesmas da A39, pela função align de alinhamento_pe.py)
  modelos     RNN e GRU com a configuração proposta (embedding, blocos de 16 bytes, média dos passos, D2 a D5),
              mesmo treino de modelos_robustez.py; nada é reajustado para o novo tamanho
  referências RNN e GRU sobre os bytes brutos, treinadas na mesma rodada e no mesmo dispositivo (BYTES), e
              Random Forest com campos (A34). As previsões salvas da A21, treinadas na GPU, servem só de
              conferência descritiva.
  dispositivo CPU (--cpu) ou GPU; os números podem diferir um pouco entre os dois (como na A23)
  divisões    seeds 42 a 61; testes: mesma coleta, 2024, RanDS e MarauderMap + Goodware
  comparações GRU e RNN: ALINHADO − BYTES e SO_PE − BYTES; GRU ALINHADO − RF CAMPOS: 5 comparações, Holm em
              cada conjunto. Mesma coleta: t de Nadeau e Bengio; conjuntos fixos: bootstrap em dois níveis (A37).
  previsão    se o desalinhamento explica a fraqueza das redes, ALINHADO > BYTES fora da coleta.

Uso (a partir de experimento/):
    python analises/recorrentes_alinhadas.py --cpu
    python analises/recorrentes_alinhadas.py --teste   # 1 seed, 1 época, saída em parciais_teste/, só confere o código
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader, TensorDataset

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.alinhamento_pe import align, balanced_accuracy  # noqa: E402
from analises.equivalencia import N_BOOTSTRAP, load_cubes, two_level  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import load_external, test_sets  # noqa: E402
from analises.vieses_redes import BATCH_SIZE, DATA_PATH, MODEL_CONFIG, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.dataset import DatasetSplit, load_csv_dataset, make_dataloaders, split_dataset, to_model_tensor  # noqa: E402
from src.evaluate import predict_probabilities  # noqa: E402
from src.models import build_model  # noqa: E402
from src.train import train_model  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "recorrentes_alinhadas"
SEEDS = list(range(42, 62))
COMPARISONS = [("GRU_ALINHADO", "GRU_BYTES"), ("RNN_ALINHADO", "RNN_BYTES"), ("GRU_SO_PE", "GRU_BYTES"),
               ("RNN_SO_PE", "RNN_BYTES"),
               ("GRU_ALINHADO", "RF_CAMPOS")]


def fit_predict(name, x_train, y_train, x_val, y_val, x_eval, seed, device, train_config):
    length = x_train.shape[1]
    loaders = make_dataloaders(DatasetSplit(x_train, y_train, x_val, y_val, x_val, y_val),
                               BATCH_SIZE, MODEL_CONFIG["representation"], length, seed)
    set_seed(seed)
    model = build_model(name, **MODEL_CONFIG)
    train_model(model, loaders[0], loaders[1], device=device, verbose=False, **train_config)
    data = TensorDataset(to_model_tensor(x_eval, MODEL_CONFIG["representation"], length), torch.zeros(len(x_eval)))
    return predict_probabilities(model, DataLoader(data, batch_size=1024), device)[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teste", action="store_true")
    parser.add_argument("--cpu", action="store_true")
    args = parser.parse_args()
    device = torch.device("cuda" if torch.cuda.is_available() and not (args.teste or args.cpu) else "cpu")
    seeds = SEEDS[:1] if args.teste else SEEDS
    train_config = dict(TRAIN_CONFIG, epochs=1) if args.teste else TRAIN_CONFIG
    partial = OUTPUT_DIR / ("parciais_teste" if args.teste else "parciais")
    partial.mkdir(parents=True, exist_ok=True)
    print(f"dispositivo: {device}", flush=True)

    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x24, y24, info24 = load_2024(features)
    x_ext, info = load_external()
    base = dict(zip(["ALINHADO", "SO_PE"], (a.astype(np.uint8) for a in align(features))))
    evaluation = dict(zip(["ALINHADO", "SO_PE"], (a.astype(np.uint8) for a in align(np.concatenate([x24, x_ext])))))
    base["BYTES"], evaluation["BYTES"] = features, np.concatenate([x24, x_ext])
    index = np.arange(len(labels)).reshape(-1, 1)

    for seed in seeds:
        path = partial / f"{seed}.npz"
        if path.exists():
            continue
        start = time.perf_counter()
        split = split_dataset(index, labels, random_state=seed)
        tr, va, te = (s[:, 0] for s in (split.x_train, split.x_val, split.x_test))
        out = {}
        for rep in ["BYTES", "ALINHADO", "SO_PE"]:
            x = base[rep]
            x_eval = np.concatenate([x[te], evaluation[rep]])
            for name in ["rnn", "gru"]:
                out[f"{name.upper()}_{rep}"] = fit_predict(name, x[tr], labels[tr], x[va], labels[va], x_eval,
                                                           seed, device, train_config).astype(np.float32)
        np.savez_compressed(path, **out)
        print(f"seed {seed}: {time.perf_counter() - start:.0f} s", flush=True)
    if args.teste:
        loaded = np.load(partial / f"{seeds[0]}.npz")
        print({m: loaded[m].shape for m in loaded.files})
        return

    loaded = [np.load(partial / f"{s}.npz") for s in SEEDS]
    cubes = {m: np.stack([l[m] for l in loaded]) for m in loaded[0].files}
    saved = load_cubes(labels, len(y24))
    cubes["GRU_A21"], cubes["RNN_A21"] = saved["GRU"], saved["RNN"]
    cubes["RF_CAMPOS"] = np.stack([np.load(RESULTS / "boosting_robustez" / "parciais" / f"previsoes_{s}.npz")["CAMPOS"]
                                   for s in SEEDS])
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
