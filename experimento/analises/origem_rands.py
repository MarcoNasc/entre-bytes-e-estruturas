"""A dependência da origem dos programas legítimos (A49) se repete no RanDS? (A50). Ver ../DECISOES.md (A50).

A A49 mostrou, no dataset original, que os modelos perdem muito quando a origem dos legítimos (versão do linker) também
fica fora do treino. Lá, 4 versões de linker somam 94% dos legítimos. O RanDS tem 34.087 programas legítimos e 89
versões (as 4 mais comuns somam 59%). Só executáveis, sem DLL, com os filtros da A21.

O que já era conhecido antes de escrever este script (13/12/2026): a A49; a A26 (famílias nunca vistas no RanDS, com os
legítimos sorteados: AUC de 0,98 a 1,00); a contagem de linkers e de Rich headers por classe. Nenhum modelo tinha sido
treinado com origens separadas no RanDS.

Definido ANTES de rodar:
  Parte 1  famílias e origens nunca vistas, só RanDS. 5 repetições (seeds 42 a 46) x 5 partes; teste = parte k, validação
           = parte k+1, treino = as outras 3, com a mesma regra de sorteio da A49. Duas aproximações da origem:
             linker  versão completa do linker (major.minor), a mesma da A49
             rich    conjunto exato de ferramentas registrado no Rich header (pares produto e build). É uma marca mais
                     fina: quase identifica o ambiente de compilação. Sem Rich header válido, vale a versão do linker
           e, em cada uma, dois protocolos: origem e controle (mesmos ransomwares e mesmo número de legítimos por parte,
           sorteados sem olhar a origem).
           modelos       Random Forest com bytes, bytes alinhados, 41 campos e 35 campos (sem os de origem) e XGBoost
                         com 41 campos, nas duas aproximações; RNN e GRU com bytes só com o linker, pelo custo
           Dois protocolos extras, só nas árvores e descritivos, para o limite da A49 (ransomwares com o mesmo linker
           dos legítimos retirados continuam no treino e podem ensinar a associação inversa):
             sem_par   origem (linker), tirando do treino os ransomwares com os linkers dos legítimos do teste
             sorteio   origem (linker), tirando do treino o MESMO número de ransomwares, sorteados
  Parte 2  quantidade ou variedade? 20 repetições (seeds 42 a 61), árvores. Teste = parte 0 (famílias e linkers fora do
           treino). Treino com N legítimos, em partes iguais de K versões de linker, e N ransomwares (os mesmos em todas
           as células de mesmo N). N em 500, 1.000, 2.000 e 4.000; K em 1, 2, 4 e 8; células com N/K <= 500, para que
           todas as versões saiam do mesmo grupo (as que têm ao menos 500 legítimos). As versões são encaixadas: as de
           K = 2 incluem a de K = 1, e assim por diante. Medido também no MarauderMap + Goodware.
           Em cada repetição, regressão da métrica em log2(N) e log2(K): pontos por dobra de quantidade e de variedade
  Comparações, t pareado corrigido, acurácia balanceada e AUC, Holm em cada bloco (razão 0,20/0,60; em C4, 0,20/0,80):
    C1  linker, origem - controle: RNN, GRU, Random Forest com bytes e com campos (8 hipóteses)
    C2  linker, no protocolo origem: Random Forest com campos - Random Forest com bytes, - RNN e - GRU (6)
    C3  rich, origem - controle: Random Forest com bytes e com campos (4)
    C4  parte 2, efeito por dobra de variedade - de quantidade, teste do RanDS: os dois Random Forests (4)
  Leitura fixada: "a queda se repete" se, em acurácia balanceada, C1 for negativa e significativa nos dois Random
  Forests; nas redes, a conclusão é separada. Previsão: queda menor que a da A49, porque o treino vê mais origens.

Uso (a partir de experimento/, ambiente torch):
    python analises/origem_rands.py            # roda o que falta (árvores, parte 2, redes) e resume
    python analises/origem_rands.py --teste    # 1 rodada, 1 época, saída em parciais_teste/; só confere o código
    python analises/origem_rands.py --resumo   # só resume
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.alinhamento_pe import align  # noqa: E402
from analises.divisao_por_familia import N_FOLDS, SEEDS  # noqa: E402
from analises.origem_legitimos import assign_origin_folds  # noqa: E402
from analises.recorrentes_alinhadas import fit_predict as fit_network  # noqa: E402
from analises.teste_estatistico import ALPHA, corrected_paired_test, holm  # noqa: E402
from analises.testes_externos import ORIGIN_FIELDS, decode_fields_padded, load_external, test_sets  # noqa: E402
from analises.treino_ampliado_resumo import metrics  # noqa: E402
from analises.vieses_redes import TRAIN_CONFIG  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "origem_rands"
NETWORKS = ["RNN", "GRU"]
TREES = {"RF_BYTES": "BYTES", "RF_ALINHADO": "ALINHADO", "RF_CAMPOS": "CAMPOS", "RF_CAMPOS_SO": "CAMPOS_SO",
         "XGB_CAMPOS": "CAMPOS"}
GRID_MODELS = ["RF_BYTES", "RF_CAMPOS", "XGB_CAMPOS"]
GRID_SEEDS = list(range(42, 62))
SIZES, VARIETIES, PER_VERSION = [500, 1000, 2000, 4000], [1, 2, 4, 8], 500
CELLS = [(n, k) for n in SIZES for k in VARIETIES if n / k <= PER_VERSION]
RATIO, GRID_RATIO = 0.20 / 0.60, 0.20 / 0.80
METRICS = ["balanced_accuracy", "recall", "specificity", "auc"]


def rich_tools(row):
    """Pares (produto, build) do Rich header, sem as contagens, ou None se não houver um válido nos 1.024 bytes."""
    b = bytes(row)
    end = b.rfind(b"Rich", 0x40, min(int.from_bytes(b[60:64], "little"), len(b) - 4))
    if end < 0:
        return None
    key = int.from_bytes(b[end + 4:end + 8], "little")
    values = []
    for i in range(end - 4, 0x3F, -4):
        value = int.from_bytes(b[i:i + 4], "little") ^ key
        if value == 0x536E6144:  # "DanS", início do Rich header
            return tuple(sorted(set(values[::-1][3:][0::2])))  # 3 palavras de preenchimento; depois id, contagem, ...
        values.append(value)
    return None


def load():
    features, info = load_external()
    fields = np.load(EXPERIMENT_DIR / "data" / "processed" / "externos_campos.npy")
    columns = list(decode_fields_padded(features[:1]).columns)
    assert fields.shape == (len(features), len(columns))
    rands = np.flatnonzero((info.source == "rands") & info.label.isin([0, 1]))
    others = np.concatenate(test_sets(info)["outras_fontes"])
    keep = [i for i, c in enumerate(columns) if c not in ORIGIN_FIELDS]

    def matrices(i):
        return {"BYTES": features[i].astype(np.float32), "ALINHADO": align(features[i])[0], "CAMPOS": fields[i],
                "CAMPOS_SO": fields[i][:, keep]}

    labels = info.label.to_numpy()[rands].astype(np.int64)
    families = np.where(labels == 1, info.family.to_numpy()[rands].astype(str), "")
    assert (families[labels == 1] != "").all()
    linker = fields[rands, columns.index("linker")]
    tools = [rich_tools(row) for row in features[rands]]
    codes = pd.factorize(pd.Series([f"linker {v}" if t is None else repr(t) for t, v in zip(tools, linker)]))[0]
    print(f"RanDS: {(labels == 0).sum()} legítimos e {labels.sum()} ransomwares de {len(set(families)) - 1} famílias; "
          f"legítimos com Rich header válido: {np.mean([t is not None for t, y in zip(tools, labels) if y == 0]):.3f}; "
          f"origens entre os legítimos: {len(set(linker[labels == 0]))} (linker) e {len(set(codes[labels == 0]))} (rich)",
          flush=True)
    return {"x": features[rands], "m": matrices(rands), "y": labels, "families": families,
            "origin": {"linker": linker, "rich": codes}, "m_out": matrices(others),
            "y_out": info.label.to_numpy()[others].astype(np.int64)}


def make_tree(name, seed):
    if name.startswith("XGB"):
        return XGBClassifier(random_state=seed, n_jobs=-1, tree_method="hist")
    return RandomForestClassifier(n_estimators=500, random_state=seed, n_jobs=-1)


def save(path, out):
    assert all(np.isfinite(p).all() for p in out.values())
    temporary = path.with_name(path.stem + ".tmp.npz")
    np.savez_compressed(temporary, **out)
    temporary.replace(path)  # só fica com o nome final quando está completo


def rounds(d, proxy, seed, k):
    """{protocolo: (treino, validação, teste)} de uma rodada."""
    y, families, origin = d["y"], d["families"], d["origin"][proxy]
    result = {}
    for protocol, folds in assign_origin_folds(y, families, origin, seed).items():
        te, va = np.flatnonzero(folds == k), np.flatnonzero(folds == (k + 1) % N_FOLDS)
        tr = np.flatnonzero((folds != k) & (folds != (k + 1) % N_FOLDS))
        seen = np.r_[tr, va]
        assert not (set(families[seen]) & set(families[te])) - {""}, "família do teste no treino"
        if protocol == "origem":
            assert not set(origin[seen][y[seen] == 0]) & set(origin[te][y[te] == 0]), "origem do teste no treino"
        result[protocol] = (tr, va, te)
    assert (y[result["origem"][2]] == 0).sum() == (y[result["controle"][2]] == 0).sum()
    if proxy == "linker":  # as árvores não usam a validação, então basta tirar do treino
        tr, va, te = result["origem"]
        paired = (y[tr] == 1) & np.isin(origin[tr], np.unique(origin[te][y[te] == 0]))
        ransomware = np.flatnonzero(y[tr] == 1)
        drop = np.random.default_rng([seed, k, 50]).choice(ransomware, paired.sum(), replace=False)
        result["sem_par"], result["sorteio"] = (tr[~paired], va, te), (np.delete(tr, drop), va, te)
    return result


def run_trees(d, folder, args):
    for seed in SEEDS[:1] if args.teste else SEEDS:
        for proxy in ("linker", "rich"):
            for k in range(1 if args.teste else N_FOLDS):
                for protocol, (tr, _, te) in rounds(d, proxy, seed, k).items():
                    path = folder / f"arvores_{proxy}_{protocol}_{seed}_{k}.npz"
                    if path.exists():
                        continue
                    start, out = time.perf_counter(), {"te": te, "n_train_ransomware": d["y"][tr].sum()}
                    for name, representation in TREES.items():
                        x = d["m"][representation]
                        out[name] = make_tree(name, seed).fit(x[tr], d["y"][tr]).predict_proba(x[te])[:, 1].astype(np.float32)
                    save(path, out)
                    print(f"árvores {proxy} {protocol} {seed}-{k}: {time.perf_counter() - start:.0f} s", flush=True)


def run_networks(d, folder, args):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    config = dict(TRAIN_CONFIG, epochs=1) if args.teste else TRAIN_CONFIG
    print(f"redes em {device}", flush=True)
    for seed in SEEDS[:1] if args.teste else SEEDS:
        for k in range(1 if args.teste else N_FOLDS):
            parts = rounds(d, "linker", seed, k)
            for protocol in ("controle", "origem"):
                tr, va, te = parts[protocol]
                path = folder / f"redes_linker_{protocol}_{seed}_{k}.npz"
                if path.exists():
                    continue
                start, out = time.perf_counter(), {"te": te}
                for name in NETWORKS:
                    out[name] = fit_network(name.lower(), d["x"][tr], d["y"][tr], d["x"][va], d["y"][va], d["x"][te],
                                            seed, device, config).astype(np.float32)
                save(path, out)
                print(f"redes {protocol} {seed}-{k}: {time.perf_counter() - start:.0f} s", flush=True)


def run_grid(d, folder, args):
    y, linker = d["y"], d["origin"]["linker"]
    for seed in GRID_SEEDS[:1] if args.teste else GRID_SEEDS:
        path = folder / f"variedade_{seed}.csv"
        if path.exists():
            continue
        start, rows = time.perf_counter(), []
        folds = assign_origin_folds(y, d["families"], linker, seed)["origem"]
        te, pool = np.flatnonzero(folds == 0), np.flatnonzero(folds != 0)
        rng = np.random.default_rng([seed, 51])
        goodware, ransomware = pool[y[pool] == 0], rng.permutation(pool[y[pool] == 1])
        versions, counts = np.unique(linker[goodware], return_counts=True)
        chosen = rng.permutation(versions[counts >= PER_VERSION])[:max(VARIETIES)]
        assert len(chosen) == max(VARIETIES), f"só {len(chosen)} versões com {PER_VERSION} legítimos"
        files = {v: rng.permutation(goodware[linker[goodware] == v]) for v in chosen}
        for n, k in CELLS:
            # Quando N/K não é inteiro (500/8), as primeiras versões recebem um arquivo a mais.
            tr = np.concatenate([files[v][:n // k + (i < n % k)] for i, v in enumerate(chosen[:k])] + [ransomware[:n]])
            assert len(tr) == 2 * n and not set(tr) & set(te)
            for name in GRID_MODELS:
                x, x_out = d["m"][TREES[name]], d["m_out"][TREES[name]]
                model = make_tree(name, seed).fit(x[tr], y[tr])
                for test, xt, yt in (("rands", x[te], y[te]), ("outras_fontes", x_out, d["y_out"])):
                    rows.append({"seed": seed, "n": n, "k": k, "model": name, "test": test,
                                 **metrics(yt, model.predict_proba(xt)[:, 1])})
        pd.DataFrame(rows).to_csv(path, index=False)
        print(f"variedade {seed}: {time.perf_counter() - start:.0f} s", flush=True)


def compare(rows, block, metric, a, b, differences, ratio):
    rows.append({"bloco": block, "metric": metric, "a": a, "b": b, **corrected_paired_test(differences, ratio)})


def summarize(d):
    folder, y, linker = OUTPUT_DIR / "parciais", d["y"], d["origin"]["linker"]
    files = sorted(folder.glob("arvores_*.npz")) + sorted(folder.glob("redes_*.npz"))
    assert len(files) == 25 * (4 + 2 + 2), f"faltam rodadas: {len(files)} de 200"
    scores, errors = [], []
    for path in files:
        _, proxy, rest = path.stem.split("_", 2)
        protocol, seed, k = rest.rsplit("_", 2)
        data = np.load(path)
        te, yt = data["te"], y[data["te"]]
        for m in [f for f in data.files if f not in ("te", "n_train_ransomware")]:
            key = {"proxy": proxy, "protocol": protocol, "seed": int(seed), "model": m}
            scores.append({**key, "round": f"{seed}-{k}", "n_goodware": (yt == 0).sum(), "n_ransomware": yt.sum(),
                           **metrics(yt, data[m])})
            errors.append(pd.DataFrame({**key, "label": yt, "linker": linker[te], "family": d["families"][te],
                                        "flagged": data[m] >= 0.5}))
    scores, errors = pd.DataFrame(scores), pd.concat(errors, ignore_index=True)
    groups = ["proxy", "model", "protocol"]
    summary = scores.groupby(groups)[METRICS].agg(["mean", "std"])

    # Juntando as cinco partes, cada arquivo conta uma vez por repetição.
    pooled = errors.groupby(groups + ["seed", "label"]).flagged.mean().unstack("label")
    pooled = pd.DataFrame({"balanced_accuracy": (pooled[1] + 1 - pooled[0]) / 2, "recall": pooled[1],
                           "false_positive_rate": pooled[0]}).groupby(groups).mean()
    # Cada família e cada versão de linker com ao menos 20 arquivos com o mesmo peso.
    big_families = pd.Series(d["families"][y == 1]).value_counts().loc[lambda c: c >= 20].index
    big_linkers = pd.Series(linker[y == 0]).value_counts().loc[lambda c: c >= 20].index
    by_family = errors[(errors.label == 1) & errors.family.isin(big_families)]
    by_linker = errors[(errors.label == 0) & errors.linker.isin(big_linkers)]
    by_linker = by_linker.groupby(groups + ["linker"]).flagged.agg(["mean", "size"])
    macro = pd.DataFrame({"recall_por_familia": by_family.groupby(groups + ["family"]).flagged.mean().groupby(groups).mean(),
                          "falso_positivo_por_linker": by_linker["mean"].groupby(groups).mean(),
                          "linkers_com_mais_de_metade_acusada": (by_linker["mean"] > 0.5).groupby(groups).sum()})

    tests = []
    for metric in ("balanced_accuracy", "auc"):
        wide = scores.pivot(index="round", columns=["proxy", "protocol", "model"], values=metric)
        for m in ("RNN", "GRU", "RF_BYTES", "RF_CAMPOS"):
            compare(tests, "C1 linker, origem - controle", metric, m, "",
                    wide["linker"]["origem"][m] - wide["linker"]["controle"][m], RATIO)
        for b in ("RF_BYTES", "RNN", "GRU"):
            compare(tests, "C2 linker, no protocolo origem", metric, "RF_CAMPOS", b,
                    wide["linker"]["origem"]["RF_CAMPOS"] - wide["linker"]["origem"][b], RATIO)
        for m in ("RF_BYTES", "RF_CAMPOS"):
            compare(tests, "C3 rich, origem - controle", metric, m, "",
                    wide["rich"]["origem"][m] - wide["rich"]["controle"][m], RATIO)

    grid = pd.concat([pd.read_csv(folder / f"variedade_{s}.csv") for s in GRID_SEEDS], ignore_index=True)
    slopes = []
    for (seed, model, test), g in grid.groupby(["seed", "model", "test"]):
        design = np.column_stack([np.ones(len(g)), np.log2(g.n), np.log2(g.k)])
        for metric in METRICS:
            _, quantity, variety = np.linalg.lstsq(design, g[metric].to_numpy(), rcond=None)[0]
            slopes.append({"seed": seed, "model": model, "test": test, "metric": metric, "quantidade": quantity,
                           "variedade": variety})
    slopes = pd.DataFrame(slopes)
    for metric in ("balanced_accuracy", "auc"):
        for m in ("RF_BYTES", "RF_CAMPOS"):
            s = slopes[(slopes.model == m) & (slopes.metric == metric) & (slopes.test == "rands")]
            compare(tests, "C4 variedade - quantidade, por dobra", metric, m, "", s.variedade - s.quantidade, GRID_RATIO)
    tests = pd.DataFrame(tests).rename(columns={"seeds_a_better": "rounds_a_better"})
    tests["p_holm"] = tests.groupby("bloco").p_corrected.transform(lambda p: holm(p.to_numpy()))
    tests["significant"] = tests.p_holm < ALPHA
    cells = grid.groupby(["test", "model", "n", "k"])[METRICS].mean()
    effects = slopes.groupby(["test", "model", "metric"])[["quantidade", "variedade"]].agg(["mean", "std", lambda v: (v > 0).mean()])

    for name, table, index in (("metricas_por_rodada", scores, False), ("resumo", summary, True),
                               ("resumo_por_arquivo", pooled, True), ("resumo_por_grupo", macro, True),
                               ("falsos_positivos_por_linker", by_linker, True), ("comparacoes", tests, False),
                               ("variedade_celulas", cells, True), ("variedade_por_seed", slopes, False),
                               ("variedade_efeitos", effects, True)):
        table.to_csv(OUTPUT_DIR / f"{name}.csv", index=index)
    with pd.option_context("display.width", 250, "display.max_rows", 400, "display.max_columns", 40):
        print("\nMédia das 25 rodadas\n", summary.round(3))
        print("\nCada arquivo conta uma vez por repetição\n", pooled.round(3))
        print("\nCada família e cada linker (ao menos 20 arquivos) com o mesmo peso\n", macro.round(3))
        print("\nComparações\n", tests[["bloco", "metric", "a", "b", "mean_difference", "ci_low", "ci_high",
                                         "rounds_a_better", "p_corrected", "p_holm"]].round(4).to_string(index=False))
        print("\nQuantidade (n por classe) e variedade (k linkers)\n", cells.round(3))
        print("\nEfeito por dobra (média, desvio e fração das repetições acima de zero)\n", effects.round(4))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teste", action="store_true")
    parser.add_argument("--resumo", action="store_true")
    args = parser.parse_args()
    folder = OUTPUT_DIR / ("parciais_teste" if args.teste else "parciais")
    folder.mkdir(parents=True, exist_ok=True)
    d = load()
    if not args.resumo:
        run_trees(d, folder, args)
        run_grid(d, folder, args)
        run_networks(d, folder, args)
    if not args.teste:
        summarize(d)
        print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
