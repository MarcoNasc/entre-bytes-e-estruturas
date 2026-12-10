"""Monta os conjuntos de teste externos de A21 e A22 a partir de três fontes de outros grupos.

Fontes (ver ../DECISOES.md, A21):
  maraudermap   ransomwares do MarauderMap (ICSE 2024), 8 ZIPs baixados do Google Drive dos autores
  goodware_ds   programas legítimos do Goodware Dataset (Mendeley, DOI 10.17632/cv3v9szdn7.3)
  rands         ransomwares, programas legítimos e outros malwares do RanDS (DOI 10.1016/j.cose.2026.104909)

Rótulos: 1 ransomware, 0 legítimo, 2 outro malware (só do RanDS, usado em A22).

Filtros, iguais para todas as fontes e definidos antes de treinar qualquer modelo:
  1. PE válido: começa com MZ, tem a assinatura PE e o Magic (PE32 ou PE32+) dentro dos 1.024 bytes
  2. processador x86 ou x64
  3. só executáveis: arquivos com a marca de DLL no cabeçalho ficam de fora
  4. no RanDS, ransomware só das famílias com fonte conferida (familias_rands.csv, usar = sim) e
     outro malware só das famílias de OTHER_FAMILIES
  5. sem cabeçalhos que existem no dataset original ou no conjunto de 2024
  6. sem cabeçalhos repetidos; entre fontes, a cópia fica em maraudermap ou goodware_ds
  7. cabeçalho que aparece com dois rótulos diferentes é descartado por inteiro

Segurança: nenhuma amostra é extraída nem executada. De cada arquivo só se leem os primeiros 1.024
bytes, em memória. O Goodware Dataset vem num ZIP dentro de outro; o ZIP interno (ainda fechado e
protegido por senha) é copiado para uma pasta temporária e apagado no fim. As senhas são as que os
próprios autores publicam junto dos dados.

Uso (a partir de experimento/, ambiente torch):
    python analises/extrair_testes_externos.py "C:/caminho/Datasets_Ransonware"
Saídas em data/processed/ (fora do Git): externos_headers.npy, externos_metadados.csv,
externos_filtros.csv
"""

import shutil
import sys
import tempfile
import zipfile
import io
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = EXPERIMENT_DIR / "data" / "processed"
FAMILIES_CSV = EXPERIMENT_DIR / "analises" / "familias_rands.csv"
N_BYTES = 1024
COLUMNS = [str(i) for i in range(N_BYTES)]
MARAUDERMAP_PASSWORD = b"maraudermap"   # README do repositório THU-WingTecher/MarauderMap
GOODWARE_PASSWORD = b"Ben1gN@D$!?"      # descrição do dataset no Mendeley Data
RANDS_PASSWORD = b"infected"            # https://ran-ds.com/home
GOODWARE_ZIP = "Goodware Dataset used in Disarming Visualization-Based Approaches in Malware Detection Systems.zip"
# Outros malwares (A22): famílias que não são de ransomware. Tipo e fonte em familias_outros_malwares.csv.
OTHER_FAMILIES = ["Bladabindi", "Lumma", "XWorm", "Sality", "AsyncRAT", "Quasar", "Nanobot", "Ramnit", "AdLoad",
                  "Poison", "Vidar", "TrickBot", "DarkKomet", "RedLineStealer", "Magania", "Meterpreter",
                  "Dridex", "MyDoom", "NJRat"]
# Nomes diferentes da mesma família, somados nos resultados por família.
ALIASES = {"djvu": "stop", "crowti": "cryptowall", "zerber": "cerber", "dharma": "crysis", "crusis": "crysis",
           "troldesh": "shade", "crilock": "cryptolocker", "teerac": "torrentlocker", "samas": "samsam",
           "magni": "magniber", "basta": "blackbasta", "hakbit": "thanos", "njrat": "bladabindi"}


def parse_header(b):
    """(motivo de descarte ou "", é 64 bits, é DLL, tem seção UPX)."""
    if b[:2] != b"MZ":
        return "sem MZ", False, False, False
    pe = int.from_bytes(b[60:64], "little")
    if pe + 26 > N_BYTES or b[pe:pe + 4] != b"PE\0\0":
        return "sem cabeçalho PE nos 1.024 bytes", False, False, False
    machine = int.from_bytes(b[pe + 4:pe + 6], "little")
    magic = int.from_bytes(b[pe + 24:pe + 26], "little")
    if magic not in (0x10B, 0x20B):
        return "Magic inesperado", False, False, False
    if machine not in (0x14C, 0x8664):
        return "processador que não é x86 nem x64", False, False, False
    dll = bool(int.from_bytes(b[pe + 22:pe + 24], "little") & 0x2000)
    n_sections = int.from_bytes(b[pe + 6:pe + 8], "little")
    first = pe + 24 + int.from_bytes(b[pe + 20:pe + 22], "little")
    upx = any(b[first + 40 * i:first + 40 * i + 8].startswith(b"UPX") for i in range(min(n_sections, 96)))
    return "", magic == 0x20B, dll, upx


def read_prefix(archive, member, password):
    with archive.open(member, pwd=password) as handle:
        return handle.read(N_BYTES).ljust(N_BYTES, b"\0")


def read_maraudermap(folder):
    rows = []
    parts = sorted(folder.glob("MarauderMap-*.zip"))
    if len(parts) != 8:
        raise SystemExit(f"Esperava 8 partes do MarauderMap, achei {len(parts)}.")
    for part in parts:
        with zipfile.ZipFile(part) as outer:
            for info in outer.infolist():
                if info.is_dir():
                    continue
                inner = zipfile.ZipFile(io.BytesIO(outer.read(info)))
                member = next(m for m in inner.infolist() if not m.is_dir())
                rows.append(("maraudermap", 1, "", Path(info.filename).name[:64].lower(),
                             read_prefix(inner, member, MARAUDERMAP_PASSWORD)))
        print(f"  {part.name}: {len(rows)}", flush=True)
    return rows


def read_goodware(folder):
    rows = []
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "Goodware_DS.zip"
        with zipfile.ZipFile(folder / GOODWARE_ZIP) as outer:
            member = next(m for m in outer.infolist() if m.filename.endswith("Goodware_DS.zip"))
            with outer.open(member) as source, open(path, "wb") as target:
                shutil.copyfileobj(source, target, 1 << 22)
        with zipfile.ZipFile(path) as inner:
            for info in inner.infolist():
                if not info.is_dir():
                    rows.append(("goodware_ds", 0, "", Path(info.filename).name,
                                 read_prefix(inner, info, GOODWARE_PASSWORD)))
    return rows


_archive = None


def _open_archive(path):
    global _archive
    _archive = zipfile.ZipFile(path)


def _read_member(name):
    return read_prefix(_archive, name, RANDS_PASSWORD)


def read_rands(folder):
    path = folder / "RanDS_PE_Dataset.zip"
    with zipfile.ZipFile(path) as archive:
        ransomware = pd.read_csv(io.BytesIO(archive.read("Ransomware.csv", pwd=RANDS_PASSWORD)), low_memory=False)
        benign = pd.read_csv(io.BytesIO(archive.read("Benign.csv", pwd=RANDS_PASSWORD)), low_memory=False)
        present = set(archive.namelist())
    accepted = pd.read_csv(FAMILIES_CSV)
    accepted = set(accepted.familia[accepted.usar == "sim"].str.lower())
    others = {f.lower() for f in OTHER_FAMILIES}
    family = ransomware.Family.str.lower()
    ransomware["label"] = np.where(family.map(accepted.__contains__), 1,
                                   np.where(family.map(others.__contains__), 2, -1))
    benign["label"], benign["Family"] = 0, ""
    table = pd.concat([ransomware[ransomware.label >= 0], benign], ignore_index=True)
    table = table[table.Filepath.map(present.__contains__)].reset_index(drop=True)
    print(f"  RanDS: {len(table)} arquivos a ler", flush=True)
    with Pool(8, initializer=_open_archive, initargs=(path,)) as pool:
        headers = list(pool.imap(_read_member, table.Filepath, chunksize=64))
    return [("rands", int(label), name, sha.lower(), header) for label, name, sha, header in
            zip(table.label, table.Family, table.SHA256, headers)], table


def known_headers():
    """Cabeçalhos do dataset original (com duplicatas) e do conjunto de 2024."""
    seen = {}
    for name, path in [("original", EXPERIMENT_DIR / "data/raw/pe_header_dataset/Ransomware_headers.csv"),
                       ("2024", PROCESSED_DIR / "teste_2024_headers.csv")]:
        data = pd.read_csv(path)[COLUMNS].to_numpy(dtype=np.uint8)
        # Conjunto do Python: o isin do pandas não acha bytes que terminam em zero.
        seen[name] = {row.tobytes() for row in data}
    return seen


def build(rows, seen):
    table = pd.DataFrame(rows, columns=["source", "label", "family", "id", "header"])
    parsed = [parse_header(h) for h in table.header]
    table["reason"] = [p[0] for p in parsed]
    table["is_64_bit"] = [p[1] for p in parsed]
    table["is_dll"] = [p[2] for p in parsed]
    table["upx"] = [p[3] for p in parsed]
    table.loc[(table.reason == "") & table.is_dll, "reason"] = "DLL"
    for name, headers in seen.items():
        hit = np.array([h in headers for h in table.header])
        table.loc[(table.reason == "") & hit, "reason"] = f"já existe no conjunto {name}"

    # Dois rótulos para o mesmo cabeçalho: descarta todas as ocorrências.
    labels = {}
    for header, label, reason in zip(table.header, table.label, table.reason):
        if reason == "":
            labels.setdefault(header, set()).add(label)
    conflict = np.array([len(labels.get(h, ())) > 1 for h in table.header])
    table.loc[(table.reason == "") & conflict, "reason"] = "mesmo cabeçalho com rótulos diferentes"

    # Repetidos: a ordem das fontes decide qual cópia fica.
    order = table.source.map({"maraudermap": 0, "goodware_ds": 1, "rands": 2})
    kept = set()
    for i in order.sort_values(kind="stable").index:
        if table.reason[i] == "":
            if table.header[i] in kept:
                table.loc[i, "reason"] = "cabeçalho repetido"
            kept.add(table.header[i])
    return table


def main(folder):
    folder = Path(folder)
    print("Lendo MarauderMap", flush=True)
    rows = read_maraudermap(folder)
    print("Lendo Goodware Dataset", flush=True)
    rows += read_goodware(folder)
    print("Lendo RanDS", flush=True)
    rands_rows, rands_table = read_rands(folder)
    rows += rands_rows
    table = build(rows, known_headers())

    filters = table.assign(reason=table.reason.replace("", "MANTIDO")).groupby(
        ["source", "label", "reason"]).size().rename("arquivos").reset_index()
    final = table[table.reason == ""].reset_index(drop=True)
    lower = final.family.str.lower()
    final["family"] = lower.map(ALIASES).fillna(lower)
    extra = rands_table.assign(id=rands_table.SHA256.str.lower())[["id", "Year", "Packed"]]
    final = final.merge(extra.rename(columns={"Year": "year", "Packed": "packed"}), on="id", how="left")
    headers = np.frombuffer(b"".join(final.header), dtype=np.uint8).reshape(len(final), N_BYTES)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    np.save(PROCESSED_DIR / "externos_headers.npy", headers)
    final[["source", "label", "family", "id", "is_64_bit", "upx", "packed", "year"]].to_csv(
        PROCESSED_DIR / "externos_metadados.csv", index=False)
    filters.to_csv(PROCESSED_DIR / "externos_filtros.csv", index=False)
    print(filters.to_string(index=False))
    print("\nMantidos:\n", final.groupby(["source", "label"]).size().to_string())


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
