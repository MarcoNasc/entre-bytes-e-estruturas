"""Random Forest com os campos interpretados do cabeçalho PE (P11). Ver ../DECISOES.md (seção A11).

Pergunta: para o mesmo algoritmo e os mesmos 1.024 bytes, quanto muda dar ao modelo os CAMPOS do
cabeçalho (41 valores interpretados) em vez dos BYTES crus?

Definido ANTES de rodar:
  modelo        o Random Forest de src/baselines.py (500 árvores), sem ajuste
  entradas      CAMPOS              os 41 campos de src/pe_fields.py
                CAMPOS_SEM_ORIGEM   sem os campos ligados à marca do Windows (ORIGIN_FIELDS); só descritivo
  protocolos    principal  as 20 divisões de A6 (seeds 42 a 61)
                familia    as 25 rodadas de A5 (5 partes x 5 repetições, famílias fora do treino)
                externo    o conjunto de 2024 de A9, treinando nas mesmas 20 divisões
                fonte_nova o teste T4 de A2: treino só com goodwares do Windows, teste com os de
                           outras fontes; agora com 20 seeds
  comparações   CAMPOS x Random Forest com bytes, x GRU e x RNN
  testes        principal e familia: t pareado corrigido (A4), acurácia balanceada e AUC, Holm
                sobre as 6 hipóteses de cada protocolo
                externo: bootstrap pareado de A9; fonte_nova: só descritivo

O que já era conhecido: na exploração (exploracao_dados.ipynb, 7.2, e exploracao_teste_2024.ipynb)
os campos ficaram acima dos bytes em validação cruzada e no conjunto de 2024. A direção do
resultado, portanto, não é surpresa; o teste mede o tamanho no protocolo dos outros modelos.

Uso (a partir de experimento/, ambiente torch, depois de A5, A6 e A9):
    python analises/campos_decodificados.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises import teste_externo_2024 as external_test  # noqa: E402
from analises.atalho_64bits import fit_predict  # noqa: E402
from analises.comparacao_modelos import TEST_TRAIN_RATIO, load_family_protocol, load_main_protocol  # noqa: E402
from analises.divisao_por_familia import N_FOLDS, assign_folds, load_families  # noqa: E402
from analises.divisao_por_familia import SEEDS as FAMILY_SEEDS  # noqa: E402
from analises.teste_estatistico import ALPHA, SEEDS, corrected_paired_test, holm  # noqa: E402
from analises.vies_origem import windows_marks  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402
from src.pe_fields import decode_fields  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "campos_decodificados"
METRICS = ["balanced_accuracy", "auc"]
REFERENCES = ["RANDOM_FOREST", "GRU", "RNN"]
# Campos da definição ampla da marca do Windows em A2 (linker, data, Control Flow Guard) e as versões
# de sistema e subsistema, que também registram com que ferramentas o arquivo foi compilado.
ORIGIN_FIELDS = ["linker", "linker_major", "timestamp", "dll_characteristics", "os_major", "subsystem_major"]


def forest(seed, x, y, x_test):
    return fit_predict("RANDOM_FOREST", seed, x, y, x_test)


def prediction_frame(labels, probabilities, **columns):
    return pd.DataFrame({**columns, "sample": np.arange(len(labels)), "label": labels, "probability": probabilities})


def run(inputs, features, labels, families, x_ext, y_ext, strict):
    """Previsões dos Random Forests novos, por protocolo. inputs: nome -> (original, externo)."""
    frames = []
    index = np.arange(len(labels)).reshape(-1, 1)
    goodware_other = np.flatnonzero((labels == 0) & ~strict)
    for seed in SEEDS:
        split = split_dataset(index, labels, random_state=seed)
        tr, te = split.x_train[:, 0], split.x_test[:, 0]
        only_windows = tr[(labels[tr] == 1) | strict[tr]]
        new_source = np.concatenate([te[labels[te] == 1], goodware_other])
        for name, (x, x_new) in inputs.items():
            p = forest(seed, x[tr], labels[tr], np.concatenate([x[te], x_new]))
            frames.append(prediction_frame(labels[te], p[:len(te)], protocol="principal", round=seed, model=name))
            frames.append(prediction_frame(y_ext, p[len(te):], protocol="externo", round=seed, model=name))
        for name, x in [("RANDOM_FOREST", features), *((n, pair[0]) for n, pair in inputs.items())]:
            p = forest(seed, x[only_windows], labels[only_windows], x[new_source])
            frames.append(prediction_frame(labels[new_source], p, protocol="fonte_nova", round=seed, model=name))
        print(f"seed {seed} concluída", flush=True)

    for seed in FAMILY_SEEDS:
        folds = assign_folds(labels, families, seed)["familia"]
        for k in range(N_FOLDS):
            te = np.flatnonzero(folds == k)
            tr = np.flatnonzero((folds != k) & (folds != (k + 1) % N_FOLDS))
            assert not (set(families[tr]) & set(families[te])) - {0}, "família do teste no treino"
            for name, (x, _) in inputs.items():
                p = forest(seed, x[tr], labels[tr], x[te])
                frames.append(prediction_frame(labels[te], p, protocol="familia", round=f"{seed}-{k}", model=name))
    return pd.concat(frames, ignore_index=True)


def compare(protocol, scores):
    rows = []
    for metric in METRICS:
        table = scores[scores.protocol == protocol].pivot(index="round", columns="model", values=metric)
        for reference in REFERENCES:
            pair = table[["CAMPOS", reference]]
            assert not pair.isna().any().any(), f"rodadas sem par em {protocol}"
            result = corrected_paired_test(pair["CAMPOS"] - pair[reference], TEST_TRAIN_RATIO[protocol])
            result["rounds_a_better"] = result.pop("seeds_a_better")
            rows.append({"protocol": protocol, "metric": metric, "a": "CAMPOS", "b": reference,
                         "rounds": len(pair), **result})
    tests = pd.DataFrame(rows)
    tests["p_holm"] = holm(tests.p_corrected)
    tests["significant"] = tests.p_holm < ALPHA
    return tests


def external_intervals(predictions, info):
    """Bootstrap pareado de A9 com os Random Forests de campos e os modelos de referência."""
    previous = pd.read_csv(external_test.OUTPUT_DIR / "previsoes.csv")
    previous = previous[(previous.set == "externo") & previous.model.isin(REFERENCES)]
    new = predictions[predictions.protocol == "externo"].rename(columns={"round": "seed"})
    columns = ["seed", "model", "sample", "label", "probability"]
    external = pd.concat([previous[columns], new[columns]], ignore_index=True)
    external_test.COMPARISONS = [("CAMPOS", reference) for reference in REFERENCES]
    return external_test.bootstrap(external, info)


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    families = load_families(features, labels)
    x_ext, y_ext, info = external_test.load_external(features)
    fields, fields_ext = decode_fields(features), decode_fields(x_ext)
    assert fields.shape[1] == 41
    inputs = {
        "CAMPOS": (fields.to_numpy(), fields_ext.to_numpy()),
        "CAMPOS_SEM_ORIGEM": (fields.drop(columns=ORIGIN_FIELDS).to_numpy(),
                              fields_ext.drop(columns=ORIGIN_FIELDS).to_numpy()),
    }
    strict = windows_marks(features)["estrita"].to_numpy()

    path = OUTPUT_DIR / "previsoes.csv"
    if path.exists():
        predictions = pd.read_csv(path, dtype={"round": str})
    else:
        predictions = run(inputs, features, labels, families, x_ext, y_ext, strict)
        predictions["round"] = predictions["round"].astype(str)
        predictions.to_csv(path, index=False)

    new = pd.DataFrame([{"protocol": p, "model": m, "round": r, **external_test.metrics_of(g)}
                        for (p, m, r), g in predictions.groupby(["protocol", "model", "round"])])
    # Modelos que já tinham resultado, nas mesmas rodadas.
    main_scores, family_scores = load_main_protocol(), load_family_protocol()
    for d in (main_scores, family_scores):
        d["specificity"] = d.true_negative / (d.true_negative + d.false_positive)
    previous_external = pd.read_csv(external_test.OUTPUT_DIR / "metricas_por_seed.csv")
    previous_external = previous_external[previous_external.set == "externo"].rename(columns={"seed": "round"})
    scores = pd.concat([
        new, main_scores.assign(protocol="principal"), family_scores.assign(protocol="familia"),
        previous_external.assign(protocol="externo"),
    ], ignore_index=True)
    scores["round"] = scores["round"].astype(str)
    scores = scores[["protocol", "model", "round", "balanced_accuracy", "recall", "specificity", "auc"]]

    summary = scores.groupby(["protocol", "model"])[["balanced_accuracy", "recall", "specificity", "auc"]].agg(["mean", "std"])
    tests = pd.concat([compare("principal", scores), compare("familia", scores)], ignore_index=True)
    intervals = external_intervals(predictions, info)

    scores.to_csv(OUTPUT_DIR / "metricas_por_rodada.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    tests.to_csv(OUTPUT_DIR / "testes.csv", index=False)
    intervals.to_csv(OUTPUT_DIR / "intervalos_bootstrap_externo.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 200):
        print(summary.round(3))
        print("\nComparações pareadas (A - B)\n", tests.round(4).to_string(index=False))
        print("\nIntervalos de 95% no conjunto de 2024:\n", intervals.round(3).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
