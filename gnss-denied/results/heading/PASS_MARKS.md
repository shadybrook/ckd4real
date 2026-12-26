# Heading from the matched picture

Written 2026-12-26, 07:51 UTC, before any run. Simulation over satellite photos, development ground only (Veraval). "Contains Satellogic EarthView data, CC BY 4.0."

**Why.** The heading comes from the compass (error 2 deg, 1 sigma; in the hard level 30 to 60 deg for some seconds). In a bank it moves the picture: 5 deg at 25 to 28 deg of bank make 6 m at 100 m (`second_door/MAPS_APART.md`). A turned picture also fits the map less well. The picture, once matched, shows the turn itself; so far nothing reads it.

## Step 1: what could it bring at most? (`ceiling.py`, no change to the software)
The stored flights of VER-5, VER-7 and VER-8 (28 at day, 28 hard) are flown again with the same draws, but with a heading that is right, compass jumps included, and the filter told so (0.3 deg instead of 2 deg). Compared with the stored flights, second way in use.

**Rule, set before the run:** it is built only if the trusted time grows by at least 1.15 times at day or at least 1.5 times in the hard level. Otherwise the idea is dropped here and only said to be a small effect. No real heading estimate can be better than this.
