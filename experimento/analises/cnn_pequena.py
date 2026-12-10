"""CNN pequena contra a Xception e as redes recorrentes (P15). Ver ../DECISOES.md (seção A16).

Pergunta: a vantagem da Xception (A14) vem de tratar os bytes como imagem ou de ela ter 20,8 milhões de
parâmetros? A CNN pequena (src/cnn.py, SmallColSeqCNN) recebe a mesma imagem colorida, com cerca de 35 mil
parâmetros, entre a RNN (14.529) e a GRU (39.361).

Definido ANTES de rodar (a ideia surgiu depois de ver os resultados de A14):
  rede          arquitetura fixa, sem ajuste; a receita de treino da Xception (Adamax, taxa de 0,001, sem clipping)
  cenários      os cinco de A14, com os mesmos critérios de parada; os principais também no conjunto de 2024
  comparações   CNN pequena x Xception (o tamanho importa?), x RNN e x GRU (imagem ou sequência, com
                tamanhos parecidos)
  métricas      acurácia balanceada (limiar 0,5) e AUC
  teste         t pareado corrigido de A4, com Holm sobre as 6 hipóteses de cada cenário; bootstrap de A9
                no conjunto de 2024

Uso (a partir de experimento/, ambiente torch, depois de comparacao_cnn.py):
    python analises/cnn_pequena.py
Cada rodada é salva ao terminar; rodar de novo retoma do que falta. --resumo só analisa.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd
import torch

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises import comparacao_cnn as cnn  # noqa: E402
from analises import teste_externo_2024 as external_test  # noqa: E402
from analises.teste_estatistico import ALPHA, corrected_paired_test, holm  # noqa: E402
from analises.vieses_redes import DATA_PATH, MODEL_CONFIG  # noqa: E402
from src.dataset import load_csv_dataset  # noqa: E402
from src.evaluate import compute_metrics  # noqa: E402
from src.models import build_model, count_parameters  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "cnn_pequena"
MODEL = "cnn_pequena"
COMPARISONS = [("CNN_PEQUENA", "XCEPTION"), ("CNN_PEQUENA", "RNN"), ("CNN_PEQUENA", "GRU")]
RULE = {"principal_tcc": "tcc", "principal_artigo": "artigo", "familia_tcc": "tcc",
        "cv_com_dup": "artigo", "cv_sem_dup": "artigo"}


def train(device):
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x_ext, y_ext, _ = external_test.load_external(features)
    for scenario in ("principal_tcc", "principal_artigo"):
        cnn.run_main(scenario, RULE[scenario], [MODEL], features, labels, x_ext, y_ext, device, OUTPUT_DIR)
    cnn.run_family(features, labels, device, [MODEL], OUTPUT_DIR)
    cnn.run_article_cv("cv_com_dup", *load_csv_dataset(DATA_PATH, deduplicate=False)[:2], device, [MODEL], OUTPUT_DIR)
    cnn.run_article_cv("cv_sem_dup", features, labels, device, [MODEL], OUTPUT_DIR)


def load_scenario(scenario):
    """Previsões de A14 com as da CNN pequena, ou None se faltar alguma rodada."""
    base = cnn.load_scenario(scenario)
    expected = [OUTPUT_DIR / "parciais" / scenario / f"{r}_{MODEL}.csv" for r in cnn.expected_rounds(scenario)]
    if base is None or not all(p.exists() for p in expected):
        return None
    small = pd.concat([pd.read_csv(p, dtype={"round": str}) for p in expected], ignore_index=True)
    keys = ["round", "set", "sample", "label"]
    reference = base[base.model == "XCEPTION"][keys].sort_values(keys).reset_index(drop=True)
    assert small[keys].sort_values(keys).reset_index(drop=True).equals(reference), "amostras diferentes"
    return pd.concat([base, small], ignore_index=True)


def compare(scenario, scores):
    rows = []
    for metric in cnn.TESTED_METRICS:
        wide = scores[scores.set == "interno"].pivot(index="round", columns="model", values=metric)
        for a, b in COMPARISONS:
            assert not wide[[a, b]].isna().any().any(), f"rodadas sem par em {scenario}"
            result = corrected_paired_test(wide[a] - wide[b], cnn.TEST_TRAIN_RATIO[scenario])
            result["rounds_a_better"] = result.pop("seeds_a_better")
            rows.append({"scenario": scenario, "metric": metric, "a": a, "b": b, "rounds": len(wide), **result})
    tests = pd.DataFrame(rows)
    tests["p_holm"] = holm(tests.p_corrected)
    tests["significant"] = tests.p_holm < ALPHA
    return tests


def analyze(info):
    scenarios = {s: load_scenario(s) for s in RULE}
    missing = [s for s, d in scenarios.items() if d is None]
    if missing:
        print("Cenários incompletos, fora da análise:", ", ".join(missing))
    scenarios = {s: d for s, d in scenarios.items() if d is not None}
    if not scenarios:
        return

    scores = pd.DataFrame([
        {"scenario": s, "set": st, "round": r, "model": m, **compute_metrics(g.label, g.probability),
         "epochs_run": g.epochs_run.iloc[0], "seconds": g.seconds.iloc[0]}
        for s, d in scenarios.items() for (st, r, m), g in d.groupby(["set", "round", "model"])
    ])
    outputs = {
        "metricas_por_rodada": scores,
        "resumo": scores.groupby(["scenario", "set", "model"])[cnn.METRICS].agg(["mean", "std"]).reset_index(),
        "testes": pd.concat([compare(s, scores[scores.scenario == s]) for s in scenarios], ignore_index=True),
        "parametros": pd.DataFrame([{"model": m.upper(), "parameters": count_parameters(build_model(m, **MODEL_CONFIG))}
                                    for m in ["rnn", "gru", MODEL, "xception"]]),
        "treino": scores[scores.model.isin(["CNN_PEQUENA", "XCEPTION"]) & (scores.set == "interno")].groupby(
            ["scenario", "model"])[["epochs_run", "seconds"]].mean().reset_index(),
    }

    external_test.COMPARISONS = COMPARISONS
    intervals = []
    for s in ("principal_tcc", "principal_artigo"):
        if s in scenarios:
            d = scenarios[s]
            external = d[(d.set == "externo") & d.model.isin(["CNN_PEQUENA", "XCEPTION", "RNN", "GRU"])]
            intervals.append(external_test.bootstrap(
                external.assign(seed=lambda x: x["round"].astype(int)), info).assign(scenario=s))
    if intervals:
        outputs["bootstrap_2024"] = pd.concat(intervals, ignore_index=True)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with pd.option_context("display.width", 250, "display.max_columns", 40, "display.max_rows", 300):
        for name, table in outputs.items():
            table.to_csv(OUTPUT_DIR / f"{name}.csv", index=False)
            if name != "metricas_por_rodada":
                print(f"\n== {name}\n{table.round(4).to_string(index=False)}")
    print(f"\nSaídas em {OUTPUT_DIR}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resumo", action="store_true", help="Só analisa os cenários já completos.")
    args = parser.parse_args()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if not args.resumo:
        train(device)
    features, _, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    analyze(external_test.load_external(features)[2])


if __name__ == "__main__":
    main()
