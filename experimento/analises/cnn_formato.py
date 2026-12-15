"""A vantagem da CNN vem da imagem, da convolução ou do deslocamento dos campos? (A46). Ver ../DECISOES.md (A46).

A discussão do texto levanta duas hipóteses sobre a CNN, ainda sem teste direto: (H1) a vantagem vem de tratar
os bytes como imagem; (H2) vem de as convoluções reconhecerem um padrão onde quer que ele esteja, o que
compensaria o deslocamento dos campos entre arquivos (e_lfanew). Os três testes a seguir olham o formato dos
dados, não o tamanho do modelo.

Definido ANTES de rodar:
  modelos      GridCNN (src/cnn.py), 2D (3 x 3, imagem de 32 colunas) e 1D (9 bytes, sequência): mesmas cores por
               byte, canais, pooling total e número de parâmetros. Receita de treino da CNN pequena (A16):
               Adamax, taxa de 0,001, sem clipping, parada pela validação (D5). GRU: configuração proposta.
  T1 formato   CNN 1D x CNN 2D sobre os 1.024 bytes. H1 prevê CNN 1D < CNN 2D; "o formato dos dados é o que
               importa" (a convolução, não a imagem) prevê CNN 1D ~ CNN 2D.
  T2 alinhado  CNN 2D e CNN 1D sobre os 1.280 bytes alinhados pela assinatura PE (A39: área DOS completada com
               zeros até 512 bytes e 768 bytes a partir da assinatura). H2 prevê que o alinhamento ajude a CNN
               menos do que ajudou o Random Forest (a CNN já compensaria o deslocamento).
  T3 permutação  uma permutação aleatória fixa das 1.024 posições por seed, igual em treino, validação e teste:
               CNN 2D, CNN 1D, GRU e Random Forest. O Random Forest ignora a ordem das colunas (previsão: perda
               ~ 0, só a aleatoriedade das árvores); se a CNN e a GRU dependem da estrutura de posições, elas
               devem perder bem mais que ele.
  referências  Random Forest com bytes e alinhado (A34 e A39) e GRU com bytes (A21), das previsões salvas
  divisões     seeds 42 a 61; testes: mesma coleta, 2024, RanDS e MarauderMap + Goodware
  comparações  12, fixadas abaixo (COMPARISONS), com Holm em cada conjunto; "diferença de diferenças" compara o
               efeito de uma mudança de formato na CNN ou na GRU com o mesmo efeito no Random Forest. Mesma
               coleta: t de Nadeau e Bengio; conjuntos fixos: bootstrap em dois níveis (A37).
  leitura      confirmar a tese de que o que importa é o formato dos dados exige: T1 sem diferença (ou a favor da
               1D), T2 com ganho menor na CNN que no Random Forest, T3 com perda maior na CNN e na GRU que no
               Random Forest. Os três resultados são independentes: qualquer combinação é informativa.

Uso (a partir de experimento/, ambiente torch):
    python analises/cnn_formato.py
    python analises/cnn_formato.py --teste   # 1 seed, 1 época, saída em parciais_teste/, só confere o código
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

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.alinhamento_pe import align, balanced_accuracy  # noqa: E402
from analises.equivalencia import N_BOOTSTRAP, load_cubes, two_level  # noqa: E402
from analises.recorrentes_alinhadas import fit_predict as fit_gru  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import load_external, test_sets  # noqa: E402
from analises.vieses_redes import BATCH_SIZE, DATA_PATH, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.cnn import GridCNN  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402
from src.evaluate import predict_probabilities  # noqa: E402
from src.models import count_parameters  # noqa: E402
from src.train import train_model  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "cnn_formato"
SEEDS = list(range(42, 62))
CNN_OPTIONS = {"optimizer_name": "adamax", "max_grad_norm": 0}
# (nome, [(modelo, coeficiente), ...]): a diferença é a soma dos modelos ponderados pelos coeficientes.
COMPARISONS = [
    ("T1 CNN 1D - CNN 2D", [("CNN1D_BYTES", 1), ("CNN2D_BYTES", -1)]),
    ("T1 CNN 1D - GRU", [("CNN1D_BYTES", 1), ("GRU", -1)]),
    ("T2 ganho do alinhamento, CNN 2D", [("CNN2D_ALINHADO", 1), ("CNN2D_BYTES", -1)]),
    ("T2 ganho do alinhamento, CNN 1D", [("CNN1D_ALINHADO", 1), ("CNN1D_BYTES", -1)]),
    ("T2 ganho CNN 2D - ganho Random Forest",
     [("CNN2D_ALINHADO", 1), ("CNN2D_BYTES", -1), ("RF_ALINHADO", -1), ("RF_BYTES", 1)]),
    ("T2 ganho CNN 1D - ganho Random Forest",
     [("CNN1D_ALINHADO", 1), ("CNN1D_BYTES", -1), ("RF_ALINHADO", -1), ("RF_BYTES", 1)]),
    ("T3 permutação, CNN 2D", [("CNN2D_PERM", 1), ("CNN2D_BYTES", -1)]),
    ("T3 permutação, CNN 1D", [("CNN1D_PERM", 1), ("CNN1D_BYTES", -1)]),
    ("T3 permutação, GRU", [("GRU_PERM", 1), ("GRU", -1)]),
    ("T3 permutação, Random Forest", [("RF_PERM", 1), ("RF_BYTES", -1)]),
    ("T3 perda CNN 2D - perda Random Forest",
     [("CNN2D_PERM", 1), ("CNN2D_BYTES", -1), ("RF_PERM", -1), ("RF_BYTES", 1)]),
    ("T3 perda GRU - perda Random Forest", [("GRU_PERM", 1), ("GRU", -1), ("RF_PERM", -1), ("RF_BYTES", 1)]),
]


def fit_cnn(layout, x_train, y_train, x_val, y_val, x_eval, seed, device, train_config):
    def loader(x, y, shuffle):
        data = TensorDataset(torch.as_tensor(x, dtype=torch.long), torch.as_tensor(y, dtype=torch.float32))
        generator = torch.Generator().manual_seed(seed)
        return DataLoader(data, batch_size=BATCH_SIZE if shuffle else 1024, shuffle=shuffle, generator=generator)

    set_seed(seed)
    model = GridCNN(layout, x_train.shape[1])
    train_model(model, loader(x_train, y_train, True), loader(x_val, y_val, False), device=device, verbose=False,
                **{**train_config, **CNN_OPTIONS})
    return predict_probabilities(model, loader(x_eval, np.zeros(len(x_eval)), False), device)[1]


def combine(terms, values):
    return sum(coefficient * values[model] for model, coefficient in terms)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teste", action="store_true")
    args = parser.parse_args()
    device = torch.device("cuda" if torch.cuda.is_available() and not args.teste else "cpu")
    seeds = SEEDS[:1] if args.teste else SEEDS
    train_config = dict(TRAIN_CONFIG, epochs=1) if args.teste else TRAIN_CONFIG
    partial = OUTPUT_DIR / ("parciais_teste" if args.teste else "parciais")
    partial.mkdir(parents=True, exist_ok=True)
    print(f"dispositivo: {device}", flush=True)
    print("parâmetros:", {layout: count_parameters(GridCNN(layout, 1024)) for layout in ("2d", "1d")}, flush=True)

    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x24, y24, info24 = load_2024(features)
    x_ext, info = load_external()
    raw_eval = np.concatenate([x24, x_ext]).astype(np.uint8)
    raw = features.astype(np.uint8)
    aligned, aligned_eval = align(raw)[0].astype(np.uint8), align(raw_eval)[0].astype(np.uint8)
    index = np.arange(len(labels)).reshape(-1, 1)

    for seed in seeds:
        path = partial / f"{seed}.npz"
        if path.exists():
            continue
        start = time.perf_counter()
        split = split_dataset(index, labels, random_state=seed)
        tr, va, te = (s[:, 0] for s in (split.x_train, split.x_val, split.x_test))
        permutation = np.random.default_rng(seed).permutation(raw.shape[1])
        views = {"BYTES": (raw, raw_eval), "ALINHADO": (aligned, aligned_eval),
                 "PERM": (raw[:, permutation], raw_eval[:, permutation])}
        out = {}
        for rep, (x, evaluation) in views.items():
            x_eval = np.concatenate([x[te], evaluation])
            for layout in ("2d", "1d"):
                if rep == "ALINHADO" and layout == "2d" and x.shape[1] % 32:
                    continue
                out[f"CNN{layout.upper()}_{rep}"] = fit_cnn(layout, x[tr], labels[tr], x[va], labels[va], x_eval,
                                                           seed, device, train_config).astype(np.float32)
            if rep == "PERM":
                out["GRU_PERM"] = fit_gru("gru", x[tr], labels[tr], x[va], labels[va], x_eval, seed, device,
                                          train_config).astype(np.float32)
                forest = RandomForestClassifier(n_estimators=500, random_state=seed, n_jobs=8)
                forest.fit(x[tr], labels[tr])
                out["RF_PERM"] = np.concatenate([forest.predict_proba(x_eval[i:i + 20000])[:, 1]
                                                 for i in range(0, len(x_eval), 20000)]).astype(np.float32)
        np.savez_compressed(path, **out)
        print(f"seed {seed}: {time.perf_counter() - start:.0f} s", flush=True)
    if args.teste:
        loaded = np.load(partial / f"{seeds[0]}.npz")
        print({m: loaded[m].shape for m in loaded.files})
        return

    loaded = [np.load(partial / f"{s}.npz") for s in SEEDS]
    cubes = {m: np.stack([l[m] for l in loaded]) for m in loaded[0].files}
    a39 = [np.load(RESULTS / "alinhamento_pe" / "parciais" / f"{s}.npz") for s in SEEDS]
    a34 = [np.load(RESULTS / "boosting_robustez" / "parciais" / f"previsoes_{s}.npz") for s in SEEDS]
    cubes["RF_ALINHADO"] = np.stack([d["RF_ALINHADO"] for d in a39])
    cubes["RF_BYTES"] = np.stack([d["RANDOM_FOREST"] for d in a34])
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
    for name, terms in COMPARISONS:
        t = corrected_paired_test(combine(terms, wide).to_numpy(), 0.15 / 0.70)
        tests.append({"conjunto": "mesma_coleta", "comparacao": name, "diferenca": t["mean_difference"],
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
        for comparison, terms in COMPARISONS:
            d = combine(terms, two)
            low, high = np.percentile(d, [2.5, 97.5])
            tests.append({"conjunto": name, "comparacao": comparison, "diferenca": combine(terms, observed),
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
