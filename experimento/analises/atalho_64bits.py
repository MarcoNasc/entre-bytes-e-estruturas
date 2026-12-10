"""Teste do atalho de arquitetura (32 × 64 bits). Ver ../DECISOES.md (seção A1).

Pergunta: o bom desempenho dos baselines vem de o modelo ter aprendido
"programa de 64 bits -> goodware"? No dataset deduplicado, a proporção de
executáveis de 64 bits (PE32+) é muito maior entre goodwares que entre ransomwares.

Usa a mesma leitura, deduplicação (D1), divisão estratificada e seeds do experimento
principal, para que os números sejam comparáveis com results/ablacoes/01_proposta.

Testes:
  T0  referência: baselines com todos os dados (deve reproduzir 01_proposta)
  T1  só a arquitetura: um classificador que vê apenas "é 64 bits?"
  T2  modelo treinado com tudo, avaliado separadamente em 32 e 64 bits
  T3  treino e teste só com executáveis de 32 bits (o atalho deixa de existir)
  T4  campos que declaram a arquitetura zerados (Machine, SizeOfOptionalHeader, Magic)

Uso (a partir da pasta experimento/):
    python analises/atalho_64bits.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from src.baselines import build_baselines  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402
from src.evaluate import compute_metrics  # noqa: E402

DATA_PATH = EXPERIMENT_DIR / "data" / "raw" / "pe_header_dataset" / "Ransomware_headers.csv"
OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "atalho_64bits"
SEEDS = [42, 43, 44, 45, 46]
MODELS = ["LOGREG", "RANDOM_FOREST"]

PE32_MAGIC = 0x10B
PE32_PLUS_MAGIC = 0x20B


# ---------------------------------------------------------------------------
# Leitura dos campos do cabeçalho PE (especificação "PE Format", Microsoft)
# ---------------------------------------------------------------------------

def u16(row, offset):
    return int(row[offset]) | (int(row[offset + 1]) << 8)


def u32(row, offset):
    return int.from_bytes(row[offset:offset + 4].tobytes(), "little")


def header_offsets(row):
    """Posições (no vetor de 1.024 bytes) dos campos que declaram a arquitetura."""
    pe_offset = u32(row, 0x3C)              # e_lfanew: onde começa a assinatura "PE\0\0"
    if pe_offset + 26 > len(row) or row[pe_offset:pe_offset + 4].tobytes() != b"PE\0\0":
        raise ValueError("Assinatura PE não encontrada dentro dos 1.024 bytes.")
    coff = pe_offset + 4                    # cabeçalho COFF (20 bytes)
    optional = coff + 20                    # cabeçalho opcional
    return {
        "machine": coff,                    # 2 bytes: tipo de CPU (0x14c = x86, 0x8664 = x64)
        "size_of_optional_header": coff + 16,  # 2 bytes: 224 (PE32) ou 240 (PE32+)
        "magic": optional,                  # 2 bytes: 0x10b (PE32) ou 0x20b (PE32+)
    }


def is_64_bit(features):
    flags = []
    for row in features:
        magic = u16(row, header_offsets(row)["magic"])
        if magic not in (PE32_MAGIC, PE32_PLUS_MAGIC):
            raise ValueError(f"Valor de Magic inesperado: {magic:#x}")
        flags.append(magic == PE32_PLUS_MAGIC)
    return np.array(flags)


def mask_architecture_fields(features):
    """Zera os 6 bytes que dizem explicitamente a arquitetura (T4)."""
    masked = features.copy()
    for row in masked:
        for offset in header_offsets(row).values():
            row[offset:offset + 2] = 0
    return masked


# ---------------------------------------------------------------------------
# Testes
# ---------------------------------------------------------------------------

def fit_predict(name, seed, x_train, y_train, x_test):
    model = build_baselines(seed)[name]
    model.fit(x_train.astype(float), y_train)
    return model.predict_proba(x_test.astype(float))[:, 1]


def row(test, model, seed, subset, labels, probabilities):
    metrics = compute_metrics(labels, probabilities)
    return {
        "test": test, "model": model, "seed": seed, "subset": subset,
        "n": int(len(labels)), "n_ransomware": int(labels.sum()), **metrics,
    }


def run(features, labels, arch64):
    rows = []
    masked = mask_architecture_fields(features)
    # Coluna extra com a arquitetura, que viaja junto na divisão (mesma divisão para todos os testes).
    indexed = np.column_stack([np.arange(len(labels)), arch64.astype(int)])

    for seed in SEEDS:
        split = split_dataset(indexed, labels, random_state=seed)
        tr, te = split.x_train[:, 0], split.x_test[:, 0]
        y_tr, y_te = labels[tr], labels[te]
        a_tr, a_te = arch64[tr], arch64[te]

        # T1: só a arquitetura (uma única variável binária).
        clf = LogisticRegression().fit(a_tr.reshape(-1, 1).astype(float), y_tr)
        p = clf.predict_proba(a_te.reshape(-1, 1).astype(float))[:, 1]
        rows.append(row("T1_so_arquitetura", "LOGREG_1_VAR", seed, "todos", y_te, p))

        for name in MODELS:
            # T0 + T2: treino com tudo; teste inteiro e por arquitetura.
            p = fit_predict(name, seed, features[tr], y_tr, features[te])
            rows.append(row("T0_referencia", name, seed, "todos", y_te, p))
            for subset, mask in (("32_bits", ~a_te), ("64_bits", a_te)):
                rows.append(row("T2_por_arquitetura", name, seed, subset, y_te[mask], p[mask]))

            # T3: só 32 bits no treino e no teste (mesmas amostras de 32 bits da divisão acima).
            p = fit_predict(name, seed, features[tr][~a_tr], y_tr[~a_tr], features[te][~a_te])
            rows.append(row("T3_so_32_bits", name, seed, "32_bits", y_te[~a_te], p))

            # T4: campos de arquitetura zerados no treino e no teste.
            p = fit_predict(name, seed, masked[tr], y_tr, masked[te])
            rows.append(row("T4_campos_zerados", name, seed, "todos", y_te, p))

    return pd.DataFrame(rows)


def pooled_64_bit(per_seed):
    """Com poucos ransomwares de 64 bits por seed, soma as matrizes de confusão das 5 seeds."""
    subset = per_seed[(per_seed.test == "T2_por_arquitetura") & (per_seed.subset == "64_bits")]
    counts = subset.groupby("model")[["true_negative", "false_positive", "false_negative", "true_positive"]].sum()
    counts["recall_ransomware"] = counts.true_positive / (counts.true_positive + counts.false_negative)
    counts["especificidade_goodware"] = counts.true_negative / (counts.true_negative + counts.false_positive)
    return counts


def main():
    features, labels, report = load_csv_dataset(DATA_PATH, deduplicate=True)
    arch64 = is_64_bit(features)

    print(f"Amostras após deduplicação: {report['samples']}")
    composition = pd.crosstab(
        pd.Series(labels, name="classe").map({0: "goodware", 1: "ransomware"}),
        pd.Series(np.where(arch64, "64 bits", "32 bits"), name="arquitetura"),
        margins=True,
    )
    print(composition, end="\n\n")

    per_seed = run(features, labels, arch64)
    summary = (
        per_seed.groupby(["test", "model", "subset"])
        [["n", "n_ransomware", "balanced_accuracy", "f1", "auc"]]
        .agg(["mean", "std"])
        .round(3)
    )
    pooled = pooled_64_bit(per_seed)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    composition.to_csv(OUTPUT_DIR / "composicao.csv")
    per_seed.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    pooled.to_csv(OUTPUT_DIR / "64_bits_somado.csv")

    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(summary, end="\n\n")
        print("64 bits, matrizes somadas nas 5 seeds:")
        print(pooled.round(3))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
