"""Extrai os 1.024 primeiros bytes das amostras de TESTE do dataset de 2024.

Fonte: Ransomware Combined Structural Feature Dataset (Moreira e Sales Jr., 2024),
DOI 10.17632/yzhcvn7sj5.3. Os CSVs de lá não trazem os bytes crus; aqui eles saem dos executáveis
e vão para um CSV no mesmo formato de Ransomware_headers.csv (ID, filename, GR, family, 0..1023).

Segurança: nada é gravado em disco nem executado. Os ZIPs internos são lidos em memória e, nos
ransomwares, só o começo de cada arquivo é decifrado, o bastante para obter 1.024 bytes.

Conferências (o script para se alguma falhar):
  1. o mesmo código, aplicado aos ZIPs de TREINO, reproduz os bytes de Ransomware_headers.csv
  2. campos lidos dos bytes extraídos do teste coincidem com header.csv, publicado pelos autores

Uso (a partir de experimento/; precisa do pacote cryptography):
    python analises/extrair_teste_2024.py "caminho/do/Ransomware Combined Structural Feature Dataset.zip"
"""

import hashlib
import io
import struct
import sys
import zipfile
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

EXPERIMENT_DIR = Path(__file__).resolve().parents[1]
ORIGINAL_CSV = EXPERIMENT_DIR / "data" / "raw" / "pe_header_dataset" / "Ransomware_headers.csv"
OUTPUT_PATH = EXPERIMENT_DIR / "data" / "processed" / "teste_2024_headers.csv"
ROOT = "Ransomware Combined Structural Feature Dataset/"
PASSWORD = b"DANGER"  # publicada em DANGER.txt, dentro do próprio dataset
N_BYTES = 1024
AES_METHOD = 99


def read_aes_prefix(raw, info, n_bytes):
    """Primeiros n_bytes de um arquivo cifrado com WinZip AES, sem decifrar o resto."""
    # O cabeçalho local tem tamanhos próprios de nome e campo extra.
    name_len, extra_len = struct.unpack("<HH", raw[info.header_offset + 26:info.header_offset + 30])
    start = info.header_offset + 30 + name_len + extra_len

    # Campo extra 0x9901: força da chave (1, 2 ou 3) e método de compressão real.
    extra, position = info.extra, 0
    strength = method = None
    while position + 4 <= len(extra):
        field, size = struct.unpack("<HH", extra[position:position + 4])
        if field == 0x9901:
            _, _, strength, method = struct.unpack("<H2sBH", extra[position + 4:position + 11])
        position += 4 + size
    if method not in (0, 8):
        raise ValueError(f"Método de compressão inesperado: {method}")
    key_len = {1: 16, 2: 24, 3: 32}[strength]
    salt_len = key_len // 2

    salt = raw[start:start + salt_len]
    keys = hashlib.pbkdf2_hmac("sha1", PASSWORD, salt, 1000, 2 * key_len + 2)
    if keys[-2:] != raw[start + salt_len:start + salt_len + 2]:
        raise ValueError("Senha incorreta.")
    data_start = start + salt_len + 2
    data_end = start + info.compress_size - 10  # os 10 últimos bytes são o código de autenticação

    # AES em modo contador, com contador little-endian que começa em 1.
    encryptor = Cipher(algorithms.AES(keys[:key_len]), modes.ECB()).encryptor()
    decompressor = zlib.decompressobj(-15) if method == 8 else None
    output, counter, position = b"", 1, data_start
    while len(output) < n_bytes and position < data_end:
        block = raw[position:min(position + 1024, data_end)]
        n_counters = -(-len(block) // 16)
        stream = encryptor.update(b"".join((counter + i).to_bytes(16, "little") for i in range(n_counters)))
        plain = bytes(a ^ b for a, b in zip(block, stream))
        # max_length evita descomprimir mais que o necessário.
        output += decompressor.decompress(plain, n_bytes - len(output)) if decompressor else plain
        counter += n_counters
        position += len(block)
    return output[:n_bytes]


def read_headers(outer, member):
    """{nome do arquivo: (1.024 bytes, pasta, SHA-256 ou None, tamanho)} de um ZIP interno."""
    raw = outer.read(ROOT + "Executable Files/" + member)
    inner = zipfile.ZipFile(io.BytesIO(raw))
    headers = {}
    for info in inner.infolist():
        if info.is_dir():
            continue
        parts = info.filename.split("/")
        if info.compress_type == AES_METHOD:
            data, sha256 = read_aes_prefix(raw, info, N_BYTES), parts[-1].lower()
        else:  # goodware, sem senha: dá para calcular o hash do arquivo inteiro em memória
            content = inner.read(info)
            data, sha256 = content[:N_BYTES], hashlib.sha256(content).hexdigest()
        if len(data) < N_BYTES:
            print(f"  aviso: {parts[-1]} tem só {len(data)} bytes; completado com zeros")
        if parts[-1] in headers:
            raise ValueError(f"Nome repetido: {parts[-1]}")
        headers[parts[-1]] = (data.ljust(N_BYTES, b"\0"), parts[-2], sha256, info.file_size)
    return headers


def check_training(outer):
    original = pd.read_csv(ORIGINAL_CSV)
    expected = original[[str(i) for i in range(N_BYTES)]].to_numpy(dtype=np.uint8)
    headers = {**read_headers(outer, "Goodware/Goodware_Training.zip"),
               **read_headers(outer, "Ransomware/Ransomware_Training.zip")}
    missing = [n for n in original["filename"] if n not in headers]
    different = [n for n, row in zip(original["filename"], expected)
                 if n in headers and headers[n][0] != row.tobytes()]
    print(f"Conferência 1 (treino): {len(original)} linhas, {len(missing)} sem arquivo, {len(different)} com bytes diferentes")
    if missing or different:
        raise SystemExit(f"Falhou. Exemplos: {missing[:3]} {different[:3]}")


def check_published_fields(table, published):
    """Compara campos lidos dos bytes extraídos com os publicados pelos autores."""
    x = table[[str(i) for i in range(N_BYTES)]].to_numpy(dtype=np.uint8)
    mismatches = 0
    for row, (_, p) in zip(x, published.iterrows()):
        b = row.tobytes()
        pe = struct.unpack_from("<I", b, 60)[0]
        values = {"e_lfanew": pe}
        if pe + 92 <= N_BYTES:
            values |= {
                "Machine": struct.unpack_from("<H", b, pe + 4)[0],
                "NumberOfSections": struct.unpack_from("<H", b, pe + 6)[0],
                "Magic": struct.unpack_from("<H", b, pe + 24)[0],
                "MajorLinkerVersion": b[pe + 26],
                "AddressOfEntryPoint": struct.unpack_from("<I", b, pe + 40)[0],
                "CheckSum": struct.unpack_from("<I", b, pe + 88)[0],
            }
        wrong = [k for k, v in values.items() if int(p[k]) != v]
        if wrong or len(values) == 1:
            print(f"  {p['filename'][:40]}: {wrong or 'cabeçalho PE fora dos 1.024 bytes'}")
        mismatches += bool(wrong)
    print(f"Conferência 2 (teste): {len(x)} amostras, {mismatches} com campo diferente de header.csv")
    if mismatches:
        raise SystemExit("Falhou.")


def main(zip_path):
    outer = zipfile.ZipFile(zip_path)
    check_training(outer)

    published = pd.read_csv(outer.open(ROOT + "CSVs/Individual/header.csv"))
    published = published[published["ID"].between(12000, 12999) | published["ID"].between(22000, 22999)]
    headers = {**read_headers(outer, "Goodware/Goodware_Test.zip"),
               **read_headers(outer, "Ransomware/Ransomware_Test.zip")}
    if set(published["filename"]) != set(headers):
        raise SystemExit(f"Nomes não coincidem: {sorted(set(published['filename']) ^ set(headers))[:6]}")

    rows = [headers[name] for name in published["filename"]]
    table = pd.DataFrame(np.array([np.frombuffer(r[0], dtype=np.uint8) for r in rows]),
                         columns=[str(i) for i in range(N_BYTES)])
    meta = published[["ID", "filename", "RG", "family"]].reset_index(drop=True).rename(columns={"RG": "GR"})
    table = pd.concat([meta, table], axis=1)
    check_published_fields(table, published)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUTPUT_PATH, index=False)
    # Pasta de origem (nome da família), hash e tamanho ficam à parte: não são entradas do modelo.
    extra = meta.assign(family_name=[r[1] if g else "" for r, g in zip(rows, meta["GR"])],
                        sha256=[r[2] for r in rows], file_size=[r[3] for r in rows])
    extra.to_csv(OUTPUT_PATH.with_name("teste_2024_metadados.csv"), index=False)
    print(f"Salvo: {OUTPUT_PATH} ({len(table)} linhas)")
    print(extra.groupby(["GR", "family", "family_name"]).size().to_string())


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
