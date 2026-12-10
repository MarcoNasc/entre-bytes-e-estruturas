import json
from pathlib import Path

import pandas as pd


SUMMARY_METRICS = ["accuracy", "balanced_accuracy", "precision", "recall", "f1", "auc"]


def save_metrics(results, output_dir):
    """Salva as métricas de cada (modelo, seed) e um resumo com média e desvio-padrão."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    metrics_path = output_path / "model_metrics.csv"
    json_path = output_path / "model_metrics.json"
    summary_path = output_path / "model_metrics_summary.csv"

    dataframe = pd.DataFrame(results)
    dataframe.to_csv(metrics_path, index=False)
    with json_path.open("w", encoding="utf-8") as file:
        json.dump(results, file, indent=2, default=str)

    summary = summarize(dataframe)
    summary.to_csv(summary_path)
    return metrics_path, json_path, summary_path, summary


def summarize(dataframe):
    grouped = dataframe.groupby("model", sort=False)[SUMMARY_METRICS]
    summary = grouped.agg(["mean", "std"])
    summary.columns = [f"{metric}_{stat}" for metric, stat in summary.columns]
    summary.insert(0, "runs", grouped.size())
    return summary


def save_training_history(histories, output_dir):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    rows = []
    for (model_name, seed), history in histories.items():
        for item in history:
            rows.append({"model": model_name, "seed": seed, **item})

    history_path = output_path / "training_history.csv"
    pd.DataFrame(rows).to_csv(history_path, index=False)
    return history_path


def save_json(data, output_dir, filename):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    path = output_path / filename
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, default=str)
    return path
