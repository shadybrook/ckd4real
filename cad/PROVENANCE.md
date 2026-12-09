# How the Rev B CAD files arrived

On 9 December 2026 the user uploaded these files through the Grok Build chat from `~/100xDevs/flight-computer/rev-b/` on their Mac. The Mac is not reachable from the cloud VM. The upload saved each file with a random suffix, such as `Quad-FC-RevB_764a.kicad_pcb`. The agent copied each file with `cp -p` and restored the original name. No file contents were edited. SHA-256 matches the uploaded copy for every file.

| Repository path | SHA-256 |
| --- | --- |
| `cad/Quad-FC-RevB.kicad_pcb` | `fd239e6ac815bebfce922110715977dd03b91a1f0eabe43169a8d03435d03964` |
| `cad/Quad-FC-RevB.kicad_prl` | `8484608304c88fda642153462db41a127063cd0e53ad96f406427673bd7f89e6` |
| `cad/fp-lib-table` | `bf20c37a470506b6e9dccfca55df0e7c622390b3c3d646411b6039f6a2e9c54d` |
| `cad/Quad_Logic.kicad_sym` | `f6304279093c8313b5e1a973092b57165a9ecb8a4222fa9c07ea1de428553b29` |
| `cad/layout-pads.csv` | `6c25bf8d627ad82094a1c7303908dd5a2a18749d2d4599d8823b4cadc89d0a5e` |
| `cad/placement.csv` | `cf1c1652bcbbbc62db3c11b17b19705d15a8b125c5f90dfe0cc340767dd37d13` |
| `cad/build_layout.py` | `9daa6c5796d8e2a53befc4b6ee0328f1f29f4c31376e0c4e6ca4bb5a613c5e40` |
| `cad/capture_schematic.py` | `fae0d03eac7eb0b21cdd4d609677164328fdf47ee52c893801c62d2a82f2e218` |
| `cad/check_compact_fit.py` | `1f7ad745759bd79f9af3f5a9d7447dfa5f756a1e9030e4876efae4918b572e76` |
| `cad/check_exposed_pins.py` | `b1ae3cc3210cdff61d7d26095875c56ab6f82919116f46cad62cd4f78c8f95a5` |
| `cad/inspect_usb_routes.py` | `deb179fa6bbada94f9f31acd3844e23e211dec81b956b0921e7340dbfc1c9d12` |
| `cad/link_schematic.py` | `55e2594f67eb791b1d8ff3bbd7c89581d8b8f367b5436c584e25088881b7f304` |
| `cad/plot_layout.py` | `77ae69044d898c015237dd44d070501a734987798a1beb02dfc515154d1eec6a` |
| `cad/plot_routing_diagnostics.py` | `d58e5f94cbc4eed51db0c357522962708158de36b0aa1ee390f35a945b1430b5` |

The scripts live in `cad/` because `build_layout.py` and `plot_layout.py` resolve the repository root as their parent's parent, and `capture_schematic.py` writes the schematic beside itself. The upload's documents went to `imports/rev-b-upload-2026-12-09/` so they don't overwrite this repository's own `README.md`, `requirements.txt` and audit.

## Not in the upload

- `Quad-FC-RevB.kicad_pro` holds the board's design rules and net classes.
- `Quad-FC-RevB.kicad_sch` is the schematic. ERC and schematic parity can't run without it.
- `Quad_Libraries.pretty/` is the custom footprint library named in `fp-lib-table`. Six footprints come from it, including BMP390, AP7361C U-DFN, TPS630701 and USB4105.

## First kicad-cli check

KiCad 10.0.8 ran `kicad-cli pcb drc --severity-all` on a scratch copy of the board, with `KICAD10_FOOTPRINT_DIR=/usr/share/kicad/footprints`. Report: `evidence/phase2/prototype/import-check/drc-default-rules.json`.

The board opened and found 0 unconnected items. Without the project file, KiCad applied its default rules: 0.2 mm clearance, 0.2 mm minimum track and 0.25 mm hole clearance. The board was routed with 0.15 mm tracks. Under the default rules it reported 420 clearance errors, 199 track-width errors, 16 hole-clearance errors, and 6 warnings for the missing `Quad_Libraries` library. These counts reflect the default rules, not the board's own rules. Rerun DRC once `Quad-FC-RevB.kicad_pro` is in this folder.
