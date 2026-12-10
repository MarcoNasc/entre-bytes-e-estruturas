"""Modelos de referência sobre os mesmos bytes e a mesma divisão. Ver ../DECISOES.md (D6).

Servem para responder à pergunta da banca: "um modelo convencional não faria o mesmo?"
"""

from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer

from src.evaluate import compute_metrics


def build_baselines(seed):
    return {
        # Sempre prevê a classe mais frequente do treino: o piso que qualquer modelo deve superar.
        "MAJORITY": DummyClassifier(strategy="most_frequent"),
        # Modelo linear sobre os bytes normalizados.
        "LOGREG": make_pipeline(
            FunctionTransformer(lambda x: x / 255.0),
            LogisticRegression(max_iter=5000),
        ),
        # Referência forte e comum na literatura de PE header (Moreira et al., 2023).
        "RANDOM_FOREST": RandomForestClassifier(n_estimators=500, random_state=seed, n_jobs=-1),
    }


def run_baselines(split, seed, seq_bytes=1024):
    """Treina só no conjunto de treino (como as redes) e avalia no teste com limiar 0,5."""
    results = []
    x_train = split.x_train[:, :seq_bytes].astype(float)
    x_test = split.x_test[:, :seq_bytes].astype(float)

    for name, model in build_baselines(seed).items():
        model.fit(x_train, split.y_train)
        probabilities = model.predict_proba(x_test)[:, 1]
        metrics = compute_metrics(split.y_test, probabilities)
        metrics.update({"model": name, "best_epoch": None, "parameters": None})
        results.append(metrics)
    return results
