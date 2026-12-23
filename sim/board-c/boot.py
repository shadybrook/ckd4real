#!/usr/bin/env python3
"""Boot the QUADFC_F722 firmware ELF on the QFC-C virtual board in Renode and judge the result.

    python3 sim/board-c/boot.py [--elf PATH] [--seconds 2]

Pass: flash words match the ELF, main -> tasksInit -> scheduler hooks fire, the firmware's own
detection records the ICM-42688-P (detectedSensors[GYRO] == GYRO_ICM42688P) and the BMP581 on I2C1
(detectedSensors[BARO] == BARO_BMP581), the firmware sends the
flash JEDEC-ID command (0x9F) on SPI2, and HardFault_Handler is never entered. Full flash
identification is recorded but tool-limited (LIMITS.md).
Evidence: evidence/board-c/virtual-boot/{boot.resc, renode.log, result.json}.
"""
import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.join(ROOT, "sim/board-c")
OUT = os.path.join(ROOT, "evidence/board-c/virtual-boot")
BF = os.path.expanduser("~/100xDevs/flight-computer/ckd4real/board-sim/third-party/betaflight")
NM = BF + "/tools/arm-gnu-toolchain-13.3.rel1-darwin-arm64-arm-none-eabi/bin/arm-none-eabi-nm"
RENODE = os.path.expanduser("~/100xDevs/flight-computer/ckd4real/board-sim/third-party/Renode.app/Contents/MacOS/renode")
GYRO_ICM42605, GYRO_ICM42688P = 12, 13          # gyroHardware_e in drivers/accgyro/accgyro.h (pinned commit)
SENSOR_INDEX_BARO = 2                            # sensors/sensors.h
BARO_BMP580, BARO_BMP581 = 11, 12                # baroSensor_e in sensors/barometer.h


def symbols(elf):
    s = {}
    for line in subprocess.run([NM, "-S", elf], capture_output=True, text=True).stdout.splitlines():
        p = line.split()
        if len(p) == 4:
            s[p[3]] = (int(p[0], 16), int(p[1], 16))
    return s


def elf_word(elf, addr):
    """Read a 32-bit word at a load address from the ELF program headers."""
    data = open(elf, "rb").read()
    phoff, = struct.unpack_from("<I", data, 0x1C)
    phentsize, phnum = struct.unpack_from("<HH", data, 0x2A)
    for i in range(phnum):
        typ, off, vaddr, paddr, filesz = struct.unpack_from("<IIIII", data, phoff + i * phentsize)
        if typ == 1 and paddr <= addr < paddr + filesz:
            return struct.unpack_from("<I", data, off + addr - paddr)[0]
    return None


def main():
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--elf", default=BF + "/obj/main/betaflight_STM32F722_QUADFC_F722.elf")
    ap.add_argument("--seconds", type=float, default=2.0)
    ap.add_argument("--repl", default=os.path.join(HERE, "qfc-c.repl"))
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    OUT = a.out or OUT
    os.makedirs(OUT, exist_ok=True)
    elf = os.path.join(OUT, "quadfc_f722.elf")
    shutil.copy(a.elf, elf)
    sym = symbols(elf)
    need = ["main", "tasksInit", "scheduler", "HardFault_Handler", "detectedSensors", "flashDevice.lto_priv.0"]
    missing = [n for n in need if n not in sym]
    if missing:
        sys.exit("symbols missing from ELF: %s" % missing)
    fd_addr, fd_size = sym["flashDevice.lto_priv.0"]
    w0, w1 = elf_word(elf, 0x08000000), elf_word(elf, 0x08008000)
    resc = os.path.join(OUT, "boot.resc")
    lines = [
        "include @%s/Icm42688Spi.cs" % HERE,
        "include @%s/W25q128Spi.cs" % HERE,
        "include @%s/Bmp581I2c.cs" % HERE,
        'mach create "qfc-c"',
        "machine LoadPlatformDescription @%s" % a.repl,
        "sysbus LoadELF @%s" % elf,
        "cpu VectorTableOffset 0x08000000",
        'log "MARK W0"', "sysbus ReadDoubleWord 0x08000000",
        'log "MARK W1"', "sysbus ReadDoubleWord 0x08008000",
    ]
    for name in ("main", "tasksInit", "scheduler", "HardFault_Handler"):
        addr = sym[name][0] & ~1
        lines.append('cpu AddHook 0x%08x "self.InfoLog(\'HIT %s\'); self.RemoveHooksAt(0x%08x)"' % (addr, name, addr))
    lines += ['emulation RunFor "%g"' % a.seconds, 'log "MARK SENS"',
              "sysbus ReadByte 0x%08x" % sym["detectedSensors"][0], 'log "MARK BARO"',
              "sysbus ReadByte 0x%08x" % (sym["detectedSensors"][0] + SENSOR_INDEX_BARO), 'log "MARK FD"']
    for off in range(0, min(fd_size or 0x40, 0x80), 4):
        lines.append("sysbus ReadDoubleWord 0x%08x" % (fd_addr + off))
    lines += ['log "MARK PC"', "cpu PC", 'log "MARK END"', "quit"]
    open(resc, "w").write("\n".join(lines) + "\n")
    log = os.path.join(OUT, "renode.log")
    with open(log, "w") as fh:
        try:
            rc = subprocess.run([RENODE, "--disable-xwt", "--console", "--plain", resc], stdout=fh,
                                stderr=subprocess.STDOUT, timeout=180, cwd=os.path.dirname(RENODE)).returncode
        except subprocess.TimeoutExpired:
            fh.write("\nWALL_CLOCK_CAP 180s\n")
            rc = 124
    text = open(log, errors="replace").read()

    def after(mark, n=1):
        i = text.find("MARK " + mark)
        vals = re.findall(r"^\s*(0x[0-9A-Fa-f]+)\s*$", text[i:], re.M) if i >= 0 else []
        return [int(v, 16) for v in vals[:n]]
    r = {"elf_sha256": subprocess.run(["shasum", "-a", "256", elf], capture_output=True, text=True).stdout.split()[0],
         "renode_exit": rc, "emulated_s": a.seconds}
    got_w0, got_w1 = (after("W0") or [None])[0], (after("W1") or [None])[0]
    r["flash_words_match"] = got_w0 == w0 and got_w1 == w1
    r["hits"] = [h for h in ("main", "tasksInit", "scheduler", "HardFault_Handler") if "HIT " + h in text]
    sens = (after("SENS") or [None])[0]
    r["detected_gyro"] = {GYRO_ICM42688P: "ICM-42688-P", GYRO_ICM42605: "ICM-42605"}.get(sens, sens)
    baro = (after("BARO") or [None])[0]
    r["detected_baro"] = {BARO_BMP581: "BMP581", BARO_BMP580: "BMP580"}.get(baro, baro)
    fd = after("FD", 32)
    r["flash_jedec_in_flashDevice"] = 0x00EF4018 in fd
    r["model_log"] = {"gyro_whoami": "GYRO_WHOAMI 0x47" in text, "flash_jedec": "FLASH_JEDEC EF4018" in text,
                      "flash_rdid_on_spi2": "spi2.flashchip: FLASH_RX 0x9F" in text,
                      "baro_chipid_read": "BARO_CHIPID 0x51" in text}
    r["pc_end"] = hex((after("PC") or [0])[0])
    checks = {"flash_words_match": r["flash_words_match"],
              "boot_reaches_scheduler": all(h in r["hits"] for h in ("main", "tasksInit", "scheduler")),
              "no_hardfault": "HardFault_Handler" not in r["hits"],
              "gyro_detected": r["detected_gyro"] == "ICM-42688-P",
              "baro_detected": r["detected_baro"] == "BMP581",
              "flash_probe_on_spi2": r["model_log"]["flash_rdid_on_spi2"]}
    # Full flash identification is tool-limited: Betaflight's F7 SPI moves two bytes per 16-bit DR access
    # (bus_spi_ll.c), Renode 1.17.1's STM32SPI F7 model moves one. See LIMITS.md. Recorded, not gated.
    r["tool_limited"] = {"flash_identified": r["flash_jedec_in_flashDevice"],
                         "reason": "Renode STM32SPI ignores F7 CR2 DS/FRXTH (16-bit packing); multi-byte reads lose bytes"}
    r["checks"] = checks
    r["pass"] = all(checks.values())
    json.dump(r, open(os.path.join(OUT, "result.json"), "w"), indent=2)
    print(json.dumps(r, indent=2))
    sys.exit(0 if r["pass"] else 1)


if __name__ == "__main__":
    main()
