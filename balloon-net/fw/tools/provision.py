#!/usr/bin/env python3
"""Make the per-balloon provisioning page for an L1 board: id (u16) at 0x0803F800, HMAC key at +8.

    python3 fw/tools/provision.py 0x0102            -> fw/build/provision/balloon_0102.hex + key file
    STM32_Programmer_CLI -c port=SWD -d fw/build/provision/balloon_0102.hex     (after flashing l1.hex)

The key is printed once and written to balloon_<id>.key (keep it with the ground station: it signs
every command to this balloon). The build folder is git-ignored; never commit keys.
"""
import os
import secrets
import sys

BASE = 0x0803F800


def ihex(addr, data):
    out = []
    hi = addr >> 16
    rec = bytes([2, 0, 0, 4, hi >> 8, hi & 0xFF])
    out.append(":" + rec.hex().upper() + f"{(-sum(rec)) & 0xFF:02X}")
    for off in range(0, len(data), 16):
        chunk = data[off:off + 16]
        a = (addr + off) & 0xFFFF
        rec = bytes([len(chunk), a >> 8, a & 0xFF, 0]) + chunk
        out.append(":" + rec.hex().upper() + f"{(-sum(rec)) & 0xFF:02X}")
    out.append(":00000001FF")
    return "\n".join(out) + "\n"


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    bid = int(sys.argv[1], 0)
    if not 0 < bid < 0xFFFF:
        sys.exit("id must be 1..0xFFFE (0xFFFF is the broadcast address)")
    key = secrets.token_bytes(32)
    page = bid.to_bytes(2, "little") + b"\xff" * 6 + key   # 40 bytes; flash writes are 8-byte aligned
    d = os.path.join(os.path.dirname(__file__), "..", "build", "provision")
    os.makedirs(d, exist_ok=True)
    stem = os.path.join(d, f"balloon_{bid:04x}")
    with open(stem + ".hex", "w") as f:
        f.write(ihex(BASE, page))
    with open(stem + ".key", "w") as f:
        f.write(key.hex() + "\n")
    os.chmod(stem + ".key", 0o600)
    print(f"balloon {bid:#06x}: {stem}.hex (flash after l1.hex), key in {stem}.key")


if __name__ == "__main__":
    main()
