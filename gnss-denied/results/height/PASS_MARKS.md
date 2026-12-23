# Changing flight heights, first offline step: pass marks

Written 2026-12-23, 16:29 UTC, before any code, rendering or matching. Only the camera geometry was computed beforehand (which square fits into the picture at which height); it is marked "geometry" below.
Ordered by the owner. The plan is the section "Working at changing heights" of the upgrade plan; where it does not fit the code, that is written here.

## What is built

- **Height above ground.** The simulated flight follows the terrain: the ground height along the loop is reduced to its first 8 harmonics and becomes the climb term of the loop. So velocity, acceleration and attitude stay exact. The usual climb term (2 to 8 m) is left out.
- **Patch from the footprint.** The largest north-up square around the camera axis that fits into the picture at the estimated pose, times a share, clamped below and above.
- **Map levels** 0.6, 1.2 and 2.4 m. The level is changed when the camera pixel (height / focal length) is coarser than the level: above 274 m and above 549 m.

All of it is in new files. Nothing existing is edited.

## Flights (H1)

3 dev sites (`amboy`, `garden_city`, `kelso_mixed`), exam loops 0 and 1, at 50, 75, 100, 150, 250 and 400 m above ground, 2 Hz: 36 flights. Same images for every variant.
Noise as in the exam: baro 1.5 m bias and 0.3 m noise, onboard terrain error, 0.5 deg roll/pitch and 2 deg heading that persist (half constant, half wandering), drifting prior, VIO errors as there. Front end as in the exam: both matchers, fusion, frozen gates, terrain height at the matched patch.
Two differences from the exam, both because the sites are only 1 km wide. The loops are 0.7 times as large and centred, at every height, and outside the window the ground is mirrored so that the camera's exposure stays normal.
At 400 m the camera axis still reaches 350 m from the centre (geometry), so a search window that would leave the map is cut at its edge. Such frames are counted.

**Compared**

| Name | Patch |
|---|---|
| `fixed80` | 80 m only, as in the plan's table |
| `today` | the champion's front end: 80 m, else 70, 60, 50. The plan overlooks that this exists |
| `plan` | share 0.7, 40 to 250 m, map levels |
| `low30` | share 0.7, 30 to 250 m, map levels |
| `wide30` | share 0.95, 30 to 250 m, map levels |

Up to two more may be tried on loop 0: the better of the last three without map levels, and with an upper limit of 160 m (2 deg of heading error move the edge of a 250 m patch by 4.4 m). Any other idea is counted and named as an extra.

**Fixed beforehand:** the filter `nav_system_r12` and all its numbers, both matchers, all gates, fusion, search radius 60 m, noise sizes, the 8 harmonics, loop size, the change of map level, the seeds.
**May be chosen on dev:** share, lower and upper limit, map levels on or off. The choice is made on **loop 0** alone: fewest hazardous plus misleading outputs, then fewest accepted matches on the wrong place, then most frames with a fix (mean over sites and heights). **Loop 1** is matched after the choice and only for the chosen variant and `today`, and is not used to choose again.

## Marks

An accepted fix is one that passes the front end. A match is on the *wrong place* if it lies more than 10 m from where a perfect match would land with the same pose error. Each mark counts per height, over all 3 sites and both loops, for the chosen variant.

| # | Mark | Limit |
|---|---|---|
| H1a | Hazardous outputs (error over 15 m, protection level under 15 m) | 0 at every height |
| H1b | Misleading outputs (error over the protection level) per output | at every height not above the same rate of `nav_system_r12` on the exam's constant-altitude flights at the same 3 sites (6 loops each) |
| H1c | Median error of accepted fixes against the truth | under 1 m + 1 % of the height: 1.5, 1.75, 2, 2.5, 3.5, 5 m |
| H1d | Frames lost because the patch does not fit into the picture | under 5 % at every height |
| H1e | With the options off | the new runner gives the exam's logged matcher outputs bit for bit, and no existing file is changed |
| H4 | Baro step of +3 m at one third of the loop; baro drift of +0.05 m/s from the start. Same flights, chosen variant | 0 hazardous; no output with error over the protection level while the protection level is under 15 m |

H4 has the sign that adds to the baro bias already there. It is done only if time allows. Reported without a mark: share of frames with a fix, 95 % and worst fix error, fixes over 10 m from the truth, matches on the wrong place, availability, and the exam's injected wrong matches.

## Expected, stated beforehand

1. **`plan` fails H1d at 50 m.** The camera is fixed to the body and tilts by 17 deg (median) in flight. At 50 m only 35 to 50 m fit, and in 46 to 68 % of the frames less than 40 m (geometry). The lower limit of 40 m contradicts the plan's own mark; hence `low30`.
2. **H1c is at risk at 400 m.** The plan counts only tilt error. With the camera axis 17 deg off the vertical, 2 deg of heading error move the fix by another 4.3 m at 400 m. There are only 6 independent attitude errors, so the median is itself uncertain.
3. **Little or no availability from about 250 m up.** 0.5 deg at 400 m is 3.5 m; six times that is over the alert limit of 15 m.
4. **Small patches are less distinctive, and the gates were set for 80 m.** Wrong matches are most likely at 50 m.
5. **Patches over 80 m overlap.** The filter takes fixes 80 m apart as independent ground (`confirm_step_m`, `conflict_step_m`). With 250 m patches that is wrong. The filter is not changed here; the injected wrong matches are to show how much it matters.

**What the simulator cannot show.** Below about 270 m the camera is finer than the world photo (0.6 m), so real detail at low height, and its aliasing, are missing. There are no trees or buildings standing up, no blur, no rangefinder. World and map share their registration error.
A pass here says that the geometry and the matcher work at these heights in the simulator, nothing more.
