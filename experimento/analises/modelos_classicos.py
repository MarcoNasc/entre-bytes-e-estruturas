"""Outros modelos clássicos sobre os mesmos bytes e as mesmas divisões (A33). Ver ../DECISOES.md (A33).

Perguntas:
  1. Um modelo de árvores com boosting supera o Random Forest, que hoje é a referência das árvores?
     (Grinsztajn, Oyallon e Varoquaux, 2022, apontam o boosting como o mais forte em dados tabulares;
     Moreira, Moreira e Sales Jr., 2024, usam XGBoost.)
  2. Quanto do desempenho se explica por cabeçalhos quase iguais entre treino e teste? O vizinho mais
     próximo (1-NN), que só copia o rótulo do cabeçalho mais parecido do treino, mede essa memorização.

Definido ANTES de rodar:
  modelos      HIST_GB   HistGradientBoostingClassifier do scikit-learn, parâmetros padrão
               XGBOOST   XGBClassifier, parâmetros padrão (100 árvores, taxa 0,3, profundidade 6)
               KNN_1     1 vizinho; distância de Hamming (fração de posições diferentes), porque os
                         bytes são códigos e as quase-duplicatas são definidas por posições diferentes
               KNN_5     5 vizinhos, mesma distância; probabilidade = fração de ransomwares entre eles
               Nenhum ajuste de hiperparâmetros, como no Random Forest (D6); entrada: os 1.024 bytes
               (0 a 255) sem normalização, a mesma do Random Forest.
  fundação     (acrescentado depois da primeira rodada, com o mesmo protocolo) dois modelos tabulares
               pré-treinados em dados sintéticos, que recebem o treino como contexto, sem ajuste de pesos:
               TABPFN    TabPFNClassifier (pacote tabpfn; versão dos pesos registrada em DECISOES.md)
               TABICL    TabICLClassifier (pacote tabicl, licença BSD-3)
               Parâmetros padrão; GPU. Saídas em arquivos separados (parciais/*_tabicl_*.csv e *_tabpfn_*.csv).
  treino       só a parte de treino de cada divisão (como o Random Forest); a validação não é usada
  protocolos   mesma_coleta  seeds 42 a 61, divisão 70/15/15 do experimento principal; o mesmo
                             modelo é avaliado também no conjunto de 2024 (A9), no RanDS e no teste
                             MarauderMap-Goodware (A21)
               familias      5 repetições (seeds 42 a 46) da validação cruzada de 5 partes por família
                             (divisao_por_familia.py): 25 rodadas, treino em 3 partes
  comparação   cada modelo novo contra o RANDOM_FOREST e a GRU, com as previsões já salvas por
               testes_externos.py, teste_externo_2024.py e divisao_por_familia.py
  métricas     acurácia balanceada com limiar 0,5 e AUC
  testes       mesma coleta e famílias: t pareado com a correção de Nadeau e Bengio (2003) sobre a
               diferença de acurácia balanceada por divisão ou rodada, Holm dentro de cada protocolo.
               2024, RanDS e MarauderMap-Goodware: o teste é fixo e as seeds só mudam o treino, então
               a comparação é descritiva (média, desvio e em quantas seeds A > B).

Uso (a partir de experimento/, ambiente torch):
    python analises/modelos_classicos.py
Cada seed e cada repetição são salvas ao terminar; rodar de novo retoma do que falta.
"""

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.neighbors import NearestNeighbors
from xgboost import XGBClassifier

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.divisao_por_familia import N_FOLDS, assign_folds, load_families  # noqa: E402
from analises.teste_estatistico import corrected_paired_test, holm  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import load_external, test_sets  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "modelos_classicos"
RESULTS = EXPERIMENT_DIR / "results" / "analises"
SEEDS = list(range(42, 62))
FAMILY_SEEDS = [42, 43, 44, 45, 46]
CLASSIC = ["HIST_GB", "XGBOOST", "KNN_1", "KNN_5"]
FOUNDATION = ["TABPFN", "TABICL"]
NEW = CLASSIC + FOUNDATION
# prefixo do arquivo parcial -> modelos. Cada modelo de fundação tem o seu, para poder rodar e retomar
# um de cada vez (o TabPFN leva cerca de 4 vezes mais que o TabICL na previsão).
# O TabPFN roda em duas etapas: "tabpfn" (todos os testes menos o RanDS, ~1 h) e "tabpfn_rands"
# (só o RanDS, ~11 h). Cada amostra de teste é prevista independentemente das outras, então
# separar os conjuntos não muda as previsões.
ALL_GROUPS = {"": CLASSIC, "tabicl_": ["TABICL"], "tabpfn_": ["TABPFN"], "tabpfn_rands_": ["TABPFN"]}
# Uso: python -m analises.modelos_classicos [classicos] [tabicl] [tabpfn]  (sem argumentos: todos)
_chosen = [a.lower() for a in sys.argv[1:]]
GROUPS = {g: m for g, m in ALL_GROUPS.items()
          if not _chosen or (g.rstrip("_") or "classicos") in _chosen}
REFERENCES = ["RANDOM_FOREST", "GRU"]


def fit_predict_foundation(x_train, y_train, x_eval, seed, name):
    """Modelo de fundação tabular: o treino é o contexto; a previsão é feita em lotes."""
    if name == "TABPFN":
        from tabpfn import TabPFNClassifier
        model = TabPFNClassifier(device="cuda", random_state=seed)
    else:
        from tabicl import TabICLClassifier
        model = TabICLClassifier(device="cuda", random_state=seed)
    model.fit(x_train, y_train)
    return {name: np.concatenate([model.predict_proba(x_eval[i:i + 2000])[:, 1]
                                  for i in range(0, len(x_eval), 2000)])}


def fit_predict(x_train, y_train, x_eval, seed, group=""):
    """{modelo: probabilidades em x_eval}. Os vizinhos são calculados uma vez para k = 1 e k = 5."""
    if group:
        return fit_predict_foundation(x_train, y_train, x_eval, seed, ALL_GROUPS[group][0])
    out = {}
    gb = HistGradientBoostingClassifier(random_state=seed).fit(x_train, y_train)
    out["HIST_GB"] = gb.predict_proba(x_eval)[:, 1]
    xgb = XGBClassifier(random_state=seed, n_jobs=-1, tree_method="hist").fit(x_train, y_train)
    out["XGBOOST"] = xgb.predict_proba(x_eval)[:, 1]
    nn = NearestNeighbors(n_neighbors=5, metric="hamming", n_jobs=-1).fit(x_train)
    neighbors = np.concatenate([nn.kneighbors(x_eval[i:i + 5000], return_distance=False)
                                for i in range(0, len(x_eval), 5000)])
    out["KNN_1"] = y_train[neighbors[:, 0]].astype(float)
    out["KNN_5"] = y_train[neighbors].mean(axis=1)
    return out


def metrics_of(y, p):
    predicted = p >= 0.5
    ba = (predicted[y == 1].mean() + (1 - predicted[y == 0].mean())) / 2
    return ba, roc_auc_score(y, p)


def run_same_collection(features, labels, x24, y24, x_ext, info):
    """Treina na divisão de cada seed e avalia no teste interno, no conjunto de 2024 e nos externos."""
    partial = OUTPUT_DIR / "parciais"
    partial.mkdir(parents=True, exist_ok=True)
    sets = test_sets(info)
    ext_index = {name: np.concatenate(idx) for name, idx in sets.items()}
    ext_label = {name: np.r_[np.ones(len(idx[0])), np.zeros(len(idx[1]))].astype(int) for name, idx in sets.items()}
    rows = []
    for group, seed in [(g, s) for g in ALL_GROUPS for s in SEEDS]:
        path = partial / f"mesma_coleta_{group}{seed}.csv"
        if path.exists():  # reaproveita o que já rodou, de qualquer grupo
            rows.append(pd.read_csv(path))
            continue
        if group not in GROUPS:  # grupo não pedido nesta execução
            continue
        start = time.perf_counter()
        split = split_dataset(features, labels, random_state=seed)
        blocks = {"mesma_coleta": (split.x_test, split.y_test), "2024": (x24, y24)}
        blocks.update({name: (x_ext[ext_index[name]], ext_label[name]) for name in sets})
        if group == "tabpfn_":
            blocks.pop("rands")
        elif group == "tabpfn_rands_":
            blocks = {"rands": blocks["rands"]}
        x_eval = np.concatenate([b[0] for b in blocks.values()]).astype(float)
        probabilities = fit_predict(split.x_train.astype(float), split.y_train, x_eval, seed, group)
        frame, offset = [], 0
        for name, (_, y) in blocks.items():
            for model, p in probabilities.items():
                ba, auc = metrics_of(y, p[offset:offset + len(y)])
                frame.append({"protocol": name, "seed": seed, "model": model, "balanced_accuracy": ba, "auc": auc})
            offset += len(y)
        frame = pd.DataFrame(frame)
        frame.to_csv(path, index=False)
        rows.append(frame)
        print(f"seed {seed} {group or 'classicos'}: {time.perf_counter() - start:.0f} s", flush=True)
    return pd.concat(rows, ignore_index=True)


def run_families(features, labels, families):
    partial = OUTPUT_DIR / "parciais"
    rows = []
    for group, seed in [(g, s) for g in ALL_GROUPS if g != "tabpfn_rands_" for s in FAMILY_SEEDS]:
        path = partial / f"familias_{group}{seed}.csv"
        if path.exists():  # reaproveita o que já rodou, de qualquer grupo
            rows.append(pd.read_csv(path))
            continue
        if group not in GROUPS:  # grupo não pedido nesta execução
            continue
        folds = assign_folds(labels, families, seed)["familia"]
        frame = []
        for k in range(N_FOLDS):
            te = np.flatnonzero(folds == k)
            tr = np.flatnonzero((folds != k) & (folds != (k + 1) % N_FOLDS))
            probabilities = fit_predict(features[tr].astype(float), labels[tr], features[te].astype(float), seed, group)
            for model, p in probabilities.items():
                ba, auc = metrics_of(labels[te], p)
                frame.append({"protocol": "familias", "seed": seed, "fold": k, "model": model,
                              "balanced_accuracy": ba, "auc": auc})
        frame = pd.DataFrame(frame)
        frame.to_csv(path, index=False)
        rows.append(frame)
        print(f"famílias, repetição {seed} {group or 'classicos'} concluída", flush=True)
    return pd.concat(rows, ignore_index=True)


def reference_metrics(labels, families, info):
    """Random Forest e GRU com as previsões salvas pelas análises anteriores, nas mesmas divisões."""
    rows = []
    sets = test_sets(info)
    for seed in SEEDS:
        test = split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=seed).x_test[:, 0]
        for model in REFERENCES:
            p = np.load(RESULTS / "testes_externos" / "parciais" / f"{seed}_{model}.npy")
            internal, external = p[:len(test)], p[len(test):]
            ba, auc = metrics_of(labels[test], internal)
            rows.append({"protocol": "mesma_coleta", "seed": seed, "model": model, "balanced_accuracy": ba, "auc": auc})
            for name, (pos, neg) in sets.items():
                y = np.r_[np.ones(len(pos)), np.zeros(len(neg))].astype(int)
                ba, auc = metrics_of(y, np.r_[external[pos], external[neg]])
                rows.append({"protocol": name, "seed": seed, "model": model, "balanced_accuracy": ba, "auc": auc})
    p24 = pd.read_csv(RESULTS / "teste_externo_2024" / "previsoes.csv")
    for (seed, model), g in p24[(p24.set == "externo") & p24.model.isin(REFERENCES)].groupby(["seed", "model"]):
        ba, auc = metrics_of(g.label.to_numpy(), g.probability.to_numpy())
        rows.append({"protocol": "2024", "seed": seed, "model": model, "balanced_accuracy": ba, "auc": auc})
    fam = pd.read_csv(RESULTS / "divisao_por_familia" / "previsoes.csv")
    fam = fam[(fam.protocol == "familia") & fam.model.isin(REFERENCES)]
    for (seed, fold, model), g in fam.groupby(["seed", "fold", "model"]):
        ba, auc = metrics_of(g.label.to_numpy(), g.probability.to_numpy())
        rows.append({"protocol": "familias", "seed": seed, "fold": fold, "model": model,
                     "balanced_accuracy": ba, "auc": auc})
    return pd.DataFrame(rows)


def compare(table, n_test, n_train):
    """Testes pareados (mesma coleta e famílias) e comparação descritiva (conjuntos fixos)."""
    rows = []
    ratios = {"mesma_coleta": n_test / n_train, "familias": 1 / 3}
    for protocol, g in table.groupby("protocol"):
        key = ["seed", "fold"] if protocol == "familias" else ["seed"]
        wide = g.pivot_table(index=key, columns="model", values="balanced_accuracy")
        for a in [m for m in NEW if m in wide.columns]:
            for b in REFERENCES:
                d = (wide[a] - wide[b]).dropna().to_numpy()
                row = {"protocol": protocol, "a": a, "b": b, "rounds": len(d),
                       "mean_difference": d.mean(), "a_better": int((d > 0).sum())}
                if protocol in ratios:
                    test = corrected_paired_test(d, ratios[protocol])
                    row.update({k: test[k] for k in ["ci_low", "ci_high", "p_corrected"]})
                rows.append(row)
    result = pd.DataFrame(rows)
    # Holm separado por grupo: as 8 comparações dos clássicos foram fixadas antes dos modelos de fundação,
    # que entraram depois e formam outra família de 4 comparações.
    result["group"] = np.where(result.a.isin(FOUNDATION), "fundacao", "classicos")
    for protocol in ratios:
        for group in ["classicos", "fundacao"]:
            mask = (result.protocol == protocol) & (result.group == group)
            if mask.any():
                result.loc[mask, "p_holm"] = holm(result.loc[mask, "p_corrected"])
    return result


def main():
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    families = load_families(features, labels)
    x24, y24, _ = load_2024(features)
    x_ext, info = load_external()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    new = pd.concat([run_same_collection(features, labels, x24, y24, x_ext, info),
                     run_families(features, labels, families)], ignore_index=True)
    table = pd.concat([new, reference_metrics(labels, families, info)], ignore_index=True)
    table.to_csv(OUTPUT_DIR / "metricas_por_rodada.csv", index=False)

    summary = table.groupby(["protocol", "model"])[["balanced_accuracy", "auc"]].agg(["mean", "std"]).round(3)
    summary.to_csv(OUTPUT_DIR / "resumo.csv")
    split = split_dataset(features, labels, random_state=42)
    tests = compare(table, len(split.y_test), len(split.y_train))
    tests.round(4).to_csv(OUTPUT_DIR / "comparacoes.csv", index=False)

    pd.set_option("display.width", 200)
    print("\nAcurácia balanceada e AUC (média e desvio entre seeds ou rodadas)")
    print(summary.to_string())
    print("\nDiferença de acurácia balanceada, A - B (pontos = x100)")
    print(tests.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
