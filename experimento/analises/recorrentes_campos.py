"""Uma rede recorrente sobre os campos interpretados acrescenta algo além de uma MLP? (A44). Ver ../DECISOES.md (A44).

Nas A40 e A43, a desvantagem das redes recorrentes sobre bytes vinha em grande parte da entrada: uma MLP sobre os
41 campos alcançou o Random Forest. Falta o teste direto no objeto do trabalho: uma RNN e uma GRU que recebam os
campos, um por passo. Se a recorrência acrescentar algo, a ordem real dos campos deve render mais que uma ordem
aleatória; se não, a sequência é irrelevante para esses dados.

Definido ANTES de rodar:
  entrada      os 41 campos (decode_fields_padded, como na A35 e na A40), transformados por quantis para
               distribuição normal, ajustados só no treino (como na A40)
  modelos      RNN e GRU (FieldSequenceClassifier de src/models.py): um passo por campo, valor * vetor do campo +
               viés do campo (16 dimensões), recorrência de 64 unidades, média dos passos (D4), camada linear.
               Mesmo treino das redes sobre bytes (D5, modelos_robustez.py); nada é ajustado para a nova entrada
  ordens       CAMPOS         ordem em que os campos aparecem em src/pe_fields.py (a do cabeçalho)
               EMBARALHADO    uma permutação aleatória fixa por seed, igual no treino, na validação e no teste
               (como cada campo tem vetor próprio, a identidade do campo não depende da posição; só a sequência)
  referências  MLP_CAMPOS (A40), CAMPOS (Random Forest, A35) e GRU sobre bytes (A21), das previsões já salvas
  divisões     seeds 42 a 61; testes: mesma coleta, 2024, RanDS e MarauderMap + Goodware
  comparações  1 GRU_CAMPOS − GRU_EMBARALHADO       a ordem importa na GRU?
               2 RNN_CAMPOS − RNN_EMBARALHADO       a ordem importa na RNN?
               3 GRU_CAMPOS − MLP_CAMPOS            a recorrência acrescenta algo à MLP?
               4 GRU_CAMPOS − CAMPOS                a GRU alcança o Random Forest com campos?
               5 GRU_CAMPOS − GRU                   a entrada compensa a desvantagem da GRU sobre bytes?
               Holm em cada conjunto. Mesma coleta: t de Nadeau e Bengio; conjuntos fixos: bootstrap em
               dois níveis (A37).
  previsão     a conclusão do texto afirma que a sequência não acrescenta informação: espera-se (1) e (2) perto
               de zero e (3) perto de zero ou negativa. Se (1) ou (3) forem claramente positivas, a conclusão
               precisa mudar.

Uso (a partir de experimento/, ambiente torch):
    python analises/recorrentes_campos.py
    python analises/recorrentes_campos.py --teste   # 1 seed, 1 época, saída em parciais_teste/, só confere o código
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import QuantileTransformer
from torch.utils.data import DataLoader, TensorDataset

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.alinhamento_pe import balanced_accuracy  # noqa: E402
from analises.equivalencia import N_BOOTSTRAP, load_cubes, two_level  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import decode_fields_padded, load_external, test_sets  # noqa: E402
from analises.vieses_redes import BATCH_SIZE, DATA_PATH, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402
from src.evaluate import predict_probabilities  # noqa: E402
from src.models import FieldSequenceClassifier  # noqa: E402
from src.train import train_model  # noqa: E402

PROCESSED_DIR = EXPERIMENT_DIR / "data" / "processed"
RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "recorrentes_campos"
SEEDS = list(range(42, 62))
CELLS = ["rnn", "gru"]
ORDERS = ["CAMPOS", "EMBARALHADO"]
COMPARISONS = [("GRU_CAMPOS", "GRU_EMBARALHADO"), ("RNN_CAMPOS", "RNN_EMBARALHADO"),
               ("GRU_CAMPOS", "MLP_CAMPOS"), ("GRU_CAMPOS", "CAMPOS"), ("GRU_CAMPOS", "GRU")]


def loader(x, y, shuffle, seed):
    data = TensorDataset(torch.as_tensor(x, dtype=torch.float32), torch.as_tensor(y, dtype=torch.float32))
    generator = torch.Generator().manual_seed(seed)
    return DataLoader(data, batch_size=BATCH_SIZE if shuffle else 1024, shuffle=shuffle, generator=generator)


def fit_predict(cell, x_train, y_train, x_val, y_val, x_eval, seed, device, train_config):
    set_seed(seed)
    model = FieldSequenceClassifier(cell=cell, n_fields=x_train.shape[1])
    train_model(model, loader(x_train, y_train, True, seed), loader(x_val, y_val, False, seed),
                device=device, verbose=False, **train_config)
    return predict_probabilities(model, loader(x_eval, np.zeros(len(x_eval)), False, seed), device)[1]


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
    _, info = load_external()
    fields = decode_fields_padded(features).to_numpy()
    evaluation = np.concatenate([decode_fields_padded(x24).to_numpy(), np.load(PROCESSED_DIR / "externos_campos.npy")])
    n_fields = fields.shape[1]
    assert not np.isnan(fields).any() and not np.isnan(evaluation).any()
    index = np.arange(len(labels)).reshape(-1, 1)

    for seed in seeds:
        path = partial / f"{seed}.npz"
        if path.exists():
            continue
        start = time.perf_counter()
        split = split_dataset(index, labels, random_state=seed)
        tr, va, te = (s[:, 0] for s in (split.x_train, split.x_val, split.x_test))
        # Transformação por quantis ajustada só no treino (como na A40).
        scaler = QuantileTransformer(n_quantiles=min(1000, len(tr)), output_distribution="normal", random_state=seed)
        scaler.fit(fields[tr])
        scaled = scaler.transform(fields)
        x_eval_all = np.concatenate([scaled[te], scaler.transform(evaluation)])
        permutation = np.random.default_rng(seed).permutation(n_fields)
        out = {}
        for order in ORDERS:
            columns = np.arange(n_fields) if order == "CAMPOS" else permutation
            for cell in CELLS:
                out[f"{cell.upper()}_{order}"] = fit_predict(
                    cell, scaled[tr][:, columns], labels[tr], scaled[va][:, columns], labels[va],
                    x_eval_all[:, columns], seed, device, train_config).astype(np.float32)
        np.savez_compressed(path, **out)
        print(f"seed {seed}: {time.perf_counter() - start:.0f} s", flush=True)
    if args.teste:
        loaded = np.load(partial / f"{seeds[0]}.npz")
        print({m: loaded[m].shape for m in loaded.files})
        return

    loaded = [np.load(partial / f"{s}.npz") for s in SEEDS]
    cubes = {m: np.stack([l[m] for l in loaded]) for m in loaded[0].files}
    cubes["MLP_CAMPOS"] = np.stack([np.load(RESULTS / "mlp_campos" / "parciais" / f"{s}.npz")["MLP_CAMPOS"]
                                    for s in SEEDS])
    cubes["CAMPOS"] = np.stack([np.load(RESULTS / "algoritmos_campos" / "parciais" / f"classicos_{s}.npz")["CAMPOS"]
                                for s in SEEDS])
    cubes["GRU"] = load_cubes(labels, len(y24))["GRU"]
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
