"""O ganho do alinhamento pela assinatura PE vem dos bytes que ele descarta? (A48). Ver ../DECISOES.md (A48).

A entrada ALINHADO da A39 guarda 768 bytes a partir da assinatura PE. Quando e_lfanew é menor que 256, os
bytes da janela original depois de e_lfanew + 768 ficam de fora. Descartar bytes pode, em princípio, melhorar
um modelo (menos ruído), e nesse caso parte do ganho da A39 não viria do alinhamento.

Controle: ZERADO = os 1.024 bytes crus, sem alinhar, com zeros exatamente nas posições que o alinhamento
descarta. Se o descarte explicasse o ganho, ZERADO ficaria acima de BYTES.

  modelos     Random Forest (500 árvores) e XGBoost, parâmetros padrão, como na A39
  divisões    seeds 42 a 61; testes: mesma coleta, 2024, RanDS e MarauderMap + Goodware
  BYTES e ALINHADO   previsões já salvas (A34 e A39); só ZERADO é treinado aqui
  análise     descritiva (médias de 20 divisões), feita depois de conhecidos os resultados da A39

Uso (a partir de experimento/; só CPU, cerca de 1 minuto):
    python analises/alinhamento_descarte.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.alinhamento_pe import PE, RESULTS, SEEDS, THREADS, balanced_accuracy, predict  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

OUTPUT_DIR = RESULTS / "alinhamento_descarte"


def discarded(x):
    """Máscara das posições da janela original que a entrada ALINHADO não guarda (fim da janela)."""
    pe = x[:, 0x3C:0x40].copy().view("<u4")[:, 0].astype(np.int64)
    return np.arange(x.shape[1])[None, :] >= (pe + PE)[:, None]


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    features = np.asarray(features, dtype=np.uint8)
    x24, _, info24 = load_2024(features)
    x_ext, info = load_external()
    evaluation = np.concatenate([x24, x_ext]).astype(np.uint8)
    for name, x in {"original": features, "2024": evaluation[:len(x24)], "externos": evaluation[len(x24):]}.items():
        print(f"{name}: {((x != 0) & discarded(x)).any(axis=1).mean():.1%} dos arquivos perdem algum byte não nulo")

    zeroed = np.where(discarded(features), 0, features).astype(np.float32)
    zeroed_eval = np.where(discarded(evaluation), 0, evaluation).astype(np.float32)
    sets = {"2024": (np.flatnonzero(info24.GR == 1), np.flatnonzero(info24.GR == 0))}
    sets.update({name: (pos + len(x24), neg + len(x24)) for name, (pos, neg) in test_sets(info).items()})
    index = np.arange(len(labels)).reshape(-1, 1)

    rows = []
    for seed in SEEDS:
        split = split_dataset(index, labels, random_state=seed)
        tr, te = split.x_train[:, 0], split.x_test[:, 0]
        x_eval = np.concatenate([zeroed[te], zeroed_eval])
        raw = np.load(RESULTS / "boosting_robustez" / "parciais" / f"previsoes_{seed}.npz")
        aligned = np.load(RESULTS / "alinhamento_pe" / "parciais" / f"{seed}.npz")
        forest = RandomForestClassifier(n_estimators=500, random_state=seed, n_jobs=THREADS)
        xgb = XGBClassifier(random_state=seed, n_jobs=THREADS, tree_method="hist")
        scores = {"RF_BYTES": raw["RANDOM_FOREST"], "XGB_BYTES": raw["XGBOOST"],
                  "RF_ALINHADO": aligned["RF_ALINHADO"], "XGB_ALINHADO": aligned["XGB_ALINHADO"],
                  "RF_ZERADO": predict(forest.fit(zeroed[tr], labels[tr]), x_eval),
                  "XGB_ZERADO": predict(xgb.fit(zeroed[tr], labels[tr]), x_eval)}
        for model, p in scores.items():
            inside, outside = p[:len(te)], p[len(te):]
            row = {"seed": seed, "model": model, "mesma_coleta": balanced_accuracy(labels[te], inside)}
            for name, (pos, neg) in sets.items():
                y = np.r_[np.ones(len(pos)), np.zeros(len(neg))]
                row[name] = balanced_accuracy(y, np.r_[outside[pos], outside[neg]])
            rows.append(row)

    scores = pd.DataFrame(rows)
    summary = scores.groupby("model").mean().drop(columns="seed")
    for family in ("RF", "XGB"):
        for rep in ("ZERADO", "ALINHADO"):
            summary.loc[f"{family}_{rep} - {family}_BYTES (pontos)"] = 100 * (
                summary.loc[f"{family}_{rep}"] - summary.loc[f"{family}_BYTES"])
    scores.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    print(summary.round(4).to_string())
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
