"""Campos do cabeçalho PE lidos dos 1.024 primeiros bytes. Ver ../DECISOES.md (A11 e A12).

Duas visões dos mesmos bytes:
  decode_fields   uma tabela com 41 campos interpretados por arquivo (entrada do Random Forest de A11)
  byte_map        o nome do campo e da região que ocupam cada uma das 1.024 posições de um arquivo

A segunda existe porque o início do cabeçalho PE varia (e_lfanew): a mesma posição do vetor pode
conter campos diferentes em arquivos diferentes.

Mesma leitura da seção 6 de analises/exploracao_dados.ipynb (especificação "PE Format", Microsoft).
"""

import numpy as np
import pandas as pd

DIRECTORIES = ["export", "import", "resource", "exception", "security", "reloc", "debug", "architecture",
               "globalptr", "tls", "load_config", "bound_import", "iat", "delay_import", "clr"]
STANDARD_SECTIONS = {".text", ".rdata", ".data", ".rsrc", ".reloc", ".pdata", ".idata", ".tls", ".bss", ".CRT",
                     ".edata", "CODE", "DATA", "BSS", ".gfids", ".00cfg", ".didat"}
DANS = int.from_bytes(b"DanS", "little")
EXECUTABLE_AND_WRITABLE = 0xA0000000

REGIONS = ["Cabeçalho DOS", "Stub DOS e Rich header", "Assinatura PE e COFF", "Cabeçalho opcional",
           "Diretórios de dados", "Tabela de seções", "Após a tabela de seções"]


def u16(b, o):
    return int(b[o]) | int(b[o + 1]) << 8


def u32(b, o):
    return int.from_bytes(b[o:o + 4].tobytes(), "little")


def u64(b, o):
    return int.from_bytes(b[o:o + 8].tobytes(), "little")


def layout(b):
    """Onde começa cada parte do cabeçalho neste arquivo."""
    pe = u32(b, 0x3C)
    if b[pe:pe + 4].tobytes() != b"PE\0\0":
        raise ValueError("Assinatura PE não encontrada dentro dos 1.024 bytes.")
    coff, optional = pe + 4, pe + 24
    is64 = u16(b, optional) == 0x20B
    sections = optional + u16(b, coff + 16)
    n_sections = u16(b, coff + 2)
    return {"pe": pe, "coff": coff, "optional": optional, "is64": is64,
            "directories": optional + (112 if is64 else 96), "sections": sections, "n_sections": n_sections,
            "end": sections + 40 * n_sections}


def rich_header(b, pe):
    """(início, fim, número de entradas) do Rich header, ou None. Fica entre o stub e a assinatura PE."""
    position = b[:pe].tobytes().find(b"Rich", 0x40)
    if position < 0:
        return None
    key = u32(b, position + 4)
    for start in range(0x80, position, 4):
        if u32(b, start) ^ key == DANS:
            return start, position + 8, (position - start - 16) // 8
    return position, position + 8, 0


def decode_row(b):
    at = layout(b)
    coff, opt = at["coff"], at["optional"]
    stub = b[:at["pe"]].tobytes()
    rich = rich_header(b, at["pe"])
    names, rwx = [], 0
    for i in range(at["n_sections"]):
        s = at["sections"] + 40 * i
        names.append(b[s:s + 8].tobytes().rstrip(b"\0").decode("latin-1"))
        rwx += (u32(b, s + 36) & EXECUTABLE_AND_WRITABLE) == EXECUTABLE_AND_WRITABLE
    fields = {
        "e_lfanew": at["pe"],
        "machine": u16(b, coff),
        "n_secoes": at["n_sections"],
        "timestamp": u32(b, coff + 4),
        "tam_cab_opcional": u16(b, coff + 16),
        "characteristics": u16(b, coff + 18),
        "magic": u16(b, opt),
        "linker": float(f"{b[opt + 2]}.{b[opt + 3]:02d}"),
        "linker_major": int(b[opt + 2]),
        "size_of_code": u32(b, opt + 4),
        "entry_point": u32(b, opt + 16),
        "image_base": u64(b, opt + 24) if at["is64"] else u32(b, opt + 28),
        "section_alignment": u32(b, opt + 32),
        "file_alignment": u32(b, opt + 36),
        "os_major": u16(b, opt + 40),
        "subsystem_major": u16(b, opt + 48),
        "size_of_image": u32(b, opt + 56),
        "size_of_headers": u32(b, opt + 60),
        "checksum": u32(b, opt + 64),
        "subsystem": u16(b, opt + 68),
        "dll_characteristics": u16(b, opt + 70),
        "rich": rich is not None,
        "rich_entradas": rich[2] if rich else 0,
        "secoes_exec_e_gravavel": rwx,
        "secoes_incomuns": sum(n not in STANDARD_SECTIONS for n in names),
        "stub_borland": (b"This program must be run under Win32" in stub
                         and b"This program cannot be run in DOS mode" not in stub),
    }
    # Diretório presente: tamanho diferente de zero na tabela de diretórios.
    for i, name in enumerate(DIRECTORIES):
        fields[f"dir_{name}"] = u32(b, at["directories"] + 8 * i + 4) > 0
    return fields


def decode_fields(features):
    """Tabela (amostras x 41 campos), tudo numérico."""
    return pd.DataFrame([decode_row(b) for b in features]).astype(float)


def byte_map(b):
    """Para cada posição do vetor: índice da região (em REGIONS) e nome do campo."""
    at = layout(b)
    region = np.full(len(b), 6)
    field = np.full(len(b), "após as seções", dtype=object)

    def mark(start, size, r, name):
        region[start:start + size] = r
        field[start:start + size] = name

    mark(0, 60, 0, "cabeçalho DOS")
    mark(60, 4, 0, "e_lfanew")
    mark(64, at["pe"] - 64, 1, "stub DOS")
    rich = rich_header(b, at["pe"])
    if rich:
        mark(rich[0], rich[1] - rich[0], 1, "Rich header")

    c = at["coff"]
    mark(at["pe"], 4, 2, "assinatura PE")
    for offset, size, name in [(0, 2, "machine"), (2, 2, "n_secoes"), (4, 4, "timestamp"), (8, 8, "tabela de símbolos"),
                               (16, 2, "tam_cab_opcional"), (18, 2, "characteristics")]:
        mark(c + offset, size, 2, name)

    o, is64 = at["optional"], at["is64"]
    mark(o, at["sections"] - o, 3, "outros do cabeçalho opcional")
    for offset, size, name in [
        (0, 2, "magic"), (2, 2, "linker"), (4, 4, "size_of_code"), (8, 4, "size_of_initialized_data"),
        (12, 4, "size_of_uninitialized_data"), (16, 4, "entry_point"), (20, 4, "base_of_code"),
        (24, 8, "image_base") if is64 else (28, 4, "image_base"),
        (32, 4, "section_alignment"), (36, 4, "file_alignment"), (40, 4, "versão do sistema"),
        (44, 4, "versão da imagem"), (48, 4, "versão do subsistema"), (56, 4, "size_of_image"),
        (60, 4, "size_of_headers"), (64, 4, "checksum"), (68, 2, "subsystem"), (70, 2, "dll_characteristics"),
        (72, 32 if is64 else 16, "pilha e heap"),
    ]:
        mark(o + offset, size, 3, name)
    d = at["directories"]
    mark(d, at["sections"] - d, 4, "diretório reservado")
    for i, name in enumerate(DIRECTORIES):
        if d + 8 * i + 8 <= at["sections"]:
            mark(d + 8 * i, 8, 4, f"diretório {name}")

    for i in range(at["n_sections"]):
        s = at["sections"] + 40 * i
        for offset, size, name in [(0, 8, "nome"), (8, 4, "tamanho virtual"), (12, 4, "endereço virtual"),
                                   (16, 4, "tamanho no disco"), (20, 4, "posição no disco"),
                                   (24, 12, "realocações e linhas"), (36, 4, "permissões")]:
            mark(s + offset, size, 5, f"seção {i + 1}: {name}")
    return region, field
