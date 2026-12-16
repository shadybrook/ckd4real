"""Build a Quad-FC Renode platform from the pinned Renode stm32h7 description.

Removes the SPI1 and SPI2 placeholder tags and instantiates STM32H7_SPI.
Does not patch timer DMA. That gate stays closed.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SRC = Path("/tmp/renode-src/platforms/cpus/stm32h7.repl")
OUT = ROOT / "sim" / "renode" / "generated"

SPI1_TAG = 'Tag <0x40013000, 0x400133FF> "SPI1_/_I2S1"'
SPI2_TAG = 'Tag <0x40003800, 0x40003BFF> "SPI2_/_I2S2"'

SPI_BLOCK = """
spi1: SPI.STM32H7_SPI @ {
        sysbus 0x40013000;
        rcc RegistrationPeripheralAlias.SPI1
    }
    DMARecieve -> dmamux1@37

spi2: SPI.STM32H7_SPI @ {
        sysbus 0x40003800;
        rcc RegistrationPeripheralAlias.SPI2
    }
    DMARecieve -> dmamux1@39
"""

OVERLAY = """using "stm32h7-quadfc.repl"

nvic:
    systickFrequency: 480_000_000
"""


def main() -> None:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SRC
    text = src.read_text()
    if SPI1_TAG not in text or SPI2_TAG not in text:
        raise SystemExit(f"SPI placeholder tags not found in {src}")
    # CMSIS SystemInit writes region 16 once while clearing 0..16.
    # The H743 implements 0..15. Region 16 stays zeroed and is only
    # present so that write does not abort the model.
    if "numberOfMPURegions: 16" not in text:
        raise SystemExit("numberOfMPURegions: 16 not found")
    kept = []
    for line in text.splitlines(keepends=True):
        if SPI1_TAG in line or SPI2_TAG in line:
            continue
        kept.append(line.replace("numberOfMPURegions: 16", "numberOfMPURegions: 17"))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "stm32h7-quadfc.repl").write_text("".join(kept) + SPI_BLOCK)
    (OUT / "quad-fc.repl").write_text(OVERLAY)
    print(f"wrote {OUT / 'quad-fc.repl'}")


if __name__ == "__main__":
    main()
