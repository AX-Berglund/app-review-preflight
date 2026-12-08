"""Read what a Mach-O binary imports: undefined symbols and Objective-C selector names.

Pure Python over :mod:`struct`, no dependency. Handles thin and fat (universal) files,
32- and 64-bit slices, either byte order. Only the parts of the format this tool needs are
parsed: the header, ``LC_SYMTAB`` for the symbol and string tables, and the sections of
``LC_SEGMENT``/``LC_SEGMENT_64`` to find ``__objc_methname``. Anything malformed raises
:class:`MachOError` naming what failed, and the caller turns that into a warning.

Why the symbol table and not the dyld binding info: a linked binary keeps every symbol it
imports as an undefined external entry in ``LC_SYMTAB`` whether the fixups are classic
``LC_DYLD_INFO`` opcodes or iOS 15+ chained fixups, and ``strip`` leaves those entries
alone. Static libraries linked into an executable contribute their imports to the same
table, which is what makes them visible here when no bundle of theirs survives.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MH_MAGIC = 0xFEEDFACE
MH_CIGAM = 0xCEFAEDFE
MH_MAGIC_64 = 0xFEEDFACF
MH_CIGAM_64 = 0xCFFAEDFE
FAT_MAGIC = 0xCAFEBABE
FAT_CIGAM = 0xBEBAFECA
FAT_MAGIC_64 = 0xCAFEBABF
FAT_CIGAM_64 = 0xBFBAFECA

LC_SEGMENT = 0x1
LC_SYMTAB = 0x2
LC_SEGMENT_64 = 0x19

# nlist.n_type bits
N_STAB = 0xE0
N_TYPE = 0x0E
N_EXT = 0x01
N_UNDF = 0x00

CPU_ARCH_ABI64 = 0x01000000
CPU_ARCH_ABI64_32 = 0x02000000
CPU_TYPE_X86 = 7
CPU_TYPE_ARM = 12
CPU_SUBTYPE_MASK = 0x00FFFFFF

_ARCH_NAMES = {
    (CPU_TYPE_X86, 3): "i386",
    (CPU_TYPE_X86 | CPU_ARCH_ABI64, 3): "x86_64",
    (CPU_TYPE_X86 | CPU_ARCH_ABI64, 8): "x86_64h",
    (CPU_TYPE_ARM, 9): "armv7",
    (CPU_TYPE_ARM, 11): "armv7s",
    (CPU_TYPE_ARM, 12): "armv7k",
    (CPU_TYPE_ARM | CPU_ARCH_ABI64, 0): "arm64",
    (CPU_TYPE_ARM | CPU_ARCH_ABI64, 1): "arm64v8",
    (CPU_TYPE_ARM | CPU_ARCH_ABI64, 2): "arm64e",
    (CPU_TYPE_ARM | CPU_ARCH_ABI64_32, 1): "arm64_32",
}

_MAX_FAT_SLICES = 64
_METHNAME_SECTION = "__objc_methname"


class MachOError(ValueError):
    """The file is not a Mach-O binary this reader can parse."""


@dataclass(kw_only=True)
class MachOImports:
    """What one binary, all of its slices together, pulls in from outside itself."""

    path: Path
    architectures: list[str] = field(default_factory=list)
    symbols: set[str] = field(default_factory=set)
    selectors: set[str] = field(default_factory=set)


def read_imports(path: Path) -> MachOImports:
    """Return the undefined symbols and Objective-C selector names of the binary at ``path``.

    Raises :class:`MachOError` for anything that is not a well-formed Mach-O file and
    :class:`OSError` if the file cannot be read.
    """
    data = path.read_bytes()
    result = MachOImports(path=path)
    view = memoryview(data)
    for offset, size in _slices(data):
        arch, symbols, selectors = _read_slice(view[offset : offset + size])
        result.architectures.append(arch)
        result.symbols |= symbols
        result.selectors |= selectors
    return result


def _slices(data: bytes) -> list[tuple[int, int]]:
    """Return ``(offset, size)`` of every Mach-O slice in ``data``: one for a thin file."""
    if len(data) < 28:
        raise MachOError(f"{len(data)} bytes is too short for a Mach-O header")
    (magic_be,) = _unpack(">I", data, 0)
    if magic_be in (FAT_MAGIC, FAT_MAGIC_64, FAT_CIGAM, FAT_CIGAM_64):
        return _fat_slices(data, magic_be)
    (magic_le,) = _unpack("<I", data, 0)
    if magic_le in (MH_MAGIC, MH_MAGIC_64, MH_CIGAM, MH_CIGAM_64):
        return [(0, len(data))]
    raise MachOError(f"not a Mach-O file (magic {magic_be:#010x})")


def _fat_slices(data: bytes, magic_be: int) -> list[tuple[int, int]]:
    order = ">" if magic_be in (FAT_MAGIC, FAT_MAGIC_64) else "<"
    fmt = f"{order}iiQQII" if magic_be in (FAT_MAGIC_64, FAT_CIGAM_64) else f"{order}iiIII"
    (count,) = _unpack(f"{order}I", data, 4)
    if not 0 < count <= _MAX_FAT_SLICES:
        raise MachOError(f"fat header lists {count} architectures")
    size = struct.calcsize(fmt)
    slices: list[tuple[int, int]] = []
    for index in range(count):
        fields = _unpack(fmt, data, 8 + index * size)
        offset, length = int(fields[2]), int(fields[3])
        if length < 28 or offset + length > len(data):
            raise MachOError(
                f"fat slice {index} ({offset}+{length} bytes) runs past the end of the file"
            )
        slices.append((offset, length))
    return slices


def _read_slice(view: memoryview) -> tuple[str, set[str], set[str]]:
    (magic,) = _unpack("<I", view, 0)
    if magic in (MH_MAGIC, MH_MAGIC_64):
        order = "<"
    elif magic in (MH_CIGAM, MH_CIGAM_64):
        order = ">"
    else:
        raise MachOError(f"not a Mach-O slice (magic {magic:#010x})")
    is64 = magic in (MH_MAGIC_64, MH_CIGAM_64)
    _, cputype, cpusubtype, _, ncmds, sizeofcmds, _ = _unpack(f"{order}IiiIIII", view, 0)

    offset = 32 if is64 else 28
    end = offset + sizeofcmds
    if end > len(view):
        raise MachOError("load commands run past the end of the slice")
    symtab: tuple[int, ...] | None = None
    selectors: set[str] = set()
    for _ in range(ncmds):
        if offset + 8 > end:
            raise MachOError("load command table ends before the last command")
        cmd, cmdsize = _unpack(f"{order}II", view, offset)
        if cmdsize < 8 or offset + cmdsize > end:
            raise MachOError(f"load command at offset {offset} claims {cmdsize} bytes")
        if cmd == LC_SYMTAB:
            symtab = _unpack(f"{order}IIII", view, offset + 8)
        elif cmd == (LC_SEGMENT_64 if is64 else LC_SEGMENT):
            selectors |= _selector_names(view, offset + 8, order, is64)
        offset += cmdsize
    if symtab is None:
        raise MachOError("no symbol table (LC_SYMTAB)")

    arch = _ARCH_NAMES.get(
        (cputype, cpusubtype & CPU_SUBTYPE_MASK),
        f"cputype {cputype} subtype {cpusubtype & CPU_SUBTYPE_MASK}",
    )
    return arch, _undefined_symbols(view, order, is64, *symtab), selectors


def _selector_names(view: memoryview, offset: int, order: str, is64: bool) -> set[str]:
    """Selector names from the ``__objc_methname`` section of one segment, if it has one."""
    if is64:
        segment_fmt, section_fmt = f"{order}16sQQQQiiII", f"{order}16s16sQQIIIIIIII"
    else:
        segment_fmt, section_fmt = f"{order}16sIIIIiiII", f"{order}16s16sIIIIIIIII"
    nsects = int(_unpack(segment_fmt, view, offset)[7])
    position = offset + struct.calcsize(segment_fmt)
    names: set[str] = set()
    for _ in range(nsects):
        section = _unpack(section_fmt, view, position)
        position += struct.calcsize(section_fmt)
        if _cstring(section[0]) != _METHNAME_SECTION:
            continue
        size, data_offset = int(section[3]), int(section[4])
        if data_offset + size > len(view):
            raise MachOError(f"{_METHNAME_SECTION} section runs past the end of the slice")
        blob = bytes(view[data_offset : data_offset + size])
        names.update(part.decode("utf-8", "replace") for part in blob.split(b"\0") if part)
    return names


def _undefined_symbols(
    view: memoryview, order: str, is64: bool, symoff: int, nsyms: int, stroff: int, strsize: int
) -> set[str]:
    fmt = f"{order}IBBHQ" if is64 else f"{order}IBBHI"
    size = struct.calcsize(fmt)
    if symoff + nsyms * size > len(view):
        raise MachOError("symbol table runs past the end of the slice")
    if stroff + strsize > len(view):
        raise MachOError("string table runs past the end of the slice")
    strings = bytes(view[stroff : stroff + strsize])
    names: set[str] = set()
    for n_strx, n_type, _, _, _ in struct.iter_unpack(fmt, view[symoff : symoff + nsyms * size]):
        if n_type & N_STAB or (n_type & N_TYPE) != N_UNDF or not n_type & N_EXT or n_strx == 0:
            continue
        terminator = strings.find(b"\0", n_strx)
        if terminator < 0:
            raise MachOError(f"symbol name at string offset {n_strx} is not terminated")
        names.add(strings[n_strx:terminator].decode("utf-8", "replace"))
    return names


def _unpack(fmt: str, buffer: bytes | memoryview, offset: int) -> tuple[Any, ...]:
    try:
        return struct.unpack_from(fmt, buffer, offset)
    except struct.error as exc:
        raise MachOError(f"truncated at offset {offset}") from exc


def _cstring(raw: bytes) -> str:
    return raw.split(b"\0", 1)[0].decode("ascii", "replace")
