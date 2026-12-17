"""Reúne os dados das páginas interativas do site (docs/explore/). Usa as redes salvas da seed 42 e repete os dois Random
Forests da mesma seed, que precisam dar as previsões já gravadas.

Saídas em results/analises/site_modelos/:
  ataque.json   os 6 grupos de campos de A18, nas 64 combinações, copiados de 20 programas legítimos do treino:
                a probabilidade do ransomware de leituras.json, uma a uma, e a detecção em todos os ransomwares do teste
  jogo.json     10 arquivos do teste, sorteados com semente fixa, com os bytes, alguns campos e a resposta de cada modelo
  viagem.json   onde começam alguns campos nos dois arquivos de leituras.json

A adulteração é a mesma de adulteracao_cabecalho.py (A18) e acontece só em memória: nenhum executável é lido nem gravado.

Uso (a partir de experimento/, ambiente torch, depois de dados_site_modelos.py):
    python analises/dados_site_explore.py
"""

import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
import torch

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_DIR))

from analises.adulteracao_cabecalho import GROUPS, N_DONORS, spans, tamper  # noqa: E402
from analises.dados_site_modelos import OUTPUT_DIR, RESULTS, WEIGHTS_DIR, save_json, test_files  # noqa: E402
from analises.vieses_redes import DATA_PATH, MODEL_CONFIG  # noqa: E402
from src.baselines import build_baselines  # noqa: E402
from src.dataset import load_csv_dataset, split_dataset  # noqa: E402
from src.models import build_model  # noqa: E402
from src.pe_fields import byte_map, decode_fields, layout  # noqa: E402

SEED = 42
MODELS = ["RNN", "GRU", "RANDOM_FOREST", "CAMPOS"]
N_GAME = 10
GAME_SEED = 2026
GAME_FIELDS = ["timestamp", "linker", "n_secoes", "secoes_incomuns", "secoes_exec_e_gravavel", "size_of_image", "os_major",
               "checksum", "dll_characteristics", "rich", "dir_security", "dir_resource", "dir_debug"]
# Campos que a viagem acompanha, com o nome que têm em byte_map
JOURNEY_FIELDS = ["machine", "n_secoes", "timestamp", "linker", "size_of_code", "entry_point", "versão do sistema",
                  "size_of_image", "checksum", "subsystem", "dll_characteristics"]


def network(name):
    model = build_model(name, **MODEL_CONFIG)
    model.load_state_dict(torch.load(WEIGHTS_DIR / f"{SEED}_{name}.pt", map_location="cpu", weights_only=True))
    model.eval()

    def predict(x):
        with torch.no_grad():
            return np.concatenate([torch.sigmoid(model(torch.tensor(x[i:i + 4096].astype(np.int64)))).numpy()
                                   for i in range(0, len(x), 4096)])
    return predict


def predictors(features, labels, train):
    forest = build_baselines(SEED)["RANDOM_FOREST"].fit(features[train].astype(float), labels[train])
    fields = build_baselines(SEED)["RANDOM_FOREST"].fit(decode_fields(features[train]).to_numpy(), labels[train])
    return {"RNN": network("rnn"), "GRU": network("gru"),
            "RANDOM_FOREST": lambda x: forest.predict_proba(x.astype(float))[:, 1],
            "CAMPOS": lambda x: fields.predict_proba(decode_fields(x).to_numpy())[:, 1]}


def check_saved(models, features, test):
    """As previsões sem adulteração têm de repetir as da A21."""
    for name, predict in models.items():
        p, saved = predict(features[test]), np.load(RESULTS / "testes_externos" / "parciais" / f"{SEED}_{name}.npy")[:len(test)]
        assert ((p >= 0.5) == (saved >= 0.5)).all(), f"{name}: decisão diferente da previsão salva"
        assert np.abs(p - saved).max() < 0.005, f"{name}: diferença de {np.abs(p - saved).max():.4f}"


def attack(models, features, labels, train, test, example):
    """Combinação i: o bit k ligado copia o grupo k. O mesmo sorteio de 20 doadores vale para todas."""
    donors = features[np.random.default_rng(SEED).choice(train[labels[train] == 0], N_DONORS, replace=False)]
    targets = features[test][labels[test] == 1]
    me = int(np.flatnonzero((targets == example).all(axis=1))[0])
    out = {"seed": SEED, "ransomwares": len(targets), "grupos": GROUPS, "modelos": {m: {"arquivo": [], "media": [], "melhor": []} for m in MODELS},
           "trechos": {g: [[int(a), int(b)] for a, b in spans(example, g)] for g in GROUPS}}
    for code in range(2 ** len(GROUPS)):
        groups = [g for k, g in enumerate(GROUPS) if code >> k & 1]
        batch = np.stack([tamper(row, groups, d) for d in donors for row in targets]) if groups else targets
        for name, predict in models.items():
            p = predict(batch).reshape(-1, len(targets))          # (doadores, ransomwares)
            m = out["modelos"][name]
            m["arquivo"].append([round(float(v), 4) for v in (p[:, me] if groups else [p[0, me]])])
            m["media"].append(round(100 * float((p >= 0.5).mean()), 1))
            m["melhor"].append(round(100 * float((p.min(axis=0) >= 0.5).mean()), 1))
        print(f"combinação {code + 1}/64", flush=True) if code % 16 == 15 else None
    return out


def check_attack(out):
    """Ordem de grandeza: com tudo copiado, a rodada precisa estar perto da mesma rodada em A18 (os doadores são outros)."""
    saved = pd.read_csv(RESULTS / "adulteracao_cabecalho" / "metricas_por_seed.csv")
    saved = saved[(saved.seed == SEED) & (saved.set == "interno")].set_index(["model", "group", "attack"]).recall
    for name, m in out["modelos"].items():
        print(f"{name:14} sem ataque {m['media'][0]:5.1f} (A18 {100 * saved[name, 'nenhum', 'nenhum']:.1f})   "
              f"copiar tudo {m['media'][-1]:5.1f} (A18 {100 * saved[name, 'tudo', 'copiar']:.1f})   "
              f"melhor de 20 {m['melhor'][-1]:5.1f} (A18 {100 * saved[name, 'tudo', 'melhor_de_20']:.1f})")


def game(models, features, labels, test, shown):
    """10 arquivos do teste, sorteados sem olhar a classe nem a resposta dos modelos. Saem os dois que o site já mostra."""
    pool = np.array([i for i in test if i not in shown])
    chosen = np.random.default_rng(GAME_SEED).choice(pool, N_GAME, replace=False)
    fields, cnn = decode_fields(features[chosen]), network("cnn_pequena")
    answers = {**{n: p(features[chosen]) for n, p in models.items()}, "CNN_PEQUENA": cnn(features[chosen])}
    whole = {**{n: p(features[test]) for n, p in models.items()}, "CNN_PEQUENA": cnn(features[test])}
    return {"seed": SEED, "no_teste": len(test),
            "acerto_no_teste": {n: round(100 * float(((p >= 0.5) == labels[test]).mean()), 1) for n, p in whole.items()},
            "arquivos": [{"bytes": features[i].tobytes().hex(), "ransomware": int(labels[i]),
                          "regiao": "".join(str(int(r)) for r in byte_map(features[i])[0]),
                          "campos": {f: float(fields[f].iloc[k]) for f in GAME_FIELDS},
                          "modelos": {n: round(float(p[k]), 4) for n, p in answers.items()}} for k, i in enumerate(chosen)]}


def journey(files):
    out = {}
    for key, data in files.items():
        b = np.frombuffer(bytes.fromhex(data["bytes"]), dtype=np.uint8)
        names = byte_map(b)[1]
        out[key] = {"pe": int(layout(b)["pe"]), "campos": {f: [int(np.flatnonzero(names == f)[0]), int((names == f).sum())]
                                                         for f in JOURNEY_FIELDS}}
    return out


def main():
    features, labels, _ = load_csv_dataset(DATA_PATH, deduplicate=True)
    features = features.astype(np.uint8)
    files = json.loads((OUTPUT_DIR / "leituras.json").read_text(encoding="utf-8"))["arquivos"]
    test, position = test_files(features, labels, files)
    train = split_dataset(np.arange(len(labels)).reshape(-1, 1), labels, random_state=SEED).x_train[:, 0]
    models = predictors(features, labels, train)
    check_saved(models, features, test)
    result = attack(models, features, labels, train, test, features[test[position["ransomware"]]])
    check_attack(result)
    save_json("ataque.json", result)
    played = game(models, features, labels, test, {test[i] for i in position.values()})
    save_json("jogo.json", played)
    save_json("viagem.json", journey(files))
    for f in played["arquivos"]:
        print(f["ransomware"], f["modelos"], {k: v for k, v in f["campos"].items() if k in ("timestamp", "linker", "n_secoes")})
    for m in MODELS:
        a = result["modelos"][m]
        print(m, "arquivo, um grupo por vez (média dos doadores):", [round(float(np.mean(a["arquivo"][2 ** k])), 2) for k in range(6)],
              "tudo:", a["arquivo"][63])


if __name__ == "__main__":
    main()
