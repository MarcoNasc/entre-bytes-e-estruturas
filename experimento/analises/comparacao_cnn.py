"""CNN do grupo (Xception ColSeq) contra as redes recorrentes, com dois critérios de parada (P13).
Ver ../DECISOES.md (seção A14). Rede em src/cnn.py; regra do artigo em src/train.py.

Perguntas:
  1. Para os mesmos bytes, é melhor tratá-los como imagem (CNN) ou como sequência (RNN)?
  2. O critério de parada muda a resposta?
  3. Quanto as duplicatas pesam nos números publicados por Moreira, Moreira e Sales Jr. (2023)?

Critérios de parada (cada rede mantém o seu otimizador nos dois: Adam com clipping nas recorrentes,
Adamax sem clipping na CNN, como no artigo):
  tcc      perda de validação, paciência 15, até 100 épocas, melhor época restaurada, taxa de
           aprendizado reduzida no platô (D5)
  artigo   acurácia de treino, paciência 10, variação mínima 0,001, até 35 épocas, última época

Cenários:
  principal_tcc     sem duplicatas, 70/15/15, seeds 42 a 61, critério tcc
  principal_artigo  as mesmas amostras de treino e de teste, critério artigo (a validação fica sem uso)
  familia_tcc       partes por família de A5 (5 partes x 5 repetições), critério tcc
  cv_com_dup        protocolo do artigo: 10 partes estratificadas, duplicatas mantidas, critério artigo
  cv_sem_dup        o mesmo, sem as duplicatas
Os dois cenários principais também são avaliados no conjunto de 2024 (A9).

Definido ANTES de rodar:
  comparações   CNN x RNN, CNN x GRU e CNN x Random Forest (LSTM só na tabela descritiva)
  métricas      acurácia balanceada (limiar 0,5) e AUC; acurácia e F1 para comparar com o artigo
  teste         t pareado corrigido de Nadeau e Bengio (2003), como em A4, com Holm sobre as 6
                hipóteses de cada cenário; bootstrap por família no conjunto de 2024, como em A9
  repetições    3 da validação cruzada de 10 partes (o artigo fez 10), pelo custo da CNN

Em cv_com_dup, a primeira repetição também roda a CNN com o BatchNorm padrão do Keras
(XCEPTION_KERAS_BN), só para conferir se a mudança descrita em src/cnn.py altera o resultado.

Uso (a partir de experimento/, ambiente torch, depois de divisao_por_familia.py e teste_externo_2024.py):
    python analises/comparacao_cnn.py
Cada rodada é salva ao terminar; rodar de novo retoma do que falta. --resumo só analisa os cenários
já completos.
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.model_selection import StratifiedKFold

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises import divisao_por_familia as family_split  # noqa: E402
from analises import teste_externo_2024 as external_test  # noqa: E402
from analises.atalho_64bits import fit_predict  # noqa: E402
from analises.teste_estatistico import ALPHA, SEEDS, corrected_paired_test, holm  # noqa: E402
from analises.vieses_redes import BATCH_SIZE, DATA_PATH, MODEL_CONFIG, TRAIN_CONFIG  # noqa: E402
from main import set_seed  # noqa: E402
from src.cnn import XceptionColSeq  # noqa: E402
from src.dataset import DatasetSplit, load_csv_dataset, make_dataloaders, split_dataset  # noqa: E402
from src.evaluate import compute_metrics, predict_probabilities  # noqa: E402
from src.models import build_model  # noqa: E402
from src.train import train_model, train_model_article_rule  # noqa: E402

ANALYSES_DIR = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = ANALYSES_DIR / "comparacao_cnn"
RECURRENT = ["rnn", "lstm", "gru"]
SAVED_MODELS = ["RNN", "LSTM", "GRU", "RANDOM_FOREST"]
N_FOLDS, REPETITIONS = 10, [42, 43, 44]
COMPARISONS = [("XCEPTION", "RNN"), ("XCEPTION", "GRU"), ("XCEPTION", "RANDOM_FOREST")]
TESTED_METRICS = ["balanced_accuracy", "auc"]
METRICS = ["accuracy", "precision", "recall", "f1", "balanced_accuracy", "auc"]
# Razão teste/treino da correção de Nadeau e Bengio em cada cenário.
TEST_TRAIN_RATIO = {"principal_tcc": 0.15 / 0.70, "principal_artigo": 0.15 / 0.70, "familia_tcc": 0.20 / 0.60,
                    "cv_com_dup": 1 / 9, "cv_sem_dup": 1 / 9}


def fit_network(name, rule, split, seed, device):
    """Treina uma rede e devolve (probabilidades no teste, época usada, épocas treinadas, segundos)."""
    is_cnn = name.startswith("xception") or name == "cnn_pequena"  # receita da CNN: Adamax sem clipping
    loaders = make_dataloaders(split, BATCH_SIZE, MODEL_CONFIG["representation"], 1024, seed)
    set_seed(seed)
    model = XceptionColSeq(bn_momentum=0.01) if name == "xception_keras_bn" else build_model(name, **MODEL_CONFIG)
    options = {"optimizer_name": "adamax" if is_cnn else "adam", "max_grad_norm": 0 if is_cnn else 1.0}
    start = time.perf_counter()
    if rule == "tcc":
        history, best_epoch = train_model(model, loaders[0], loaders[1], device=device, verbose=False,
                                          **{**TRAIN_CONFIG, **options})
    else:
        history = train_model_article_rule(model, loaders[0], TRAIN_CONFIG["learning_rate"], device, **options)
        best_epoch = len(history)
    seconds = time.perf_counter() - start
    return predict_probabilities(model, loaders[2], device)[1], best_epoch, len(history), seconds


def run_round(scenario, round_name, models, rule, split, seed, samples, sets, device, output_dir=None):
    """Treina os modelos que faltam em uma rodada; um arquivo por modelo, gravado só quando completo."""
    directory = (output_dir or OUTPUT_DIR) / "parciais" / scenario
    directory.mkdir(parents=True, exist_ok=True)
    for name in models:
        path = directory / f"{round_name}_{name}.csv"
        if path.exists():
            continue
        if name == "random_forest":
            result = (fit_predict("RANDOM_FOREST", seed, split.x_train, split.y_train, split.x_test), None, None, None)
        else:
            result = fit_network(name, rule, split, seed, device)
        probabilities, best_epoch, epochs_run, seconds = result
        if not np.isfinite(probabilities).all():
            raise FloatingPointError(f"previsões inválidas: {scenario} {round_name} {name}")
        temporary = path.with_suffix(".tmp")
        pd.DataFrame({"scenario": scenario, "round": round_name, "model": name.upper(), "set": sets,
                      "sample": samples, "label": split.y_test, "probability": probabilities,
                      "best_epoch": best_epoch, "epochs_run": epochs_run, "seconds": seconds,
                      }).to_csv(temporary, index=False)
        temporary.replace(path)
        if name != "random_forest":
            print(f"{scenario} {round_name} {name}: {epochs_run} épocas, {seconds:.0f} s", flush=True)


def run_main(scenario, rule, models, features, labels, x_ext, y_ext, device, output_dir=None):
    for seed in SEEDS:
        split = split_dataset(features, labels, random_state=seed)
        n = len(split.y_test)
        split.x_test, split.y_test = np.concatenate([split.x_test, x_ext]), np.concatenate([split.y_test, y_ext])
        run_round(scenario, str(seed), models, rule, split, seed, np.r_[np.arange(n), np.arange(len(y_ext))],
                  np.where(np.arange(len(split.y_test)) < n, "interno", "externo"), device, output_dir)


def run_family(features, labels, device, models=("xception",), output_dir=None):
    families = family_split.load_families(features, labels)
    for seed in family_split.SEEDS:
        folds = family_split.assign_folds(labels, families, seed)["familia"]
        for k in range(family_split.N_FOLDS):
            validation = (k + 1) % family_split.N_FOLDS
            te, va = np.flatnonzero(folds == k), np.flatnonzero(folds == validation)
            tr = np.flatnonzero((folds != k) & (folds != validation))
            split = DatasetSplit(features[tr], labels[tr], features[va], labels[va], features[te], labels[te])
            run_round("familia_tcc", f"{seed}-{k}", list(models), "tcc", split, seed, te, "interno", device, output_dir)


def run_article_cv(scenario, features, labels, device, models=None, output_dir=None):
    for seed in REPETITIONS:
        round_models = list(models) if models is not None else ["random_forest", *RECURRENT, "xception"]
        if models is None and scenario == "cv_com_dup" and seed == REPETITIONS[0]:
            round_models.append("xception_keras_bn")
        folds = StratifiedKFold(N_FOLDS, shuffle=True, random_state=seed).split(features, labels)
        for k, (tr, te) in enumerate(folds):
            # O critério do artigo não usa validação; o campo recebe o treino só para preencher a estrutura.
            split = DatasetSplit(features[tr], labels[tr], features[tr], labels[tr], features[te], labels[te])
            run_round(scenario, f"{seed}-{k}", round_models, "artigo", split, seed, te, "interno", device, output_dir)


def copies_in_training(features, labels):
    """Em cv_com_dup: fração das amostras de teste com uma cópia idêntica no treino, por classe."""
    keys = np.array([hash(row.tobytes()) for row in features])
    rows = []
    for seed in REPETITIONS:
        for tr, te in StratifiedKFold(N_FOLDS, shuffle=True, random_state=seed).split(features, labels):
            rows.append({"todos": np.isin(keys[te], keys[tr]).mean(),
                         "goodware": np.isin(keys[te][labels[te] == 0], keys[tr]).mean(),
                         "ransomware": np.isin(keys[te][labels[te] == 1], keys[tr]).mean()})
    return pd.DataFrame(rows).mean()


def expected_rounds(scenario):
    if scenario.startswith("principal"):
        return [str(s) for s in SEEDS]
    if scenario == "familia_tcc":
        return [f"{s}-{k}" for s in family_split.SEEDS for k in range(family_split.N_FOLDS)]
    return [f"{s}-{k}" for s in REPETITIONS for k in range(N_FOLDS)]


def load_scenario(scenario):
    """Previsões do cenário, com os modelos já salvos em A5 e A9, ou None se faltar alguma rodada."""
    trained = ["xception"]
    if scenario == "principal_artigo":
        trained += RECURRENT
    elif scenario.startswith("cv"):
        trained += [*RECURRENT, "random_forest"]
    directory = OUTPUT_DIR / "parciais" / scenario
    rounds = expected_rounds(scenario)
    if not all((directory / f"{r}_{m}.csv").exists() for r in rounds for m in trained):
        return None
    new = pd.concat([pd.read_csv(p, dtype={"round": str}) for p in sorted(directory.glob("*.csv"))],
                    ignore_index=True)
    if scenario.startswith("cv"):
        return new

    if scenario == "familia_tcc":
        saved = pd.read_csv(ANALYSES_DIR / "divisao_por_familia" / "previsoes.csv")
        saved = saved[saved.protocol == "familia"].assign(set="interno")
        saved["round"] = saved.seed.astype(str) + "-" + saved.fold.astype(str)
        models = SAVED_MODELS
    else:
        saved = pd.read_csv(ANALYSES_DIR / "teste_externo_2024" / "previsoes.csv")
        saved["round"] = saved.seed.astype(str)
        # O Random Forest não tem critério de parada: é o mesmo nos dois cenários.
        models = SAVED_MODELS if scenario == "principal_tcc" else ["RANDOM_FOREST"]
    saved = saved[saved.model.isin(models)].assign(scenario=scenario)

    # As amostras avaliadas têm de ser exatamente as mesmas.
    keys = ["round", "set", "sample", "label"]
    reference = new[new.model == "XCEPTION"][keys].sort_values(keys).reset_index(drop=True)
    for model, g in saved.groupby("model"):
        assert g[keys].sort_values(keys).reset_index(drop=True).equals(reference), f"amostras diferentes: {model}"
    columns = [c for c in new.columns if c in saved.columns]
    return pd.concat([new, saved[columns]], ignore_index=True)


def compare(scenario, scores):
    rows = []
    for metric in TESTED_METRICS:
        wide = scores[scores.set == "interno"].pivot(index="round", columns="model", values=metric)
        for a, b in COMPARISONS:
            assert not wide[[a, b]].isna().any().any(), f"rodadas sem par em {scenario}"
            result = corrected_paired_test(wide[a] - wide[b], TEST_TRAIN_RATIO[scenario])
            result["rounds_a_better"] = result.pop("seeds_a_better")
            rows.append({"scenario": scenario, "metric": metric, "a": a, "b": b, "rounds": len(wide), **result})
    tests = pd.DataFrame(rows)
    tests["p_holm"] = holm(tests.p_corrected)
    tests["significant"] = tests.p_holm < ALPHA
    return tests


def analyze(info):
    scenarios = {s: load_scenario(s) for s in TEST_TRAIN_RATIO}
    missing = [s for s, d in scenarios.items() if d is None]
    if missing:
        print("Cenários incompletos, fora da análise:", ", ".join(missing))
    scenarios = {s: d for s, d in scenarios.items() if d is not None}
    if not scenarios:
        return

    scores = pd.DataFrame([
        {"scenario": s, "set": st, "round": r, "model": m, **compute_metrics(g.label, g.probability),
         "best_epoch": g.best_epoch.iloc[0], "epochs_run": g.epochs_run.iloc[0], "seconds": g.seconds.iloc[0]}
        for s, d in scenarios.items() for (st, r, m), g in d.groupby(["set", "round", "model"])
    ])
    summary = scores.groupby(["scenario", "set", "model"])[METRICS].agg(["mean", "std"])
    training = scores[scores.set == "interno"].groupby(["scenario", "model"])[
        ["best_epoch", "epochs_run", "seconds"]].mean().dropna(how="all")
    tests = pd.concat([compare(s, scores[scores.scenario == s]) for s in scenarios], ignore_index=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    outputs = {"metricas_por_rodada": scores, "resumo": summary.reset_index(), "treino": training.reset_index(),
               "testes": tests}

    # Conjunto de 2024: mesmo bootstrap de A9, com as comparações daqui.
    external_test.COMPARISONS = COMPARISONS
    intervals = []
    for s in ("principal_tcc", "principal_artigo"):
        if s in scenarios:
            d = scenarios[s]
            external = d[d.set == "externo"].assign(seed=lambda x: x["round"].astype(int))
            intervals.append(external_test.bootstrap(external, info).assign(scenario=s))
    if intervals:
        outputs["bootstrap_2024"] = pd.concat(intervals, ignore_index=True)

    if "principal_tcc" in scenarios and "principal_artigo" in scenarios:
        # Efeito só da regra de parada (artigo - tcc), na mesma rede e nas mesmas amostras. Descritivo.
        both = scores[scores.scenario.str.startswith("principal")]
        wide = both.pivot(index=["set", "model", "round"], columns="scenario", values=TESTED_METRICS)
        effect = pd.DataFrame({m: wide[m]["principal_artigo"] - wide[m]["principal_tcc"] for m in TESTED_METRICS})
        outputs["efeito_da_regra"] = effect.groupby(["set", "model"]).agg(["mean", "std"]).reset_index()
    if "cv_com_dup" in scenarios:
        features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=False)
        outputs["copias_no_treino"] = copies_in_training(features, labels).rename("fracao").reset_index()
    if "familia_tcc" in scenarios:
        features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
        families = family_split.load_families(features, labels)
        d = scenarios["familia_tcc"]
        d = d[d.label == 1].assign(family=lambda x: families[x["sample"]], detected=lambda x: x.probability >= 0.5)
        per_family = d.pivot_table(index="family", columns="model", values="detected")
        per_family.insert(0, "amostras", pd.Series(families[labels == 1]).value_counts())
        outputs["recall_por_familia"] = per_family.reset_index()

    with pd.option_context("display.width", 250, "display.max_columns", 40, "display.max_rows", 200):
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
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x_ext, y_ext, info = external_test.load_external(features)
    if not args.resumo:
        run_main("principal_tcc", "tcc", ["xception"], features, labels, x_ext, y_ext, device)
        run_main("principal_artigo", "artigo", [*RECURRENT, "xception"], features, labels, x_ext, y_ext, device)
        run_article_cv("cv_com_dup", *load_csv_dataset(DATA_PATH, deduplicate=False)[:2], device)
        run_article_cv("cv_sem_dup", features, labels, device)
        run_family(features, labels, device)
    analyze(info)


if __name__ == "__main__":
    main()
