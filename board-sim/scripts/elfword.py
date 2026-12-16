"""Print one little-endian word from an ELF32 program image."""

import struct
import sys


def word_at(path: str, addr: int) -> int:
    data = open(path, "rb").read()
    if data[:4] != b"\x7fELF" or data[4] != 1:
        raise SystemExit("expected an ELF32 file")
    phoff = struct.unpack_from("<I", data, 28)[0]
    phentsize = struct.unpack_from("<H", data, 42)[0]
    phnum = struct.unpack_from("<H", data, 44)[0]
    for i in range(phnum):
        off = phoff + i * phentsize
        p_type, p_offset, p_vaddr, _paddr, p_filesz, _memsz, _flags, _align = struct.unpack_from(
            "<IIIIIIII", data, off
        )
        if p_type != 1:
            continue
        if p_vaddr <= addr < p_vaddr + p_filesz:
            return struct.unpack_from("<I", data, p_offset + (addr - p_vaddr))[0]
    raise SystemExit(f"no load segment contains {addr:#x}")


if __name__ == "__main__":
    print(f"{word_at(sys.argv[1], int(sys.argv[2], 0)):#010x}")
