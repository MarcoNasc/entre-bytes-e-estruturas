"""Testes de viés A1 (64 bits) e A2 (origem dos goodwares) com RNN, LSTM e GRU.
Ver ../DECISOES.md (seção A3).

Repete com as redes o que atalho_64bits.py e vies_origem.py fizeram com os baselines:
mesma leitura, deduplicação (D1), divisão e seeds, e a configuração proposta das redes
(a mesma de results/ablacoes/01_proposta).

Cada cenário define que amostras entram no treino. O mesmo filtro vale para a VALIDAÇÃO,
usada no early stopping: se ela mantivesse amostras excluídas do treino, o modelo seria
escolhido com ajuda de dados que o teste supõe desconhecidos.

Cenários de treino e onde cada um é avaliado:
  completo            tudo                              -> teste inteiro (controle), por arquitetura
                                                           e por origem do goodware
  so_32_bits          só executáveis de 32 bits         -> teste de 32 bits
  campos_zerados      campos de arquitetura zerados     -> teste inteiro (também zerado)
  sem_windows_estrita sem goodware com linker 14.13     -> teste sem esses goodwares
  sem_windows_ampla   sem goodware com qualquer marca   -> teste sem esses goodwares
  so_windows          goodware só com linker 14.13      -> ransomware do teste + TODOS os goodwares
                                                           de outras fontes (nunca vistos)

Uso (a partir da pasta experimento/, no ambiente torch):
    python analises/vieses_redes.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.atalho_64bits import is_64_bit, mask_architecture_fields, row  # noqa: E402
from analises.vies_origem import windows_marks  # noqa: E402
from main import set_seed  # noqa: E402
from src.dataset import DatasetSplit, load_csv_dataset, make_dataloaders, split_dataset  # noqa: E402
from src.evaluate import predict_probabilities  # noqa: E402
from src.models import build_model  # noqa: E402
from src.train import train_model  # noqa: E402

DATA_PATH = EXPERIMENT_DIR / "data" / "raw" / "pe_header_dataset" / "Ransomware_headers.csv"
OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "vieses_redes"
SEEDS = [42, 43, 44, 45, 46]
MODELS = ["rnn", "lstm", "gru"]

# Configuração proposta (padrões de main.py; igual a 01_proposta/run_config.json).
MODEL_CONFIG = dict(representation="embedding", embedding_dim=8, chunk_size=16,
                    hidden_size=64, num_layers=1, dropout=0.0, pooling="mean")
TRAIN_CONFIG = dict(epochs=100, learning_rate=0.001, max_grad_norm=1.0, patience=15, weight_decay=0.0)
BATCH_SIZE = 32


def build_scenarios(features, labels, arch64, strict, broad):
    """Para cada cenário: bytes usados, filtro de treino/validação e conjuntos de avaliação.

    Cada avaliação é uma função que recebe os índices do teste e devolve os índices avaliados.
    """
    goodware, ransomware = labels == 0, labels == 1
    masked = mask_architecture_fields(features)
    everything = np.ones(len(labels), dtype=bool)
    other_goodware = np.flatnonzero(goodware & ~strict)

    def keep(mask):
        return lambda test: test[mask[test]]

    return {
        "completo": (features, everything, {
            "todos": keep(everything),
            "32_bits": keep(~arch64),
            "64_bits": keep(arch64),
            "goodware_windows": keep(ransomware | strict),
            "goodware_outros": keep(ransomware | ~strict),
            # Mesmo conjunto de teste de sem_windows_ampla, para comparação direta.
            "goodware_sem_marca_ampla": keep(ransomware | ~broad),
        }),
        "so_32_bits": (features, ~arch64, {"32_bits": keep(~arch64)}),
        "campos_zerados": (masked, everything, {"todos": keep(everything)}),
        "sem_windows_estrita": (features, ransomware | ~strict,
                                {"goodware_outros": keep(ransomware | ~strict)}),
        "sem_windows_ampla": (features, ransomware | ~broad,
                              {"goodware_sem_marca_ampla": keep(ransomware | ~broad)}),
        "so_windows": (features, ransomware | strict, {
            "goodware_outros_todos": lambda test: np.concatenate([test[ransomware[test]], other_goodware]),
        }),
    }


def run(features, labels, arch64, strict, broad, device):
    rows, predictions = [], []
    index = np.arange(len(labels)).reshape(-1, 1)
    scenarios = build_scenarios(features, labels, arch64, strict, broad)

    for seed in SEEDS:
        split = split_dataset(index, labels, random_state=seed)
        tr, va, te = split.x_train[:, 0], split.x_val[:, 0], split.x_test[:, 0]

        for scenario, (data, allowed, evaluations) in scenarios.items():
            tr_s, va_s = tr[allowed[tr]], va[allowed[va]]
            # Todos os índices avaliados precisam estar fora do treino e da validação.
            evaluated = {name: select(te) for name, select in evaluations.items()}
            all_idx = np.unique(np.concatenate(list(evaluated.values())))
            assert not np.intersect1d(all_idx, np.concatenate([tr_s, va_s])).size, "vazamento treino/teste"

            train_loader, val_loader, test_loader = make_dataloaders(
                DatasetSplit(data[tr_s], labels[tr_s], data[va_s], labels[va_s], data[all_idx], labels[all_idx]),
                BATCH_SIZE, MODEL_CONFIG["representation"], 1024, seed,
            )
            for name in MODELS:
                set_seed(seed)  # mesma inicialização em todos os cenários da seed, como em main.py
                model = build_model(name, **MODEL_CONFIG)
                _, best_epoch = train_model(model, train_loader, val_loader, device=device,
                                            verbose=False, **TRAIN_CONFIG)
                _, probabilities = predict_probabilities(model, test_loader, device)
                by_index = np.full(len(labels), np.nan)
                by_index[all_idx] = probabilities

                for subset, idx in evaluated.items():
                    r = row(scenario, name.upper(), seed, subset, labels[idx], by_index[idx])
                    r.update({"best_epoch": best_epoch, "n_train": len(tr_s)})
                    rows.append(r)
                predictions.append(pd.DataFrame({
                    "scenario": scenario, "model": name.upper(), "seed": seed, "sample": all_idx,
                    "label": labels[all_idx], "is_64_bit": arch64[all_idx], "probability": probabilities,
                }))
            last = [r for r in rows if r["seed"] == seed and r["test"] == scenario][-len(evaluations)]
            print(f"seed {seed} | {scenario:<20} | treino {len(tr_s):>4} | "
                  f"GRU acc. bal. {last['balanced_accuracy']:.3f}", flush=True)

    return pd.DataFrame(rows), pd.concat(predictions, ignore_index=True)


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    features, labels, report = load_csv_dataset(DATA_PATH, deduplicate=True)
    marks = windows_marks(features)
    print(f"Amostras após deduplicação: {report['samples']} | dispositivo: {device}")

    per_seed, predictions = run(
        features, labels, is_64_bit(features),
        marks["estrita"].to_numpy(), marks["ampla"].to_numpy(), device,
    )
    per_seed["specificity"] = per_seed.true_negative / (per_seed.true_negative + per_seed.false_positive)
    summary = (
        per_seed.groupby(["test", "subset", "model"], sort=False)
        [["n", "balanced_accuracy", "recall", "specificity", "auc"]].agg(["mean", "std"]).round(3)
    )
    # Poucos ransomwares de 64 bits por seed: soma as matrizes de confusão das cinco.
    subset = per_seed[(per_seed.test == "completo") & (per_seed.subset == "64_bits")]
    pooled = subset.groupby("model", sort=False)[
        ["true_negative", "false_positive", "false_negative", "true_positive"]].sum()
    pooled["recall"] = pooled.true_positive / (pooled.true_positive + pooled.false_negative)
    ransom64 = predictions[(predictions.scenario == "completo") & (predictions.model == "GRU")
                           & predictions.is_64_bit & (predictions.label == 1)]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    per_seed.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    pooled.to_csv(OUTPUT_DIR / "64_bits_somado.csv")
    predictions.to_csv(OUTPUT_DIR / "previsoes.csv", index=False)

    with pd.option_context("display.width", 220, "display.max_columns", 30, "display.max_rows", 200):
        print(summary, end="\n\n")
        print("Ransomware e goodware de 64 bits, matrizes somadas nas 5 seeds (treino completo):")
        print(pooled.round(3))
    print(f"Ransomwares de 64 bits no teste: {len(ransom64)} ocorrências, {ransom64['sample'].nunique()} arquivos distintos")
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
