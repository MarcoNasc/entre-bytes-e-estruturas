"""Quanto do desempenho depende de o modelo já conhecer a origem dos programas legítimos? (A49). Ver ../DECISOES.md (A49).

A A5 separa as famílias de ransomware entre treino e teste, mas sorteia os programas legítimos: componentes do
Windows compilados com o mesmo linker caem dos dois lados. A A2 mostrou um caso extremo (treino só com Windows).
Aqui a origem dos legítimos, aproximada pela versão completa do linker (major.minor), também fica inteira em uma parte.

O que já era conhecido antes de escrever este script (13/12/2026): uma verificação exploratória, com outro sorteio
das partes, mostrou o Random Forest com campos caindo de 0,957 para 0,622 e com bytes de 0,784 para 0,446, e árvores
de um só campo com cerca de 0,90 na mesma coleta. A direção do efeito nos dois Random Forests, portanto, NÃO é uma
previsão; as redes, os demais modelos, o controle de tamanho e os conjuntos externos não tinham sido vistos.

Definido ANTES de rodar:
  Parte 1  famílias e origens nunca vistas. 5 repetições (seeds 42 a 46) x 5 partes; teste = parte k, validação =
           parte k+1, treino = as outras 3. As partes dos ransomwares são as da A5 (assign_folds). Dois protocolos:
             origem    cada versão de linker dos legítimos fica inteira em uma parte (ordem sorteada, para a parte com
                       menos legítimos até então, a mesma regra das famílias)
             controle  os MESMOS ransomwares e o MESMO número de legítimos em cada parte, mas sorteados sem olhar o
                       linker. Separa o efeito da origem do efeito de o treino ter outro tamanho ou proporção
           modelos       RNN, LSTM, GRU e Random Forest com bytes; Random Forest com bytes alinhados (A39); Random
                         Forest com 41 campos e com 35 (sem os de origem); XGBoost com 41 campos. Nada é reajustado
           comparações   t pareado corrigido (razão 0,20/0,60), acurácia balanceada e AUC, Holm em cada bloco:
             C1  origem - controle, em RNN, GRU, Random Forest com bytes e Random Forest com campos (8 hipóteses)
             C2  no protocolo origem, Random Forest com campos - Random Forest com bytes, - RNN e - GRU (6)
           os demais modelos são descritivos
  Parte 2  um campo de cada vez (descritiva). Árvore de decisão (no mínimo 5 amostras por folha) com um só dos 41
           campos, nas 20 divisões (seeds 42 a 61), avaliada na mesma coleta, em 2024, no RanDS e no MarauderMap +
           Goodware. Todos os 41 campos são informados, não só os melhores
  Parte 3  cópias no espaço dos campos (descritiva). A D1 remove cabeçalhos idênticos em bytes; dois arquivos podem
           diferir só na data e no checksum. Fração do teste com um gêmeo no treino nos outros 39 campos, e acurácia
           balanceada do Random Forest com campos (previsões da A34) sem esses arquivos

Limite conhecido: há 19 versões de linker entre os legítimos e 4 delas somam 94% deles; as 25 rodadas repetem as
mesmas poucas origens, e o intervalo não cobre a incerteza de quais origens apareceriam em outra coleta.

Uso (a partir de experimento/, ambiente torch):
    python analises/origem_legitimos.py            # roda o que falta e resume
    python analises/origem_legitimos.py --teste    # 1 rodada, 1 época, saída em parciais_teste/; só confere o código
    python analises/origem_legitimos.py --resumo   # só resume a parte 1
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.alinhamento_pe import align, balanced_accuracy  # noqa: E402
from analises.divisao_por_familia import N_FOLDS, SEEDS, assign_folds, load_families  # noqa: E402
from analises.recorrentes_alinhadas import fit_predict as fit_network  # noqa: E402
from analises.teste_estatistico import ALPHA, corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import ORIGIN_FIELDS, decode_fields_padded, load_external, test_sets  # noqa: E402
from analises.treino_ampliado_resumo import metrics  # noqa: E402
from analises.vieses_redes import DATA_PATH, TRAIN_CONFIG  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "origem_legitimos"
TEST_TRAIN_RATIO = 0.20 / 0.60
SPLIT_SEEDS = list(range(42, 62))
PROTOCOLS = ["controle", "origem"]
NETWORKS = ["RNN", "LSTM", "GRU"]
TREES = {"RF_BYTES": "BYTES", "RF_ALINHADO": "ALINHADO", "RF_CAMPOS": "CAMPOS", "RF_CAMPOS_SO": "CAMPOS_SO",
         "XGB_CAMPOS": "CAMPOS"}
C1 = ["RNN", "GRU", "RF_BYTES", "RF_CAMPOS"]
C2 = [("RF_CAMPOS", "RF_BYTES"), ("RF_CAMPOS", "RNN"), ("RF_CAMPOS", "GRU")]


def assign_origin_folds(labels, families, linker, seed):
    """Parte (0 a 4) de cada amostra nos dois protocolos. Os ransomwares ficam nas partes da A5."""
    by_origin = assign_folds(labels, families, seed)["familia"].copy()
    rng = np.random.default_rng([seed, 49])
    goodware = np.flatnonzero(labels == 0)
    sizes = np.zeros(N_FOLDS, dtype=int)
    for version in rng.permutation(np.unique(linker[goodware])):
        members = goodware[linker[goodware] == version]
        fold = sizes.argmin()
        by_origin[members] = fold
        sizes[fold] += len(members)
    control = by_origin.copy()
    control[goodware] = rng.permutation(by_origin[goodware])
    return {"origem": by_origin, "controle": control}


def part_one(features, labels, families, fields, args):
    device = torch.device("cuda" if torch.cuda.is_available() and not args.teste else "cpu")
    train_config = dict(TRAIN_CONFIG, epochs=1) if args.teste else TRAIN_CONFIG
    linker = fields.linker.to_numpy()
    matrices = {"BYTES": features.astype(np.float32), "ALINHADO": align(features)[0],
                "CAMPOS": fields.to_numpy(), "CAMPOS_SO": fields.drop(columns=ORIGIN_FIELDS).to_numpy()}
    partial = OUTPUT_DIR / ("parciais_teste" if args.teste else "parciais")
    partial.mkdir(parents=True, exist_ok=True)
    print(f"dispositivo: {device}", flush=True)
    for seed in SEEDS[:1] if args.teste else SEEDS:
        for protocol, folds in assign_origin_folds(labels, families, linker, seed).items():
            for k in range(1 if args.teste else N_FOLDS):
                path = partial / f"{protocol}_{seed}_{k}.npz"
                if path.exists():
                    continue
                start = time.perf_counter()
                te = np.flatnonzero(folds == k)
                va = np.flatnonzero(folds == (k + 1) % N_FOLDS)
                tr = np.flatnonzero((folds != k) & (folds != (k + 1) % N_FOLDS))
                assert not (set(families[np.r_[tr, va]]) & set(families[te])) - {0}, "família do teste no treino"
                if protocol == "origem":
                    seen = np.r_[tr, va]
                    assert not set(linker[seen][labels[seen] == 0]) & set(linker[te][labels[te] == 0]), "linker no treino"
                out = {"te": te}
                for name, representation in TREES.items():
                    x = matrices[representation]
                    model = (XGBClassifier(random_state=seed, n_jobs=-1, tree_method="hist") if name.startswith("XGB")
                             else RandomForestClassifier(n_estimators=500, random_state=seed, n_jobs=-1))
                    out[name] = model.fit(x[tr], labels[tr]).predict_proba(x[te])[:, 1].astype(np.float32)
                for name in NETWORKS:
                    out[name] = fit_network(name.lower(), features[tr], labels[tr], features[va], labels[va],
                                            features[te], seed, device, train_config).astype(np.float32)
                assert all(np.isfinite(p).all() for p in out.values())
                temporary = path.with_name(path.stem + ".tmp.npz")
                np.savez_compressed(temporary, **out)
                temporary.replace(path)  # só fica com o nome final quando está completo
                print(f"{protocol} {seed}-{k}: {time.perf_counter() - start:.0f} s", flush=True)


def summarize(labels, families, fields):
    linker = fields.linker.to_numpy()
    rows, errors = [], []
    for protocol in PROTOCOLS:
        for seed in SEEDS:
            for k in range(N_FOLDS):
                data = np.load(OUTPUT_DIR / "parciais" / f"{protocol}_{seed}_{k}.npz")
                te = data["te"]
                y = labels[te]
                for m in data.files:
                    if m == "te":
                        continue
                    rows.append({"protocol": protocol, "round": f"{seed}-{k}", "seed": seed, "model": m,
                                 "n_goodware": int((y == 0).sum()), "n_ransomware": int(y.sum()), **metrics(y, data[m])})
                    errors.append(pd.DataFrame({"protocol": protocol, "seed": seed, "model": m, "label": y,
                                                "linker": linker[te], "flagged": data[m] >= 0.5}))
    scores, errors = pd.DataFrame(rows), pd.concat(errors, ignore_index=True)
    values = ["balanced_accuracy", "recall", "specificity", "auc"]
    summary = scores.groupby(["model", "protocol"])[values].agg(["mean", "std"])

    # Juntando as cinco partes, cada arquivo conta uma vez por repetição: a média não depende do tamanho das origens.
    pooled = errors.groupby(["model", "protocol", "seed", "label"]).flagged.mean().unstack("label")
    pooled = pd.DataFrame({"balanced_accuracy": (pooled[1] + 1 - pooled[0]) / 2, "recall": pooled[1],
                           "false_positive_rate": pooled[0]}).groupby(["model", "protocol"]).mean()

    goodware = errors[errors.label == 0]
    main_versions = pd.Series(linker[labels == 0]).value_counts().head(4).index
    group = goodware.linker.where(goodware.linker.isin(main_versions), -1.0)  # -1: demais versões
    by_linker = goodware.groupby([group, "model", "protocol"]).flagged.mean().unstack("protocol")

    tests = []
    for metric in ("balanced_accuracy", "auc"):
        wide = scores.pivot(index="round", columns=["protocol", "model"], values=metric)
        for m in C1:
            tests.append({"bloco": "C1 origem - controle", "metric": metric, "a": m, "b": "",
                          **corrected_paired_test(wide["origem"][m] - wide["controle"][m], TEST_TRAIN_RATIO)})
        for a, b in C2:
            tests.append({"bloco": "C2 no protocolo origem", "metric": metric, "a": a, "b": b,
                          **corrected_paired_test(wide["origem"][a] - wide["origem"][b], TEST_TRAIN_RATIO)})
    tests = pd.DataFrame(tests).rename(columns={"seeds_a_better": "rounds_a_better"})
    tests["p_holm"] = tests.groupby("bloco").p_corrected.transform(lambda p: holm(p.to_numpy()))
    tests["significant"] = tests.p_holm < ALPHA

    scores.to_csv(OUTPUT_DIR / "metricas_por_rodada.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    pooled.to_csv(OUTPUT_DIR / "resumo_por_arquivo.csv")
    by_linker.to_csv(OUTPUT_DIR / "falsos_positivos_por_linker.csv")
    tests.to_csv(OUTPUT_DIR / "comparacoes.csv", index=False)
    composition = pd.crosstab(linker, np.where(labels == 1, "ransomware", "goodware")).sort_values("goodware", ascending=False)
    composition.to_csv(OUTPUT_DIR / "linker_por_classe.csv")
    sizes = scores.drop_duplicates(["protocol", "round"]).groupby("protocol").n_goodware.agg(["min", "median", "max"])
    with pd.option_context("display.width", 250, "display.max_rows", 300, "display.max_columns", 40):
        print("\nMédia das 25 rodadas\n", summary.round(3))
        print("\nCada arquivo conta uma vez por repetição\n", pooled.round(3))
        print("\nLegítimos acusados, por versão do linker (-1: demais)\n", by_linker.round(3).unstack("model").T.unstack(0))
        print("\nComparações\n", tests[["bloco", "metric", "a", "b", "mean_difference", "ci_low", "ci_high",
                                         "rounds_a_better", "p_corrected", "p_holm"]].round(4).to_string(index=False))
        print("\nLegítimos por parte\n", sizes, "\n", composition.head(8))


def parts_two_and_three(features, labels, fields):
    x24, y24, _ = load_2024(features)
    x_ext, info = load_external()
    external, f24 = decode_fields_padded(x_ext), decode_fields_padded(x24)
    fixed = {name: np.concatenate(pair) for name, pair in test_sets(info).items()}
    y_ext = info.label.to_numpy()
    index = np.arange(len(labels)).reshape(-1, 1)
    kept = fields.drop(columns=["timestamp", "checksum"])
    twins = pd.factorize(pd.Series([row.tobytes() for row in kept.to_numpy()]))[0]
    single, duplicates = [], []
    for seed in SPLIT_SEEDS:
        split = split_dataset(index, labels, random_state=seed)
        tr, te = split.x_train[:, 0], split.x_test[:, 0]
        for c in fields.columns:
            tree = DecisionTreeClassifier(min_samples_leaf=5, random_state=seed).fit(fields[[c]].to_numpy()[tr], labels[tr])
            score = lambda table, y: balanced_accuracy(y, tree.predict_proba(table[[c]].to_numpy())[:, 1])  # noqa: E731
            single.append({"field": c, "seed": seed, "mesma_coleta": score(fields.iloc[te], labels[te]),
                           "2024": score(f24, y24),
                           **{name: score(external.iloc[i], y_ext[i]) for name, i in fixed.items()}})
        p = np.load(RESULTS / "boosting_robustez" / "parciais" / f"previsoes_{seed}.npz")["CAMPOS"][:len(te)]
        twin, y = np.isin(twins[te], twins[tr]), labels[te]
        duplicates.append({"seed": seed, "twin": twin.mean(), "twin_ransomware": twin[y == 1].mean(),
                           "twin_goodware": twin[y == 0].mean(), "all": balanced_accuracy(y, p),
                           "without_twins": balanced_accuracy(y[~twin], p[~twin])})
    single = pd.DataFrame(single).groupby("field").agg(["mean", "std"]).drop(columns="seed", level=0)
    single = single.sort_values(("mesma_coleta", "mean"), ascending=False)
    duplicates = pd.DataFrame(duplicates)
    single.to_csv(OUTPUT_DIR / "um_campo.csv")
    duplicates.to_csv(OUTPUT_DIR / "gemeos_em_campos.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_rows", 60):
        print("\nÁrvore com um só campo (acurácia balanceada)\n", single.round(3))
        print("\nGêmeos nos 39 campos sem data e checksum\n", duplicates.drop(columns="seed").agg(["mean", "std"]).round(3))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teste", action="store_true")
    parser.add_argument("--resumo", action="store_true")
    args = parser.parse_args()
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    families, fields = load_families(features, labels), decode_fields_padded(features)
    if not args.resumo:
        part_one(features, labels, families, fields, args)
    if args.teste:
        return
    summarize(labels, families, fields)
    if not args.resumo:
        parts_two_and_three(features, labels, fields)
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
