"""Registra o ambiente e os dados usados nos experimentos, para que outra pessoa refaça tudo com as mesmas versões.

Gera em ambiente/:
  conda_torch.yml, conda_base.yml   ambientes conda sem os números de build (portáveis entre máquinas)
  conda_torch_explicito.txt         lista explícita de pacotes do ambiente torch (mesma plataforma: win-64)
  pip_torch.txt                     pacotes instalados pelo pip no ambiente torch
  versoes.json                      Python, bibliotecas principais, CUDA, GPU e sistema
  dados_sha256.csv                  hash de cada arquivo de dados (CSV e NPY); dos executáveis, só a contagem,
                                    porque o próprio dataset traz a lista de SHA-256 (IDs_sha256sum.txt)

Uso (a partir de experimento/, ambiente torch):
    python registrar_ambiente.py
"""

import hashlib
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "ambiente"
DATA = HERE / "data"


def run(command):
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    OUT.mkdir(exist_ok=True)
    conda = shutil.which("conda") or str(Path(sys.base_prefix).parents[1] / "Scripts" / "conda.exe")
    for env in ["torch", "base"]:
        (OUT / f"conda_{env}.yml").write_text(run([conda, "env", "export", "-n", env, "--no-builds"]), encoding="utf-8")
    (OUT / "conda_torch_explicito.txt").write_text(run([conda, "list", "-n", "torch", "--explicit"]), encoding="utf-8")
    (OUT / "pip_torch.txt").write_text(run([sys.executable, "-m", "pip", "freeze"]), encoding="utf-8")

    versions = {"python": sys.version, "sistema": platform.platform(), "processador": platform.processor()}
    for name in ["numpy", "pandas", "scipy", "sklearn", "torch", "xgboost", "tabpfn", "tabicl"]:
        try:
            from importlib.metadata import version
            versions[name] = version("scikit-learn" if name == "sklearn" else name)
        except Exception:
            versions[name] = None
    try:
        import torch
        versions["cuda_do_torch"] = torch.version.cuda  # só lê a versão: não cria contexto na GPU
    except ImportError:
        pass
    gpu = run(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"]).strip().split(", ")
    versions["gpu"], versions["driver_nvidia"] = (gpu + [None, None])[:2]
    (OUT / "versoes.json").write_text(json.dumps(versions, indent=2, ensure_ascii=False), encoding="utf-8")

    rows = []
    for path in sorted(DATA.rglob("*")):
        if not path.is_file() or "Executable Files" in path.parts:
            continue
        rows.append({"arquivo": path.relative_to(HERE).as_posix(), "bytes": path.stat().st_size, "sha256": sha256(path)})
    executables = DATA / "raw" / "pe_header_dataset" / "Executable Files"
    for folder in sorted(p for p in executables.iterdir() if p.is_dir()) if executables.exists() else []:
        rows.append({"arquivo": folder.relative_to(HERE).as_posix() + "/",
                     "bytes": sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()),
                     "sha256": f"{sum(1 for f in folder.rglob('*') if f.is_file())} arquivo(s) compactado(s); hashes das amostras em IDs_sha256sum.txt"})
    pd.DataFrame(rows).to_csv(OUT / "dados_sha256.csv", index=False)
    print(f"Ambiente e {len(rows)} entradas de dados registrados em {OUT}")


if __name__ == "__main__":
    main()
