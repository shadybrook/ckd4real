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

## Copied from the rev-b workspace

The upload lacked the project file, schematic, and footprint library. Later on 9 December 2026 the workspace moved to the user's Mac, where `~/100xDevs/flight-computer/rev-b` (branch `rev-b-complete`, commit `b284c9d`) is a sibling folder. The agent copied the files below from it with `cp -p`. No file contents were edited. Every SHA-256 matches its rev-b source. The board in `rev-b/cad/` has the same hash as the uploaded board.

| Repository path | Source in rev-b | SHA-256 |
| --- | --- | --- |
| `cad/Quad-FC-RevB.kicad_pro` | `cad/` | `204a8f7b49ec69fedb5c958d1a05ecafa003cf032bdb7d8a95deab751c0dafb7` |
| `cad/Quad-FC-RevB.kicad_sch` | `cad/` | `e45096dc687167de65b343e2e7ed24f6b8ef94c97bc927bf4e58bfcf33698e3b` |
| `cad/sym-lib-table` | `cad/` | `761afd53f2658fad158e1d569f239bd46a224988749eb9c747590c9d1ec8528e` |
| `cad/route_layout.py` | `cad/` | `f9f39e58c194ed67da58993b805da2ec671d8ce0f1de5f0de9986e0c453f591e` |
| `cad/Quad_Libraries.pretty/AP7361C_UDFN3030-8E.kicad_mod` | `cad/` | `e9d1866a070e40be020c80d588f37c6ced107f0ea1e25d2e66aa28cdc15f1384` |
| `cad/Quad_Libraries.pretty/BMP390_LGA-10_2x2mm.kicad_mod` | `cad/` | `1f0e29ceac1b613b1f16c36c85181fb0a37916afbce479ddcfc020b618497fa0` |
| `cad/Quad_Libraries.pretty/Bourns_SF-0603F.kicad_mod` | `cad/` | `79cfad9cc1601ec4786fd34ce6ab03232bd1b00685cf9173b2ebddd97a850371` |
| `cad/Quad_Libraries.pretty/Littelfuse_0603L.kicad_mod` | `cad/` | `075abc6eef9117a0eb664db7b4ec8ff7483e28d2b4b477b51391defb8aceb3fd` |
| `cad/Quad_Libraries.pretty/TI_RNM0015A.kicad_mod` | `cad/` | `d13ee2c942ed68dc5c911a50d9efab50783d379b13e11fab3b9c0305ba095ab7` |
| `cad/Quad_Libraries.pretty/USB_C_GCT_USB4105_B4_Guide_Clearance.kicad_mod` | `cad/` | `2bb22f5775604cd7e7be3a7902cf57a53be43d210b95d3e980495b2d2e7deb36` |
| `cad/Quad_Libraries.pretty/ADI_CP-10-16.kicad_mod` | `.scratch/phase2/combined-capture/cad/Quad_Libraries.pretty/` | `6696b2b1578b3096d7706664d73adb626d59f5c94a98d25788b85c24e43c9225` |
| `cad/Quad_Libraries.pretty/Nexperia_SOD882BD.kicad_mod` | same | `474f8387986d773b1c62740c06b8eab6f35cefe906359ceb61df4b6320fed067` |
| `cad/Quad_Libraries.pretty/TI_DPY0002A_ESD.kicad_mod` | same | `de5a724a7e113e39944c507fb6eaf4c87b1b982d6e66bf3d618600c1187fccbf` |
| `cad/Quad_Libraries.pretty/TI_DQA0010A_ESD.kicad_mod` | same | `9ef7ad7175a0debfa4c9e26c0051395eb8a2789840cc005be68322aa82e838d8` |
| `cad/Quad_Libraries.pretty/TI_RWB0012A_TMUX1511.kicad_mod` | same | `333b287e48beb49786e6bd8906914f060229d97f73e4ceb52dd716ef0cbf0c85` |

The last five footprints belong to the sense and protection candidates. The active board doesn't use them. Each one matches the copy in the candidate's own readback folder. The six shared footprints in `combined-capture` match `rev-b/cad/`.

Rev-b evidence copied unchanged: `evidence/phase2/sense-routing/`, `port-routing/`, `current-cad/`, `route-diagnostics/`, `exposed-pins-baseline.txt`, `compact-fit-readback.txt`, and `evidence/phase1/schematic-capture.md`. The `route-diagnostics/` folder and `cad/plot_routing_diagnostics.py` were uncommitted in rev-b. The incomplete candidate boards under `rev-b/.scratch/` were not copied.

## First kicad-cli check

KiCad 10.0.8 ran `kicad-cli pcb drc --severity-all` on a scratch copy of the board, with `KICAD10_FOOTPRINT_DIR=/usr/share/kicad/footprints`. Report: `evidence/phase2/prototype/import-check/drc-default-rules.json`.

The board opened and found 0 unconnected items. Without the project file, KiCad applied its default rules: 0.2 mm clearance, 0.2 mm minimum track and 0.25 mm hole clearance. The board was routed with 0.15 mm tracks. Under the default rules it reported 420 clearance errors, 199 track-width errors, 16 hole-clearance errors, and 6 warnings for the missing `Quad_Libraries` library. These counts reflect the default rules, not the board's own rules. With the project file present, step 3 found 0 DRC violations. See `evidence/phase2/prototype/board-readback/`.
