"""Quantos dados bastam? Curva de aprendizado do treino com o RanDS (A29). Ver ../DECISOES.md.

Definido ANTES de rodar:
  treino     subconjuntos de 1.000, 5.000 e 15.000 arquivos do treino de A24 (original + RanDS), com a
             mesma proporção de cada base e classe; o subconjunto menor está contido no maior. O ponto
             com o treino inteiro (33.922) são os próprios modelos de A24
  validação  a mesma de A24, inteira (só serve para a parada antecipada)
  seeds      42 a 44
  modelos    os SUBSET de A24 e, por último, a Xception, por ser a mais lenta
  testes     outras fontes e conjunto de 2024 (fora do treino); RanDS e original (15% separados)
  métricas   acurácia balanceada (limiar 0,5), recall, especificidade e AUC

Uso (a partir de experimento/, ambiente torch, depois de treino_ampliado.py):
    python analises/curva_aprendizado.py            treina o que falta e monta a tabela
    python analises/curva_aprendizado.py --resumo   só monta a tabela com o que já existe
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch.utils.data import TensorDataset

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.treino_ampliado import (SEEDS, SUBSET, indices, load_pool, partial, plan,  # noqa: E402
                                      train_one)
from analises.treino_ampliado_resumo import metrics  # noqa: E402
from analises.vieses_redes import MODEL_CONFIG  # noqa: E402
from src.dataset import to_model_tensor  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "curva_aprendizado"
SIZES = [1000, 5000, 15000]


def subsample(train, meta, size, seed):
    """`size` amostras do treino, com a proporção de cada (base, classe) mantida e subconjuntos aninhados."""
    rng = np.random.default_rng(seed)
    strata = (meta.source.iloc[train] + "_" + meta.label.iloc[train].astype(str)).to_numpy()
    chosen = []
    for stratum in sorted(set(strata)):
        members = rng.permutation(train[strata == stratum])
        chosen.append(members[:round(size * len(members) / len(train))])
    return rng.permutation(np.concatenate(chosen))


def summarize(meta, runs, labels):
    fixed = {"outras_fontes": np.r_[indices(meta, "maraudermap", 1), indices(meta, "goodware_ds", 0)],
             "2024": indices(meta, "2024", 0, 1)}
    rows = []
    for model in SUBSET + ["XCEPTION"]:
        for size in SIZES + [None]:
            for seed in SEEDS:
                experiment = "ampliado" if size is None else f"curva{size}"
                path = partial(experiment, seed, model)
                if not path.exists():
                    continue
                p = np.load(path)
                run = runs["ampliado", seed]
                n = len(run["train"]) if size is None else len(subsample(run["train"], meta, size, seed))
                tests = {**fixed, "rands": run["tests"]["rands"], "original": run["tests"]["original"]}
                rows += [{"model": model, "treino": n, "seed": seed, "set": name, **metrics(labels[i], p[i])}
                         for name, i in tests.items()]
    table = pd.DataFrame(rows)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    with pd.option_context("display.width", 200):
        for name in ["outras_fontes", "2024", "rands"]:
            print(f"\n== {name}: acurácia balanceada")
            print(table[table.set == name].pivot_table(index="model", columns="treino", values="balanced_accuracy")
                  .round(3))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resumo", action="store_true")
    args = parser.parse_args()
    features, meta, fields, keep = load_pool()
    runs, labels = plan(meta)
    if not args.resumo:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        eval_data = TensorDataset(to_model_tensor(features, MODEL_CONFIG["representation"], 1024),
                                  torch.zeros(len(features)))
        context = (features, labels, fields, keep, eval_data, device)
        for models in (SUBSET, ["XCEPTION"]):
            for size in SIZES:
                for seed in SEEDS:
                    full = runs["ampliado", seed]
                    train = subsample(full["train"], meta, size, seed)
                    assert set(train) <= set(full["train"]) and abs(len(train) - size) <= 5
                    for model in models:
                        train_one(f"curva{size}", seed, {**full, "train": train}, model, *context)
                print(f"== {models[-1]} com {size} concluído", flush=True)
    summarize(meta, runs, labels)
    print("== tudo concluído", flush=True)


if __name__ == "__main__":
    main()
