"""CNN e redes recorrentes combinadas, de duas formas (P14). Ver ../DECISOES.md (seção A15).

Perguntas:
  média     somar a CNN (Xception ColSeq, A14) com uma rede recorrente melhora a CNN sozinha?
  híbrido   duas convoluções sobre os bytes antes da camada recorrente melhoram a rede recorrente?

Combinações:
  CNN+RNN, CNN+LSTM, CNN+GRU   média simples (pesos 1/2 e 1/2) das probabilidades já salvas em A14,
                               nas mesmas amostras; nada é treinado
  CONV_RNN, CONV_LSTM, CONV_GRU a rede recorrente da proposta com duas convoluções na entrada
                               (src/models.py: 32 canais, janela de 7 bytes, ReLU), treinada do zero

Definido ANTES de rodar (a ideia surgiu depois de ver os resultados de A14):
  pesos         1/2 e 1/2, sem ajuste
  híbrido       configuração fixa, sem ajuste; tudo o mais igual à proposta (embedding de 8, blocos de 16
                bytes, estado oculto de 64, média dos passos, Adam com clipping)
  cenários      os cinco de A14, com os mesmos critérios de parada; os principais também no conjunto de 2024
  comparações   média: cada combinação x CNN sozinha (o membro mais forte em todos os cenários de A14)
                híbrido: cada híbrido x a sua rede sem convoluções, e cada híbrido x CNN
  métricas      acurácia balanceada (limiar 0,5) e AUC
  teste         t pareado corrigido de A4, com Holm em cada cenário: 6 hipóteses para a média e
                12 para o híbrido; bootstrap de A9 no conjunto de 2024
As três combinações de cada forma entram no texto. A ordem entre elas é só descritiva.

Uso (a partir de experimento/, ambiente torch, depois de comparacao_cnn.py):
    python analises/combinacoes_cnn_rnn.py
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

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "combinacoes_cnn_rnn"
HYBRIDS = ["conv_rnn", "conv_lstm", "conv_gru"]
PAIRS = {"RNN": "CNN+RNN", "LSTM": "CNN+LSTM", "GRU": "CNN+GRU"}
COMPARISONS = {
    "media": [(f"CNN+{r}", "XCEPTION") for r in PAIRS],
    "hibrido": [(f"CONV_{r}", r) for r in PAIRS] + [(f"CONV_{r}", "XCEPTION") for r in PAIRS],
}
RULE = {"principal_tcc": "tcc", "principal_artigo": "artigo", "familia_tcc": "tcc",
        "cv_com_dup": "artigo", "cv_sem_dup": "artigo"}


def train_hybrids(device):
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x_ext, y_ext, _ = external_test.load_external(features)
    for scenario in ("principal_tcc", "principal_artigo"):
        cnn.run_main(scenario, RULE[scenario], HYBRIDS, features, labels, x_ext, y_ext, device, OUTPUT_DIR)
    cnn.run_family(features, labels, device, HYBRIDS, OUTPUT_DIR)
    duplicated = load_csv_dataset(DATA_PATH, deduplicate=False)[:2]
    cnn.run_article_cv("cv_com_dup", *duplicated, device, HYBRIDS, OUTPUT_DIR)
    cnn.run_article_cv("cv_sem_dup", features, labels, device, HYBRIDS, OUTPUT_DIR)


def load_scenario(scenario):
    """Previsões de A14 com as médias e os híbridos, ou None se faltar alguma rodada."""
    base = cnn.load_scenario(scenario)
    directory = OUTPUT_DIR / "parciais" / scenario
    expected = [directory / f"{r}_{m}.csv" for r in cnn.expected_rounds(scenario) for m in HYBRIDS]
    if base is None or not all(p.exists() for p in expected):
        return None
    hybrids = pd.concat([pd.read_csv(p, dtype={"round": str}) for p in expected], ignore_index=True)
    keys = ["round", "set", "sample", "label"]
    reference = base[base.model == "XCEPTION"].set_index(keys).sort_index()
    for model, g in hybrids.groupby("model"):
        assert g[keys].sort_values(keys).reset_index(drop=True).equals(
            reference.reset_index()[keys]), f"amostras diferentes: {model}"
    means = []
    for recurrent, name in PAIRS.items():
        other = base[base.model == recurrent].set_index(keys).sort_index()
        means.append(reference.assign(model=name, best_epoch=None, epochs_run=None, seconds=None,
                                      probability=(reference.probability + other.probability) / 2).reset_index())
    return pd.concat([base, hybrids, *means], ignore_index=True)


def compare(scenario, scores, kind):
    rows = []
    for metric in cnn.TESTED_METRICS:
        wide = scores[scores.set == "interno"].pivot(index="round", columns="model", values=metric)
        for a, b in COMPARISONS[kind]:
            assert not wide[[a, b]].isna().any().any(), f"rodadas sem par em {scenario}"
            result = corrected_paired_test(wide[a] - wide[b], cnn.TEST_TRAIN_RATIO[scenario])
            result["rounds_a_better"] = result.pop("seeds_a_better")
            rows.append({"kind": kind, "scenario": scenario, "metric": metric, "a": a, "b": b,
                         "rounds": len(wide), **result})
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
    summary = scores.groupby(["scenario", "set", "model"])[cnn.METRICS].agg(["mean", "std"])
    tests = pd.concat([compare(s, scores[scores.scenario == s], kind)
                       for s in scenarios for kind in COMPARISONS], ignore_index=True)
    parameters = pd.DataFrame([{"model": m.upper(), "parameters": count_parameters(build_model(m, **MODEL_CONFIG))}
                               for m in [*cnn.RECURRENT, *HYBRIDS]])
    outputs = {"metricas_por_rodada": scores, "resumo": summary.reset_index(), "testes": tests,
               "parametros": parameters,
               "treino": scores[scores.model.str.startswith("CONV")].groupby(["scenario", "model"])[
                   ["epochs_run", "seconds"]].mean().reset_index()}

    external_test.COMPARISONS = [*COMPARISONS["media"], *COMPARISONS["hibrido"]]
    intervals = []
    for s in ("principal_tcc", "principal_artigo"):
        if s in scenarios:
            d = scenarios[s]
            external = d[(d.set == "externo") & d.model.isin(
                ["XCEPTION", *PAIRS, *PAIRS.values(), *[f"CONV_{r}" for r in PAIRS]])]
            external = external.assign(seed=lambda x: x["round"].astype(int))
            intervals.append(external_test.bootstrap(external, info).assign(scenario=s))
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
        train_hybrids(device)
    features, _, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    analyze(external_test.load_external(features)[2])


if __name__ == "__main__":
    main()
