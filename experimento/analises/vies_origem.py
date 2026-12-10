"""Teste do viés de origem dos goodwares (P10). Ver ../DECISOES.md (seção A2).

Pergunta: o bom desempenho dos baselines vem de o modelo ter aprendido
"compilado como um componente do Windows -> goodware"?

Na exploração dos dados (exploracao_dados.ipynb, seção 8.2), cerca de 60% dos goodwares
têm a mesma "marca de fábrica" dos componentes do Windows, que nenhum ransomware tem.
Duas definições dessa marca:
  - estrita: linker 14.13 (a versão usada nos componentes do Windows do dataset);
  - ampla:   linker 14.13 OU data de compilação inválida OU Control Flow Guard ligado.

Usa a mesma leitura, deduplicação (D1), divisão estratificada e seeds do experimento
principal, como analises/atalho_64bits.py (A1).

Testes:
  T0  referência: baselines com todos os dados (deve reproduzir 01_proposta)
  T1  só a marca: um classificador que vê apenas "tem a marca do Windows?"
  T2  modelo treinado com tudo, avaliado contra cada grupo de goodware
  T3  goodwares com a marca removidos do treino e do teste (definição estrita e ampla)
  T4  fonte nova: treina só com goodwares do Windows; testa com os goodwares de outras
      fontes, que o modelo nunca viu (todos eles) + ransomwares do teste

Uso (a partir da pasta experimento/):
    python analises/vies_origem.py
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.atalho_64bits import fit_predict, header_offsets, row, u16, u32  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

DATA_PATH = EXPERIMENT_DIR / "data" / "raw" / "pe_header_dataset" / "Ransomware_headers.csv"
OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "vies_origem"
SEEDS = [42, 43, 44, 45, 46]
MODELS = ["LOGREG", "RANDOM_FOREST"]

GUARD_CF = 0x4000
FIRST_VALID_YEAR, LAST_VALID_YEAR = 1995, 2023


# ---------------------------------------------------------------------------
# A "marca de fábrica" dos componentes do Windows
# ---------------------------------------------------------------------------

def windows_marks(features):
    """Para cada amostra: linker 14.13? data inválida? Control Flow Guard?"""
    rows = []
    for b in features:
        optional = header_offsets(b)["magic"]           # início do cabeçalho opcional
        coff = optional - 20
        linker = (int(b[optional + 2]), int(b[optional + 3]))
        year = datetime.fromtimestamp(u32(b, coff + 4), tz=timezone.utc).year
        rows.append({
            "linker_14_13": linker == (14, 13),
            "data_invalida": not FIRST_VALID_YEAR <= year <= LAST_VALID_YEAR,
            "guard_cf": bool(u16(b, optional + 70) & GUARD_CF),
        })
    marks = pd.DataFrame(rows)
    marks["estrita"] = marks["linker_14_13"]
    marks["ampla"] = marks["linker_14_13"] | marks["data_invalida"] | marks["guard_cf"]
    return marks


# ---------------------------------------------------------------------------
# Testes
# ---------------------------------------------------------------------------

def run(features, labels, marks):
    rows = []
    strict = marks["estrita"].to_numpy()
    broad = marks["ampla"].to_numpy()
    index = np.arange(len(labels)).reshape(-1, 1)

    for seed in SEEDS:
        split = split_dataset(index, labels, random_state=seed)
        tr, te = split.x_train[:, 0], split.x_test[:, 0]
        y_tr, y_te = labels[tr], labels[te]

        # T1: só a marca estrita (uma variável binária).
        clf = LogisticRegression().fit(strict[tr].reshape(-1, 1).astype(float), y_tr)
        p = clf.predict_proba(strict[te].reshape(-1, 1).astype(float))[:, 1]
        rows.append(row("T1_so_marca", "LOGREG_1_VAR", seed, "todos", y_te, p))

        for name in MODELS:
            # T0 + T2: treino com tudo; teste inteiro e por grupo de goodware.
            p = fit_predict(name, seed, features[tr], y_tr, features[te])
            rows.append(row("T0_referencia", name, seed, "todos", y_te, p))
            ransom_te = y_te == 1
            for subset, goodware_mask in (("goodware_windows", strict[te]), ("goodware_outros", ~strict[te])):
                keep = ransom_te | ((y_te == 0) & goodware_mask)
                rows.append(row("T2_por_grupo", name, seed, subset, y_te[keep], p[keep]))

            # T3: remove do treino e do teste os goodwares com a marca.
            for definition, marked in (("estrita", strict), ("ampla", broad)):
                keep_tr = ~((y_tr == 0) & marked[tr])
                keep_te = ~((y_te == 0) & marked[te])
                p = fit_predict(name, seed, features[tr][keep_tr], y_tr[keep_tr], features[te][keep_te])
                rows.append(row(f"T3_sem_windows_{definition}", name, seed, "sem_windows", y_te[keep_te], p))

            # T4: treina com goodwares do Windows; testa com goodwares de outras fontes (nunca vistos).
            train_mask = (y_tr == 1) | strict[tr]
            other_goodware = np.flatnonzero((labels == 0) & ~strict)
            test_idx = np.concatenate([te[y_te == 1], other_goodware])
            p = fit_predict(name, seed, features[tr][train_mask], y_tr[train_mask], features[test_idx])
            rows.append(row("T4_fonte_nova", name, seed, "goodware_outros", labels[test_idx], p))

    return pd.DataFrame(rows)


def main():
    features, labels, report = load_csv_dataset(DATA_PATH, deduplicate=True)
    marks = windows_marks(features)
    classe = pd.Series(np.where(labels == 1, "ransomware", "goodware"), name="classe")

    print(f"Amostras após deduplicação: {report['samples']}")
    composition = pd.DataFrame({
        "total": classe.value_counts(),
        **{col: marks[col].groupby(classe).sum() for col in ["linker_14_13", "data_invalida", "guard_cf", "estrita", "ampla"]},
    })
    print("Amostras com cada marca:")
    print(composition, end="\n\n")

    per_seed = run(features, labels, marks)
    per_seed["specificity"] = per_seed.true_negative / (per_seed.true_negative + per_seed.false_positive)
    summary = (
        per_seed.groupby(["test", "model", "subset"])
        [["n", "n_ransomware", "balanced_accuracy", "recall", "specificity", "f1", "auc"]]
        .agg(["mean", "std"])
        .round(3)
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    composition.to_csv(OUTPUT_DIR / "composicao.csv")
    per_seed.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")

    with pd.option_context("display.width", 220, "display.max_columns", 30):
        print(summary)
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
