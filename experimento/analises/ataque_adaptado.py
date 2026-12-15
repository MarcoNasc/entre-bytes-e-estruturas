"""Um atacante que conhece a defesa da A23 ainda escapa? (A41). Ver ../DECISOES.md (A41).

A defesa da A23 zera, em toda entrada, os grupos de bytes que o ataque da A18 altera; por construção, aquele
ataque deixa de ter efeito. Um atacante que conheça a defesa mudaria outros bytes que o carregador do Windows
também ignora e que continuam na entrada do modelo. Este é o ataque adaptado que a A23 deixou em aberto.

Definido ANTES de rodar:
  grupos novos  (disjuntos dos seis da A18; o arquivo continua executável)
                tamanhos  SizeOfCode, SizeOfInitializedData e SizeOfUninitializedData (cabeçalho opcional
                          +4 a +16): informativos, o carregador não os usa
                versoes   versões do sistema operacional e da imagem (+40 a +48): ignoradas pelo carregador
                          (a versão do subsistema, que ele confere, fica de fora)
                folga     do fim da tabela de seções até SizeOfHeaders (no máximo o byte 1.024):
                          preenchimento do cabeçalho; quando há bound imports nessa área, apagá-los só faz o
                          carregador resolver as importações do modo normal
                tudo      os três juntos
  ataques       zerar; copiar de um programa legítimo do treino; melhor de 20 doadores (só "tudo"), como
                na A18, com o mesmo gerador por seed
  modelos       Random Forest com bytes e Random Forest com campos (500 árvores), em duas versões: sem
                defesa e com a defesa da A23 (os seis grupos da A18 zerados no treino e no teste)
  alvos         ransomwares do teste interno e do conjunto de 2024; seeds 42 a 61
  métricas      recall depois do ataque e taxa de evasão (detectados antes e não depois), como na A18
  leitura       descritiva, comparada com a A18: se o melhor de 20 derrubar o modelo defendido, a defesa
                da A23 só protege contra o ataque que ela conhece.

Uso (a partir de experimento/; só CPU):
    python analises/ataque_adaptado.py
"""

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.adulteracao_cabecalho import GROUPS as A18_GROUPS, N_DONORS, score, tamper as tamper_a18  # noqa: E402
from analises.teste_externo_2024 import load_external as load_2024  # noqa: E402
from analises.testes_externos import decode_fields_padded  # noqa: E402
from analises.vieses_redes import DATA_PATH  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402
from src.pe_fields import layout, u32  # noqa: E402

RESULTS = EXPERIMENT_DIR / "results" / "analises"
OUTPUT_DIR = RESULTS / "ataque_adaptado"
SEEDS = list(range(42, 62))
THREADS = 6
GROUPS = ["tamanhos", "versoes", "folga"]


def spans(b, group):
    at = layout(b)
    opt = at["optional"]
    if group == "tamanhos":
        return [(opt + 4, opt + 16)]
    if group == "versoes":
        return [(opt + 40, opt + 48)]
    if group == "folga":
        end = min(len(b), u32(b, opt + 60))
        return [(at["end"], end)] if at["end"] < end else []
    raise ValueError(group)


def tamper(sample, groups, donor=None):
    """Como tamper da A18: zera os trechos e, com doador, copia os trechos correspondentes dele."""
    result = sample.copy()
    for group in groups:
        target = spans(sample, group)
        source = spans(donor, group) if donor is not None else []
        for i, (start, end) in enumerate(target):
            result[start:end] = 0
            if i < len(source):
                s0, s1 = source[i]
                n = max(0, min(end - start, s1 - s0))
                result[start:start + n] = donor[s0:s0 + n]
    assert layout(result) == layout(sample)
    return result


def defend(x):
    return np.stack([tamper_a18(row, A18_GROUPS) for row in x])


def check_disjoint(x):
    """Os grupos novos não tocam nos bytes que a defesa zera: zerar os dois conjuntos em qualquer ordem dá o mesmo."""
    for row in x[:200]:
        a = tamper_a18(tamper(row, GROUPS), A18_GROUPS)
        b = tamper(tamper_a18(row, A18_GROUPS), GROUPS)
        assert (a == b).all()


def run_seed(seed, features, labels, x24, y24):
    split = split_dataset(features, labels, random_state=seed)
    xt, yt = split.x_train, split.y_train
    models = {}
    for defended in (False, True):
        base = defend(xt) if defended else xt
        tag = "_DEFESA" if defended else ""
        rf = RandomForestClassifier(n_estimators=500, random_state=seed, n_jobs=THREADS).fit(base, yt)
        rf_f = RandomForestClassifier(n_estimators=500, random_state=seed, n_jobs=THREADS).fit(
            decode_fields_padded(base).to_numpy(), yt)
        models["RF_BYTES" + tag] = (defended, lambda x, m=rf: m.predict_proba(x)[:, 1])
        models["RF_CAMPOS" + tag] = (defended, lambda x, m=rf_f: m.predict_proba(decode_fields_padded(x).to_numpy())[:, 1])

    def predict_all(x):
        defended_x = defend(x)
        return {name: f(defended_x if d else x) for name, (d, f) in models.items()}

    donors = split.x_train[split.y_train == 0]
    targets = {"interno": split.x_test[split.y_test == 1], "externo": x24[y24 == 1]}
    rng = np.random.default_rng(seed)
    frames = []
    for set_name, x in targets.items():
        clean = predict_all(x)

        def add(group, attack, probabilities):
            for m, p in probabilities.items():
                frames.append(pd.DataFrame({"seed": seed, "set": set_name, "model": m, "group": group,
                                            "attack": attack, "sample": np.arange(len(x)),
                                            "clean": clean[m], "probability": p}))

        add("nenhum", "nenhum", clean)
        for group in GROUPS + ["tudo"]:
            groups = GROUPS if group == "tudo" else [group]
            add(group, "zerar", predict_all(np.stack([tamper(row, groups) for row in x])))
            chosen = donors[rng.integers(0, len(donors), len(x))]
            add(group, "copiar", predict_all(np.stack([tamper(row, groups, d) for row, d in zip(x, chosen)])))
        best = {m: np.ones(len(x)) for m in models}
        for _ in range(N_DONORS):
            chosen = donors[rng.integers(0, len(donors), len(x))]
            p = predict_all(np.stack([tamper(row, GROUPS, d) for row, d in zip(x, chosen)]))
            for m in models:
                best[m] = np.minimum(best[m], p[m])
        add("tudo", "melhor_de_20", best)
    return pd.concat(frames, ignore_index=True)


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    partial = OUTPUT_DIR / "parciais"
    partial.mkdir(exist_ok=True)
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    x24, y24, _ = load_2024(features)
    check_disjoint(features[labels == 1])

    # Quanto cada grupo novo ocupa e quantos arquivos têm algo diferente de zero nele.
    sizes = []
    for g in GROUPS:
        n = [sum(e - s for s, e in spans(r, g)) for r in features]
        nonzero = [any(r[s:e].any() for s, e in spans(r, g)) for r in features]
        sizes.append({"grupo": g, "bytes_mediana": np.median(n), "bytes_max": max(n), "arquivos_com_conteudo": np.mean(nonzero)})
    sizes = pd.DataFrame(sizes)
    sizes.to_csv(OUTPUT_DIR / "tamanho_grupos.csv", index=False)
    print(sizes.round(3).to_string(index=False), flush=True)

    for seed in SEEDS:
        path = partial / f"{seed}.csv.gz"
        if path.exists():
            continue
        start = time.perf_counter()
        run_seed(seed, features, labels, x24, y24).to_csv(path, index=False)
        print(f"seed {seed}: {time.perf_counter() - start:.0f} s", flush=True)

    table = pd.concat([pd.read_csv(partial / f"{s}.csv.gz") for s in SEEDS], ignore_index=True)
    per_seed = table.groupby(["seed", "set", "model", "group", "attack"]).apply(score, include_groups=False).reset_index()
    summary = per_seed.groupby(["set", "model", "group", "attack"])[["recall", "evasion"]].mean().reset_index()
    per_seed.to_csv(OUTPUT_DIR / "metricas_por_seed.csv", index=False)
    summary.to_csv(OUTPUT_DIR / "resumo.csv", index=False)
    pd.set_option("display.width", 220)
    pd.set_option("display.max_rows", 200)
    print("\nRecall depois do ataque (média de 20 seeds):\n",
          summary.pivot_table(index=["set", "group", "attack"], columns="model", values="recall").round(3))
    print(f"\nSaídas em {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
