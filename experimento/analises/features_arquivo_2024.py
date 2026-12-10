"""Random Forest com as características do arquivo inteiro publicadas com o conjunto de 2024 (P16).
Ver ../DECISOES.md (seção A17).

Pergunta: quanto o modelo perde por olhar só os 1.024 bytes do cabeçalho? O conjunto de 2024 traz,
para as 2.675 amostras (as 2.157 do dataset original e as 518 de teste), características calculadas
pelos autores sobre o arquivo inteiro: entropia por seção, DLLs importadas e n-gramas de opcodes.

Definido ANTES de rodar:
  modelo      o Random Forest de src/baselines.py (500 árvores), sem ajuste
  entradas    CABECALHO_2024   os 84 campos do cabeçalho calculados pelos autores (controle: A11)
              ENTROPIA         entropia total, do cabeçalho, do overlay e de cada seção pelo nome
              ENTROPIA_GERAL   só total, cabeçalho e overlay (sem os nomes de seção)
              DLL              presença de cada uma das 580 DLLs
              OPCODES          contagens dos 1.000 n-gramas de 3, 4 e 5 opcodes
              TUDO             todos os grupos acima
              TUDO_SEM_SECOES  TUDO sem as 147 colunas de entropia por nome de seção, que
                               identificam famílias e empacotadores (.2fu0, upx0, tablero...)
  amostras    as mesmas de A5, A6, A9 e A11: deduplicadas pelos 1.024 bytes, ligadas por ID
  protocolos  os quatro de A11: principal (20 divisões), familia (25 rodadas), externo (2024,
              treino nas 20 divisões) e fonte_nova (T4 de A2, viés de origem; só descritivo)
  comparações TUDO x CAMPOS (A11), x Random Forest com bytes, x GRU; TUDO_SEM_SECOES x TUDO
  testes      principal e familia: t pareado corrigido, acurácia balanceada e AUC, Holm sobre as
              8 hipóteses de cada protocolo; externo: bootstrap pareado de A9

Cuidado: o vocabulário de seções e DLLs e a escolha dos 1.000 n-gramas foram feitos pelos autores
com as 2.675 amostras, incluindo as de teste. Não se sabe se a escolha dos n-gramas usou os rótulos.

Os executáveis do ZIP não são extraídos: só os CSVs são lidos, em memória.

Uso (a partir de experimento/, ambiente torch, depois de A5, A6, A9 e A11):
    python analises/features_arquivo_2024.py
"""

import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises import campos_decodificados as fields_analysis  # noqa: E402
from analises import teste_externo_2024 as external_test  # noqa: E402
from analises.comparacao_modelos import TEST_TRAIN_RATIO  # noqa: E402
from analises.divisao_por_familia import N_FOLDS, assign_folds, load_families  # noqa: E402
from analises.divisao_por_familia import SEEDS as FAMILY_SEEDS  # noqa: E402
from analises.teste_estatistico import ALPHA, SEEDS, corrected_paired_test, holm  # noqa: E402
from analises.vies_origem import windows_marks  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "features_arquivo_2024"
ZIP_PATH = EXPERIMENT_DIR / "data" / "raw" / "Ransomware Combined Structural Feature Dataset.zip"
CSV_DIR = "Ransomware Combined Structural Feature Dataset/CSVs/Individual/"
KEYS = ["ID", "filename", "RG", "family"]
GENERAL_ENTROPY = ["Total", "Header", "Overlay"]
METRICS = ["balanced_accuracy", "auc"]
COMPARISONS = [("TUDO", "CAMPOS"), ("TUDO", "RANDOM_FOREST"), ("TUDO", "GRU"), ("TUDO_SEM_SECOES", "TUDO")]


def read_group(archive, name, prefix):
    """Um CSV do ZIP, indexado por ID, com as colunas prefixadas pelo grupo."""
    table = pd.read_csv(archive.open(CSV_DIR + name + ".csv")).set_index("ID")
    return table[KEYS[1:]], table.drop(columns=KEYS[1:]).add_prefix(prefix)


def load_groups():
    """Tabela única por ID e o nome das colunas de cada entrada."""
    with zipfile.ZipFile(ZIP_PATH) as archive:
        keys, header = read_group(archive, "header", "cab:")
        groups = {"cab": header}
        for name, prefix in [("entropy", "ent:"), ("imported_dll", "dll:"),
                             ("3gram", "op3:"), ("4gram", "op4:"), ("5gram", "op5:")]:
            other_keys, groups[prefix[:-1]] = read_group(archive, name, prefix)
            assert other_keys.equals(keys), f"{name}: IDs ou rótulos diferentes dos de header.csv"
    table = pd.concat(groups.values(), axis=1)
    assert not table.isna().any().any()
    columns = {g: list(t.columns) for g, t in groups.items()}
    general = [f"ent:{c}" for c in GENERAL_ENTROPY]
    sections = [c for c in columns["ent"] if c not in general]
    opcodes = columns["op3"] + columns["op4"] + columns["op5"]
    everything = columns["cab"] + columns["ent"] + columns["dll"] + opcodes
    inputs = {
        "CABECALHO_2024": columns["cab"], "ENTROPIA": columns["ent"], "ENTROPIA_GERAL": general,
        "DLL": columns["dll"], "OPCODES": opcodes, "TUDO": everything,
        "TUDO_SEM_SECOES": [c for c in everything if c not in sections],
    }
    return keys, table, inputs


def sample_ids(features, info):
    """ID de cada amostra deduplicada, na ordem de load_csv_dataset e de load_external."""
    original = pd.read_csv(DATA_PATH, usecols=["ID", "filename", "GR"])
    raw = pd.read_csv(DATA_PATH, usecols=[str(i) for i in range(1024)]).to_numpy(dtype=np.uint8)
    keep = ~pd.Series([r.tobytes() for r in raw]).duplicated(keep="first").to_numpy()
    assert np.array_equal(raw[keep], features)
    test = pd.read_csv(external_test.PROCESSED_DIR / "teste_2024_headers.csv", usecols=["ID", "filename"])
    assert test.filename.is_unique
    external_ids = info.filename.map(test.set_index("filename").ID)
    assert external_ids.notna().all()
    return original.ID.to_numpy()[keep], external_ids.to_numpy()


def run(inputs, table, ids, ext_ids, labels, families, y_ext, strict):
    """Previsões por protocolo, no mesmo formato de A11."""
    forest, frame = fields_analysis.forest, fields_analysis.prediction_frame
    matrices = {n: (table.loc[ids, c].to_numpy(float), table.loc[ext_ids, c].to_numpy(float))
                for n, c in inputs.items()}
    frames = []
    index = np.arange(len(labels)).reshape(-1, 1)
    goodware_other = np.flatnonzero((labels == 0) & ~strict)
    for seed in SEEDS:
        split = split_dataset(index, labels, random_state=seed)
        tr, te = split.x_train[:, 0], split.x_test[:, 0]
        only_windows = tr[(labels[tr] == 1) | strict[tr]]
        new_source = np.concatenate([te[labels[te] == 1], goodware_other])
        for name, (x, x_ext) in matrices.items():
            p = forest(seed, x[tr], labels[tr], np.concatenate([x[te], x_ext]))
            frames.append(frame(labels[te], p[:len(te)], protocol="principal", round=seed, model=name))
            frames.append(frame(y_ext, p[len(te):], protocol="externo", round=seed, model=name))
            p = forest(seed, x[only_windows], labels[only_windows], x[new_source])
            frames.append(frame(labels[new_source], p, protocol="fonte_nova", round=seed, model=name))
        print(f"seed {seed} concluída", flush=True)

    for seed in FAMILY_SEEDS:
        folds = assign_folds(labels, families, seed)["familia"]
        for k in range(N_FOLDS):
            te = np.flatnonzero(folds == k)
            tr = np.flatnonzero((folds != k) & (folds != (k + 1) % N_FOLDS))
            assert not (set(families[tr]) & set(families[te])) - {0}, "família do teste no treino"
            for name, (x, _) in matrices.items():
                p = forest(seed, x[tr], labels[tr], x[te])
                frames.append(frame(labels[te], p, protocol="familia", round=f"{seed}-{k}", model=name))
        print(f"famílias, seed {seed} concluída", flush=True)
    return pd.concat(frames, ignore_index=True)


def compare(protocol, scores):
    rows = []
    for metric in METRICS:
        table = scores[scores.protocol == protocol].pivot(index="round", columns="model", values=metric)
        for a, b in COMPARISONS:
            pair = table[[a, b]]
            assert not pair.isna().any().any(), f"rodadas sem par em {protocol}"
            result = corrected_paired_test(pair[a] - pair[b], TEST_TRAIN_RATIO[protocol])
            result["rounds_a_better"] = result.pop("seeds_a_better")
            rows.append({"protocol": protocol, "metric": metric, "a": a, "b": b, "rounds": len(pair), **result})
    tests = pd.DataFrame(rows)
    tests["p_holm"] = holm(tests.p_corrected)
    tests["significant"] = tests.p_holm < ALPHA
    return tests


def external_intervals(predictions, info):
    """Bootstrap pareado de A9 com os modelos novos, os campos de A11 e o RF de bytes e a GRU de A9."""
    columns = ["seed", "model", "sample", "label", "probability"]
    previous = pd.read_csv(external_test.OUTPUT_DIR / "previsoes.csv")
    previous = previous[(previous.set == "externo") & previous.model.isin(["RANDOM_FOREST", "GRU"])]
    fields = pd.read_csv(fields_analysis.OUTPUT_DIR / "previsoes.csv")
    fields = fields[(fields.protocol == "externo") & (fields.model == "CAMPOS")].rename(columns={"round": "seed"})
    new = predictions[predictions.protocol == "externo"].rename(columns={"round": "seed"})
    external = pd.concat([previous[columns], fields[columns], new[columns]], ignore_index=True)
    external["seed"] = external.seed.astype(int)
    external_test.COMPARISONS = COMPARISONS
    return external_test.bootstrap(external, info)


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    families = load_families(features, labels)
    _, y_ext, info = external_test.load_external(features)
    keys, table, inputs = load_groups()
    ids, ext_ids = sample_ids(features, info)
    assert np.array_equal(keys.loc[ids, "RG"].to_numpy(), labels)
    assert np.array_equal(keys.loc[ext_ids, "RG"].to_numpy(), y_ext)
    print({n: len(c) for n, c in inputs.items()}, flush=True)
    strict = windows_marks(features)["estrita"].to_numpy()

    path = OUTPUT_DIR / "previsoes.csv"
    if path.exists():
        predictions = pd.read_csv(path, dtype={"round": str})
    else:
        predictions = run(inputs, table, ids, ext_ids, labels, families, y_ext, strict)
        predictions["round"] = predictions["round"].astype(str)
        predictions.to_csv(path, index=False)

    new = pd.DataFrame([{"protocol": p, "model": m, "round": r, **external_test.metrics_of(g)}
                        for (p, m, r), g in predictions.groupby(["protocol", "model", "round"])])
    # Resultados de A11 (que já reúnem CAMPOS, o RF de bytes e as redes), nas mesmas rodadas.
    previous = pd.read_csv(fields_analysis.OUTPUT_DIR / "metricas_por_rodada.csv", dtype={"round": str})
    previous = previous[previous.model.isin(["CAMPOS", "RANDOM_FOREST", "GRU", "RNN"])]
    columns = ["protocol", "model", "round", "balanced_accuracy", "recall", "specificity", "auc"]
    scores = pd.concat([new[columns], previous[columns]], ignore_index=True)

    summary = scores.groupby(["protocol", "model"])[columns[3:]].agg(["mean", "std"])
    tests = pd.concat([compare("principal", scores), compare("familia", scores)], ignore_index=True)
    intervals = external_intervals(predictions, info)

    scores.to_csv(OUTPUT_DIR / "metricas_por_rodada.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    tests.to_csv(OUTPUT_DIR / "testes.csv", index=False)
    intervals.to_csv(OUTPUT_DIR / "intervalos_bootstrap_externo.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 300):
        print(summary.round(3))
        print("\nComparações pareadas (A - B)\n", tests.round(4).to_string(index=False))
        print("\nIntervalos de 95% no conjunto de 2024:\n", intervals.round(3).to_string(index=False))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
