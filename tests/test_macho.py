"""The Mach-O reader against binaries built byte by byte in ``macho_builder``."""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from macho_builder import (
    CPU_SUBTYPE_ARM64E,
    CPU_SUBTYPE_ARMV7,
    CPU_SUBTYPE_X86_64_ALL,
    CPU_TYPE_ARM,
    CPU_TYPE_X86_64,
    fat,
    thin,
)
from preflight.ios.macho import MachOError, read_imports


def write(tmp_path: Path, data: bytes, name: str = "Binary") -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


def test_thin_arm64_lists_only_the_undefined_external_symbols(tmp_path: Path) -> None:
    binary = write(tmp_path, thin(imports=["_stat", "_objc_msgSend"], defined=["_main", "_run"]))
    imports = read_imports(binary)
    assert imports.architectures == ["arm64"]
    assert imports.symbols == {"_stat", "_objc_msgSend"}
    assert imports.selectors == set()


def test_selectors_come_from_the_objc_methname_section(tmp_path: Path) -> None:
    binary = write(tmp_path, thin(imports=[], selectors=["systemUptime", "init", "count"]))
    assert read_imports(binary).selectors == {"systemUptime", "init", "count"}


def test_fat_binary_unions_the_slices_and_names_each_architecture(tmp_path: Path) -> None:
    arm64 = thin(imports=["_stat", "_fstat"])
    arm64e = thin(imports=["_stat", "_lstat"], cpusubtype=CPU_SUBTYPE_ARM64E)
    x86 = thin(imports=["_statfs"], cputype=CPU_TYPE_X86_64, cpusubtype=CPU_SUBTYPE_X86_64_ALL)
    binary = write(tmp_path, fat([arm64, arm64e, x86]))
    imports = read_imports(binary)
    assert imports.architectures == ["arm64", "arm64e", "x86_64"]
    assert imports.symbols == {"_stat", "_fstat", "_lstat", "_statfs"}


def test_thirty_two_bit_big_endian_slice_is_read_too(tmp_path: Path) -> None:
    binary = write(
        tmp_path,
        thin(
            imports=["_mach_absolute_time"],
            selectors=["activeInputModes"],
            cputype=CPU_TYPE_ARM,
            cpusubtype=CPU_SUBTYPE_ARMV7,
            bits=32,
            byteorder=">",
        ),
    )
    imports = read_imports(binary)
    assert imports.architectures == ["armv7"]
    assert imports.symbols == {"_mach_absolute_time"}
    assert imports.selectors == {"activeInputModes"}


def test_unknown_cpu_is_named_by_number_not_rejected(tmp_path: Path) -> None:
    binary = write(tmp_path, thin(imports=["_stat"], cputype=18, cpusubtype=100))
    assert read_imports(binary).architectures == ["cputype 18 subtype 100"]


@pytest.mark.parametrize(
    ("data", "match"),
    [
        (b"\xcf\xfa\xed\xfe", "too short"),
        (b"not a mach-o file at all, just some text padding\n", "not a Mach-O file"),
        (thin(imports=["_stat"])[:60], "run past the end"),
        (struct.pack(">II", 0xCAFEBABE, 0) + b"\0" * 32, "lists 0 architectures"),
        (struct.pack(">II", 0xCAFEBABE, 1) + struct.pack(">iiIII", 0, 0, 4096, 8192, 14), "past"),
    ],
)
def test_malformed_input_raises_macho_error(tmp_path: Path, data: bytes, match: str) -> None:
    with pytest.raises(MachOError, match=match):
        read_imports(write(tmp_path, data))


def test_symbol_table_beyond_the_file_is_an_error_not_a_crash(tmp_path: Path) -> None:
    data = bytearray(thin(imports=["_stat"]))
    # The LC_SYMTAB command follows the 72-byte segment command after the 32-byte header;
    # its symoff field sits 8 bytes in. Point it far outside the file.
    symoff_at = 32 + 72 + 8
    struct.pack_into("<I", data, symoff_at, 1 << 30)
    with pytest.raises(MachOError, match="symbol table runs past"):
        read_imports(write(tmp_path, bytes(data)))


def test_missing_file_raises_oserror(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        read_imports(tmp_path / "nowhere")
