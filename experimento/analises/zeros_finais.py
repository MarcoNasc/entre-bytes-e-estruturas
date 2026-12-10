"""Os zeros do fim da janela ajudam ou atrapalham? Ver ../DECISOES.md (seção A10).

Boa parte do fim da janela de 1.024 bytes é preenchimento com zeros. O corte fixo não tira só zeros:
de 32% a 50% dos arquivos têm conteúdo depois do byte 704 (conteudo_apos_o_corte.csv). Aqui os modelos recebem só os 704 primeiros bytes
(44 passos de 16) e são comparados com a janela inteira (64 passos).

Definido ANTES de rodar:
  modelos      RNN, LSTM e GRU na configuração proposta; Random Forest e regressão logística
               entram só na tabela descritiva
  pareamento   mesmas seeds (42 a 61), divisões, inicialização e ordem dos lotes de
               teste_externo_2024.py, de onde vêm os resultados com 1.024 bytes
  teste        t pareado corrigido de Nadeau e Bengio no teste INTERNO, com Holm sobre as 6 hipóteses
               (3 redes x acurácia balanceada e AUC)
  externo      o conjunto de 2024 é só descritivo: não serve para escolher o tamanho da janela

A deduplicação continua sendo feita com os 1.024 bytes, para que as amostras sejam as mesmas.

Uso (a partir de experimento/, ambiente torch, depois de teste_externo_2024.py):
    python analises/zeros_finais.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises import teste_externo_2024 as external_test  # noqa: E402
from analises.teste_estatistico import ALPHA, corrected_paired_test, holm  # noqa: E402
from analises.vieses_redes import DATA_PATH, MODEL_CONFIG  # noqa: E402
from src.dataset import load_csv_dataset  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "zeros_finais"
SEQ_BYTES = 704
NETWORKS = ["rnn", "lstm", "gru"]
METRICS = ["balanced_accuracy", "auc"]


def describe_tail(name, features, labels):
    """Quanto conteúdo existe depois do corte, por classe."""
    steps = features.reshape(len(features), -1, MODEL_CONFIG["chunk_size"]).any(axis=2)
    last_step = steps.shape[1] - steps[:, ::-1].argmax(axis=1)  # passos até o último com conteúdo
    rows = []
    for label, class_name in enumerate(["goodware", "ransomware"]):
        m = labels == label
        rows.append({
            "set": name, "class": class_name, "n": int(m.sum()),
            "content_after_cut_pct": 100 * features[m, SEQ_BYTES:].any(axis=1).mean(),
            "median_empty_final_steps": float(np.median(steps.shape[1] - last_step[m])),
        })
    return rows


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x_ext, y_ext, _ = external_test.load_external(features)
    partial_dir = OUTPUT_DIR / "parciais"
    partial_dir.mkdir(parents=True, exist_ok=True)

    tail = pd.DataFrame(describe_tail("original", features, labels) + describe_tail("novo", x_ext, y_ext))
    tail.to_csv(OUTPUT_DIR / "conteudo_apos_o_corte.csv", index=False)
    for name, x in (("original", features), ("novo", x_ext)):
        distinct = len({r.tobytes() for r in x[:, :SEQ_BYTES]})
        print(f"{name}: {len(x)} amostras, {distinct} distintas nos {SEQ_BYTES} primeiros bytes", flush=True)

    external_test.NETWORKS = NETWORKS  # reaproveita o laço de lá, só com estas redes
    parts = []
    for seed in external_test.SEEDS:
        path = partial_dir / f"{seed}.csv"
        if not path.exists():
            result = external_test.run_seed(
                seed, features[:, :SEQ_BYTES], labels, x_ext[:, :SEQ_BYTES], y_ext, device)
            temporary = path.with_suffix(".tmp")
            result.to_csv(temporary, index=False)
            temporary.replace(path)
            print(f"seed {seed} concluída", flush=True)
        parts.append(pd.read_csv(path))
    predictions = pd.concat(parts, ignore_index=True)
    cut = pd.DataFrame([{"set": s, "model": m, "seed": k, **external_test.metrics_of(g)}
                        for (s, m, k), g in predictions.groupby(["set", "model", "seed"])])
    full = pd.read_csv(external_test.OUTPUT_DIR / "metricas_por_seed.csv")
    full = full[full.model.isin(cut.model.unique())]
    scores = pd.concat([full.assign(window=1024), cut.assign(window=SEQ_BYTES)], ignore_index=True)
    summary = scores.groupby(["set", "model", "window"])[external_test.METRICS].agg(["mean", "std"])

    rows = []
    for metric in METRICS:
        table = scores[scores.set == "interno"].pivot(index="seed", columns=["model", "window"], values=metric)
        for model in (n.upper() for n in NETWORKS):
            result = corrected_paired_test(table[(model, SEQ_BYTES)] - table[(model, 1024)], 0.15 / 0.70)
            rows.append({"metric": metric, "model": model, "difference": f"{SEQ_BYTES} - 1024", **result})
    tests = pd.DataFrame(rows)
    tests["p_holm"] = holm(tests.p_corrected)
    tests["significant"] = tests.p_holm < ALPHA

    scores.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    tests.to_csv(OUTPUT_DIR / "testes.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 100):
        print(tail.round(1).to_string(index=False), "\n\n", summary.round(3))
        print("\nTestes no conjunto interno (704 - 1024):\n", tests.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
