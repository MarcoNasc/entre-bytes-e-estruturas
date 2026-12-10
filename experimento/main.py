"""Compara redes de sequência (e modelos de referência) na detecção estática de ransomware.

Por padrão treina RNN, LSTM e GRU; --models também aceita irnn, bilstm, bigru e transformer.

Para cada seed: divide os dados (já sem duplicatas), treina cada modelo, avalia no
teste e, ao final, resume média e desvio-padrão entre as seeds.
Decisões e justificativas em DECISOES.md.

Reproduzir a configuração original (antes das correções):
    python main.py --no_dedup --representation scalar --chunk_size 1 --pooling mean \
        --max_grad_norm 0 --epochs 20 --patience 0 --seeds 42 --no_baselines
"""

import argparse
import random
import time
from pathlib import Path

import numpy as np
import torch

from src.baselines import run_baselines
from src.dataset import load_csv_dataset, make_dataloaders, split_dataset
from src.evaluate import choose_threshold, compute_metrics, predict_probabilities
from src.models import MODEL_NAMES, build_model, count_parameters
from src.save_results import save_json, save_metrics, save_training_history
from src.train import train_model

# Caminhos resolvidos a partir deste arquivo: o script roda de qualquer pasta.
EXPERIMENT_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_PATH = EXPERIMENT_DIR / "data" / "raw" / "pe_header_dataset" / "Ransomware_headers.csv"
DEFAULT_OUTPUT_DIR = EXPERIMENT_DIR / "results"


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def run_experiment(args):
    device = torch.device("cuda" if torch.cuda.is_available() and not args.cpu else "cpu")

    features, labels, data_report = load_csv_dataset(args.data_path, deduplicate=not args.no_dedup)
    if args.seq_bytes % args.chunk_size != 0:
        raise ValueError("--seq_bytes must be divisible by --chunk_size")

    print("Dataset loaded")
    for key, value in data_report.items():
        print(f"  {key}: {value}")
    print(f"Device: {device}")

    results, histories = [], {}

    for seed in args.seeds:
        set_seed(seed)
        split = split_dataset(features, labels, args.val_size, args.test_size, random_state=seed)
        print()
        print(f"=== Seed {seed} | train {len(split.y_train)} | val {len(split.y_val)} | test {len(split.y_test)} ===")

        if not args.no_baselines:
            for row in run_baselines(split, seed, args.seq_bytes):
                row["seed"] = seed
                results.append(row)
                print(f"{row['model']:>14}: acc {row['accuracy']:.4f} | f1 {row['f1']:.4f} | auc {row['auc']:.4f}")

        train_loader, val_loader, test_loader = make_dataloaders(
            split, args.batch_size, args.representation, args.seq_bytes, seed
        )

        for model_name in args.models:
            set_seed(seed)  # mesma inicialização para cada modelo dentro da seed
            model = build_model(
                model_name,
                seq_bytes=args.seq_bytes,
                representation=args.representation,
                embedding_dim=args.embedding_dim,
                chunk_size=args.chunk_size,
                hidden_size=args.hidden_size,
                num_layers=args.num_layers,
                dropout=args.dropout,
                pooling=args.pooling,
            )
            print(f"\nTraining {model_name.upper()} ({count_parameters(model)} parameters)")

            start = time.perf_counter()
            history, best_epoch = train_model(
                model,
                train_loader,
                val_loader,
                epochs=args.epochs,
                learning_rate=args.learning_rate,
                device=device,
                max_grad_norm=args.max_grad_norm,
                patience=args.patience,
                weight_decay=args.weight_decay,
                verbose=not args.quiet,
            )
            elapsed = time.perf_counter() - start

            threshold = 0.5
            if args.threshold == "val":
                val_labels, val_probabilities = predict_probabilities(model, val_loader, device)
                threshold = choose_threshold(val_labels, val_probabilities)

            test_labels, test_probabilities = predict_probabilities(model, test_loader, device)
            metrics = compute_metrics(test_labels, test_probabilities, threshold)
            metrics.update(
                {
                    "model": model_name.upper(),
                    "seed": seed,
                    "best_epoch": best_epoch,
                    "epochs_run": len(history),
                    "parameters": count_parameters(model),
                    "train_seconds": round(elapsed, 1),
                }
            )
            results.append(metrics)
            histories[(model_name.upper(), seed)] = history
            print(
                f"{model_name.upper()} test: acc {metrics['accuracy']:.4f} | f1 {metrics['f1']:.4f} "
                f"| auc {metrics['auc']:.4f} | best epoch {best_epoch}"
            )

    output_dir = Path(args.output_dir)
    metrics_path, json_path, summary_path, summary = save_metrics(results, output_dir)
    history_path = save_training_history(histories, output_dir)
    config_path = save_json({"args": vars(args), "data": data_report, "device": str(device)}, output_dir, "run_config.json")

    print()
    print("Summary (mean ± std over seeds)")
    for model_name, row in summary.iterrows():
        print(
            f"{model_name:>14}: acc {row['accuracy_mean']:.4f} ± {row['accuracy_std']:.4f} "
            f"| f1 {row['f1_mean']:.4f} ± {row['f1_std']:.4f} "
            f"| auc {row['auc_mean']:.4f} ± {row['auc_std']:.4f}"
        )
    print()
    for path in (metrics_path, json_path, summary_path, history_path, config_path):
        print(f"Saved: {path}")


def parse_args():
    parser = argparse.ArgumentParser(description="Compare sequence models for ransomware detection.")
    # Dados e saída
    parser.add_argument("--data_path", default=str(DEFAULT_DATA_PATH))
    parser.add_argument("--output_dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--no_dedup", action="store_true", help="Keep duplicate samples (not recommended).")
    parser.add_argument("--val_size", type=float, default=0.15)
    parser.add_argument("--test_size", type=float, default=0.15)
    parser.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    # Modelos
    parser.add_argument("--models", nargs="+", default=["rnn", "lstm", "gru"], choices=MODEL_NAMES)
    parser.add_argument("--no_baselines", action="store_true")
    parser.add_argument("--representation", choices=["embedding", "scalar"], default="embedding")
    parser.add_argument("--embedding_dim", type=int, default=8)
    parser.add_argument("--seq_bytes", type=int, default=1024, help="Use only the first N bytes.")
    parser.add_argument("--chunk_size", type=int, default=16, help="Bytes per recurrent step.")
    parser.add_argument("--pooling", choices=["last", "max", "mean"], default="mean")
    parser.add_argument("--hidden_size", type=int, default=64)
    parser.add_argument("--num_layers", type=int, default=1)
    parser.add_argument("--dropout", type=float, default=0.0)
    # Treino
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--patience", type=int, default=15, help="Early stopping patience; 0 disables it.")
    parser.add_argument("--batch_size", type=int, default=32)
    parser.add_argument("--learning_rate", type=float, default=0.001)
    parser.add_argument("--weight_decay", type=float, default=0.0)
    parser.add_argument("--max_grad_norm", type=float, default=1.0, help="Gradient clipping; 0 disables it.")
    # Avaliação
    parser.add_argument("--threshold", choices=["fixed", "val"], default="fixed",
                        help="fixed = 0.5; val = Youden threshold chosen on validation.")
    parser.add_argument("--cpu", action="store_true", help="Force training on CPU.")
    parser.add_argument("--quiet", action="store_true", help="Do not print every epoch.")
    return parser.parse_args()


if __name__ == "__main__":
    run_experiment(parse_args())
