"""Build minimal Mach-O files in memory, so the tests own every byte they parse.

A thin binary here is a header, one ``__TEXT`` segment carrying an ``__objc_methname``
section when selectors are given, an ``LC_SYMTAB``, and the data they point at: the
selector strings, the ``nlist`` entries and the string table. It is enough for
``read_imports`` and for nothing else; ``otool`` would have complaints. The fat builder
puts the standard fat header over any number of such slices, page-aligned as ``lipo`` does.
"""

from __future__ import annotations

import struct
from collections.abc import Iterable, Sequence

MH_MAGIC = 0xFEEDFACE
MH_MAGIC_64 = 0xFEEDFACF
FAT_MAGIC = 0xCAFEBABE
MH_EXECUTE = 0x2
LC_SEGMENT = 0x1
LC_SYMTAB = 0x2
LC_SEGMENT_64 = 0x19
S_CSTRING_LITERALS = 0x2

CPU_TYPE_ARM = 0x0000000C
CPU_TYPE_ARM64 = 0x0100000C
CPU_TYPE_X86_64 = 0x01000007
CPU_SUBTYPE_ARM64_ALL = 0
CPU_SUBTYPE_ARM64E = 2
CPU_SUBTYPE_X86_64_ALL = 3
CPU_SUBTYPE_ARMV7 = 9

N_UNDF_EXT = 0x01  # undefined, external: an import
N_SECT_LOCAL = 0x0E  # defined in a section, local to the binary
N_SECT_EXT = 0x0F  # defined in a section, exported
N_FUN = 0x24  # a debugging symbol (stab), which a reader must ignore

_FAT_ALIGN = 14  # 2**14 = 16 KiB, the page size lipo aligns to on arm64


def thin(
    *,
    imports: Sequence[str],
    selectors: Sequence[str] = (),
    defined: Sequence[str] = ("_main",),
    cputype: int = CPU_TYPE_ARM64,
    cpusubtype: int = CPU_SUBTYPE_ARM64_ALL,
    bits: int = 64,
    byteorder: str = "<",
) -> bytes:
    """One Mach-O slice whose undefined symbols are exactly ``imports``.

    Also writes one local symbol and one stab so a reader that forgets to filter on
    ``n_type`` shows up in the tests. ``byteorder`` applies to every field including the
    magic, which is how a big-endian file looks to a little-endian reader.
    """
    is64 = bits == 64
    header_size = 32 if is64 else 28
    segment_size = 72 if is64 else 56
    section_size = 80 if is64 else 68
    nsects = 1 if selectors else 0
    sizeofcmds = segment_size + nsects * section_size + 24
    data_start = header_size + sizeofcmds

    methnames = b"".join(name.encode() + b"\0" for name in selectors)
    methname_offset = data_start
    symoff = _align(methname_offset + len(methnames), 8)

    strings = bytearray(b" \0")  # ld reserves index 0; the symbol names start after it
    entries: list[tuple[int, int, int, int, int]] = []

    def add(name: str, n_type: int, n_sect: int, n_value: int) -> None:
        entries.append((len(strings), n_type, n_sect, 0, n_value))
        strings.extend(name.encode() + b"\0")

    add("_local_helper", N_SECT_LOCAL, 1, 0x4000)
    add("_debug_only.c", N_FUN, 1, 0x4010)
    for name in defined:
        add(name, N_SECT_EXT, 1, 0x4020)
    for name in imports:
        add(name, N_UNDF_EXT, 0, 0)

    nlist_fmt = f"{byteorder}IBBHQ" if is64 else f"{byteorder}IBBHI"
    nlist = b"".join(struct.pack(nlist_fmt, *entry) for entry in entries)
    stroff = symoff + len(nlist)
    total = stroff + len(strings)

    header = struct.pack(
        f"{byteorder}IiiIIII",
        MH_MAGIC_64 if is64 else MH_MAGIC,
        cputype,
        cpusubtype,
        MH_EXECUTE,
        2,  # ncmds: the segment and the symbol table
        sizeofcmds,
        0,
    )
    if is64:
        header += struct.pack(f"{byteorder}I", 0)  # reserved

    if is64:
        segment = struct.pack(
            f"{byteorder}II16sQQQQiiII",
            LC_SEGMENT_64,
            segment_size + nsects * section_size,
            b"__TEXT",
            0x100000000,
            total,
            0,
            total,
            5,
            5,
            nsects,
            0,
        )
        section_fmt = f"{byteorder}16s16sQQIIIIIIII"
    else:
        segment = struct.pack(
            f"{byteorder}II16sIIIIiiII",
            LC_SEGMENT,
            segment_size + nsects * section_size,
            b"__TEXT",
            0x4000,
            total,
            0,
            total,
            5,
            5,
            nsects,
            0,
        )
        section_fmt = f"{byteorder}16s16sIIIIIIIII"
    if selectors:
        segment += struct.pack(
            section_fmt,
            b"__objc_methname",
            b"__TEXT",
            0x8000,
            len(methnames),
            methname_offset,
            0,
            0,
            0,
            S_CSTRING_LITERALS,
            0,
            0,
            *([0] if is64 else []),
        )
    symtab = struct.pack(
        f"{byteorder}IIIIII", LC_SYMTAB, 24, symoff, len(entries), stroff, len(strings)
    )

    out = bytearray(header + segment + symtab)
    assert len(out) == data_start
    out += methnames
    out += b"\0" * (symoff - len(out))
    out += nlist
    out += strings
    assert len(out) == total
    return bytes(out)


def fat(slices: Iterable[bytes]) -> bytes:
    """A universal binary over ``slices``, each produced by :func:`thin`."""
    slices = list(slices)
    header = bytearray(struct.pack(">II", FAT_MAGIC, len(slices)))
    body = bytearray()
    offset = _align(8 + 20 * len(slices), 2**_FAT_ALIGN)
    for data in slices:
        (magic,) = struct.unpack_from("<I", data, 0)
        order = "<" if magic in (MH_MAGIC, MH_MAGIC_64) else ">"
        cputype, cpusubtype = struct.unpack_from(f"{order}ii", data, 4)
        header += struct.pack(">iiIII", cputype, cpusubtype, offset, len(data), _FAT_ALIGN)
        body += b"\0" * (offset - 8 - 20 * len(slices) - len(body))
        body += data
        offset = _align(offset + len(data), 2**_FAT_ALIGN)
    header += b"\0" * (len(header) - 8 - 20 * len(slices))
    return bytes(header + body)


def _align(value: int, boundary: int) -> int:
    return (value + boundary - 1) // boundary * boundary
