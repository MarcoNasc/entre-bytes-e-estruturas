"""O RanDS corrige o ponto fraco em 64 bits? (A31) E juntar os campos com a CNN ajuda? (A32)
Ver ../DECISOES.md. Usa previsões já salvas; não treina nada.

Definido ANTES de rodar:
  A31  antes (só o original) x depois (original + RanDS), seeds 42 a 44, nos mesmos arquivos:
       ransomwares do MarauderMap (fora do treino) e teste de 15% do RanDS. Recortes: 32 e 64 bits,
       com e sem UPX e, no RanDS, compactado ou não. Medidas: ransomware detectado e, no RanDS,
       programa legítimo acusado
  A32  média simples das notas do Random Forest com campos e da Xception, limiar 0,5, contra cada um
       sozinho. Antes: seeds 42 a 61 (previsões de A21). Depois: seeds 42 a 44 (A24). Intervalo de 95%
       por bootstrap pareado das amostras nos conjuntos fixos. Também: quantos erros do Random Forest
       a Xception acerta

Uso (a partir de experimento/, ambiente torch, depois de treino_ampliado.py):
    python analises/recortes_e_combinacao.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.testes_externos import SEEDS as ALL_SEEDS, load_external  # noqa: E402
from analises.treino_ampliado import OLD_DIR, SEEDS, indices, load_pool, partial, plan, split_indices  # noqa: E402
from analises.treino_ampliado_resumo import metrics  # noqa: E402

OUTPUT_DIR = EXPERIMENT_DIR / "results" / "analises" / "recortes_e_combinacao"
MODELS = ["CAMPOS", "CAMPOS_SEM_ORIGEM", "RANDOM_FOREST", "XCEPTION", "CNN_PEQUENA", "CONV_LSTM",
          "GRU", "LSTM", "RNN"]
PAIR = ["CAMPOS", "XCEPTION"]
N_BOOTSTRAP = 2000


def subgroups(meta, runs, labels):
    _, info = load_external()
    first = int((meta.source == "original").sum())
    flags = {name: np.full(len(meta), np.nan) for name in ["is_64_bit", "upx", "packed"]}
    for name, column in flags.items():
        column[first:first + len(info)] = info[name].astype(float)
    cuts = [("32 bits", "is_64_bit", 0), ("64 bits", "is_64_bit", 1), ("sem UPX", "upx", 0), ("com UPX", "upx", 1),
            ("não compactado", "packed", 0), ("compactado", "packed", 1)]
    rows = []
    for model in MODELS:
        for phase, experiment in [("antes", "antes"), ("depois", "ampliado")]:
            for seed in SEEDS:
                p = np.load(partial(experiment, seed, model))
                tests = {"maraudermap": indices(meta, "maraudermap", 1), "rands": runs["ampliado", seed]["tests"]["rands"]}
                for set_name, i in tests.items():
                    for cut, flag, value in cuts:
                        if set_name == "maraudermap" and flag == "packed":
                            continue  # o MarauderMap não informa compactação para a maioria
                        j = i[flags[flag][i] == value]
                        ransom, legit = j[labels[j] == 1], j[labels[j] == 0]
                        rows.append({"model": model, "fase": phase, "seed": seed, "set": set_name, "recorte": cut,
                                     "ransomwares": len(ransom), "legitimos": len(legit),
                                     "detectado": (p[ransom] >= 0.5).mean() if len(ransom) else np.nan,
                                     "legitimo_acusado": (p[legit] >= 0.5).mean() if len(legit) else np.nan})
    return pd.DataFrame(rows)


def combination(meta, runs, labels):
    original = indices(meta, "original", 0, 1)
    first = len(original)
    external_rows = len(load_external()[1])
    fixed_after = {"outras_fontes": np.r_[indices(meta, "maraudermap", 1), indices(meta, "goodware_ds", 0)],
                   "2024": indices(meta, "2024", 0, 1)}
    fixed_before = {"rands": indices(meta, "rands", 0, 1), "outras_fontes": fixed_after["outras_fontes"]}

    def before(seed):
        """Previsões de A21 recolocadas nas posições do conjunto geral."""
        test = split_indices(original, labels, seed)[2]
        full = {}
        for model in PAIR:
            old = np.load(OLD_DIR / f"{seed}_{model}.npy")
            assert len(old) == len(test) + external_rows
            p = np.full(len(meta), np.nan)
            p[test], p[first:first + external_rows] = old[:len(test)], old[len(test):]
            full[model] = p
        return full, {"original": test, **fixed_before}

    def after(seed):
        full = {model: np.load(partial("ampliado", seed, model)) for model in PAIR}
        tests = runs["ampliado", seed]["tests"]
        return full, {"original": tests["original"], "rands": tests["rands"], **fixed_after}

    rows, intervals, rescued = [], [], []
    rng = np.random.default_rng(0)
    for phase, loader, seeds in [("antes", before, ALL_SEEDS), ("depois", after, SEEDS)]:
        stored = {}
        for seed in seeds:
            full, tests = loader(seed)
            full["COMBINACAO"] = (full["CAMPOS"] + full["XCEPTION"]) / 2
            for set_name, i in tests.items():
                assert all(np.isfinite(p[i]).all() for p in full.values())
                for model, p in full.items():
                    rows.append({"model": model, "fase": phase, "set": set_name, "seed": seed,
                                 **metrics(labels[i], p[i])})
                wrong = (full["CAMPOS"][i] >= 0.5) != (labels[i] == 1)
                right = (full["XCEPTION"][i] >= 0.5) == (labels[i] == 1)
                rescued.append({"fase": phase, "set": set_name, "seed": seed, "erros_campos": wrong.mean(),
                                "xception_acerta_desses": right[wrong].mean() if wrong.any() else np.nan})
                if set_name != "original" and not (phase == "depois" and set_name == "rands"):
                    for model, p in full.items():
                        stored.setdefault((set_name, model), []).append((p[i] >= 0.5) == (labels[i] == 1))
        for set_name in sorted({s for s, _ in stored}):
            i = fixed_before.get(set_name) if phase == "antes" else fixed_after[set_name]
            difference = np.mean(stored[set_name, "COMBINACAO"], axis=0) - np.mean(stored[set_name, "CAMPOS"], axis=0)
            ransom, legit = difference[labels[i] == 1], difference[labels[i] == 0]
            draws = [(rng.choice(ransom, len(ransom)).mean() + rng.choice(legit, len(legit)).mean()) / 2
                     for _ in range(N_BOOTSTRAP)]
            low, high = np.percentile(draws, [2.5, 97.5])
            intervals.append({"fase": phase, "set": set_name, "diferenca": (ransom.mean() + legit.mean()) / 2,
                              "ic_baixo": low, "ic_alto": high})
    return pd.DataFrame(rows), pd.DataFrame(intervals), pd.DataFrame(rescued)


def main():
    _, meta, _, _ = load_pool()
    runs, labels = plan(meta)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    cuts = subgroups(meta, runs, labels)
    scores, intervals, rescued = combination(meta, runs, labels)
    for name, table in {"a31_por_seed": cuts, "a32_por_seed": scores, "a32_intervalos": intervals,
                        "a32_erros": rescued}.items():
        table.to_csv(OUTPUT_DIR / f"{name}.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_rows", 300):
        mean = cuts.drop(columns="seed").groupby(["set", "recorte", "model", "fase"]).mean()
        print("== A31 amostras (média por seed)")
        print(mean.groupby(["set", "recorte"])[["ransomwares", "legitimos"]].first().round(0))
        print("\n== A31 ransomware detectado")
        print(mean.detectado.unstack(["model", "fase"]).T.round(2).to_string())
        print("\n== A31 legítimo acusado (RanDS)")
        print(mean.legitimo_acusado.unstack(["model", "fase"]).T.round(3).to_string())
        m = scores.drop(columns="seed").groupby(["fase", "set", "model"]).mean()
        print("\n== A32\n", m.round(3).to_string())
        print("\n== A32 diferença combinação - campos\n", intervals.round(4).to_string(index=False))
        print("\n== A32 erros\n", rescued.drop(columns="seed").groupby(["fase", "set"]).mean().round(3))


if __name__ == "__main__":
    main()
