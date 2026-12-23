# BC46 mechanical fit, first pass (15 Dec 2026)

Tool: OpenAI Physical Engineering plugin (Apache-2.0, `bc46/vendor/community-plugins`, commit 7df7a41),
CAD runtime in `~/.cache/physical-engineering/runtime` (build123d 0.13, OCP 8.0). Board: `gens/s4/fin`.

## Inputs
- `BC46_s4fin.step`: board + parts (kicad-cli, KiCad 10 stock models). Missing models: 13 parts
  (QFN-24 x4, QFN-48, QFN-20, HTSSOP-28, HTSOP-8, SOT-723 x2, X2SON-4, SK6812 EC15, USB-C HRO).
- `BC46_s4fin_parts.step`: parts only, L1 excluded (its Sunlord model is an empty compound, the plugin refuses it).
- `stack_proxy.py`: four cylinders on the 30.5 mm M3 holes standing in for standoff / nut / grommet.
- No VD4 frame model exists publicly (FlyFishRC product page, Skyraccoon, Cults3D, MakerWorld checked).

## Results
- Plugin `assembly-fit` vs 6.4 and 7.0 mm proxies: reports 42 zero-gap pairs. All 42 are false:
  `xcheck.py` shows every one of those parts 4-15 mm from a hole centre. The other 1326 pairs read >= 0.72 mm.
- Independent bounding-box check (`xcheck2.py`, conservative): nearest part body is 3.92 mm from a hole
  centre (both faces). Design rule hole_keepout_r = 3.3 mm holds.
  - M3 hex standoff or nut, 6.35 mm across corners: 0.74 mm gap.
  - 7 mm soft-mount grommet flange: 0.42 mm gap.
  - 8 mm nut-driver socket (top side, assembly only): would touch.
- Populated board thickness: z -2.24 .. +3.39 mm (5.6 mm overall).

## Not checked (needs the frame)
- 46 mm board width between the VD4's 5 mm CNC side plates and stack area.
- Height inside the 22 mm stack space with the camera, VTX and battery strap.

Owner, 15 Dec 2026: frame check skipped. Not to be run unless asked again.
