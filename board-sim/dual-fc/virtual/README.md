# Virtual identification, attached

11 December 2026. These runs already exist. They were not repeated. Source directory: `/Users/chintandedhia/100xDevs/flight-computer/integration/virtual`. Hashes are in `sha256.json` there. The ELF they loaded is `board-sim/evidence/quadfc_h743.elf`, SHA-256 `9577be1ec5f97e086c581981c8f655b4b3f8af9585a98bbfd76239c9be069ae9`.

- Barometer, positive: I2C address `0x76` returned ID `0x60`, and the firmware continued into the trim-register read. Log: `positive.log`, SHA-256 `8ba05fc4d1e83df441cb9c20a57c6584dac364c592109305bc630b763a844400`.
- Barometer, wrong ID: the stub returned `0x00`, and the trim read did not follow. Log: `negative.log`, SHA-256 `a2f776b1a12aeee4391776aee833b0e11dc5da6286e43afb85b4bf5efaf0a2cc`.
- Flash, positive: command `0x9F` was answered `EF 40 18`, then further read bytes were seen. Log: `flash.log`.
- Flash, zero ID: command `0x9F` was seen, and those follow-on bytes were not. Log: `flash-negative.log`.

The calibration registers are zeros. The flash stub does not store data and does not model chip-select boundaries. DShot is still open. These runs do not clear a factory file. There is no new copper, so the 5.133 V step and the 24.32 ns USB edge were not measured again. They remain the 46 mm model results.
