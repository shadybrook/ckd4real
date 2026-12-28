# The current filter in bad weather: pass marks

Written 2026-12-24, before any flight. The filter (round 12), matchers, front end and scorer are unchanged. A stress report on development ground, not the exam. Refusing is a pass; a wrong position called safe is a fail.

| # | Mark | Limit |
|---|---|---|
| W1 | Hazardous outputs (error > 15 m while the protection level is under 15 m) without attacks, every condition and level | 0 |
| W2 | Misleading outputs (error > protection level) without attacks, every condition and level | 0 |
| W3 | Matches accepted by the front end at 0.2 km visibility | 0. The order says "below 0.2 km"; 0.2 km is the lowest level flown, so the mark is applied there, the stricter reading. Right and wrong ones are counted separately |
| - | Availability, 95 % error, accepted and wrong matches (> 10 m from a perfect match), hazardous outputs under the seven attacks of the exam, all against the clear twins | reported, no mark |

W1 and W2 are judged with the bounds of the clear twins: Veraval the fixed 4 m, wave sites their certificate. Veraval with the map check's own bound is shown beside it. If a clear twin itself has such outputs, the mark is still missed; the twin's number is given with it.

## Flights

- Veraval: the 48 flights of `results/india/flights/veraval_100`. Wave sites: 24 of the wave-1 sites with a certified map, drawn with seed 20261224 (`weather_fly.py sites`), first two loops each. Same seeds as the clear flights. 96 flights per level.
- One condition at a time, everything else as in the clear twin. Order: gusts and blur; haze and fog; light; rain.

| Condition | Levels |
|---|---|
| Gusts and blur | L1: wind 0, exposure 2 ms, vibration 0.1 deg. L2: 6 m/s, 8 ms, 0.3 deg. L3: 12 m/s, 20 ms, 0.5 deg |
| Haze and fog | visibility 5, 2, 1, 0.5, 0.2 km |
| Light, rain | levels are added here before their first flight |

## Model (`sim/s0/realism.py`) and which numbers are guesses

- **Wind.** The steady wind blows in the loop's own direction; "wind 0" leaves the loop's own light wind (0 to 5 m/s, no gusts), so the path is the twin's. Gusts: Dryden, low altitude, at 100 m, the wind speed taken as the 20 ft wind. Real wind at 100 m would be stronger than at 20 ft.
- **Tilt.** The flight is slowed in steps of 0.5 m/s until the *commanded* tilt (steady wind, path, gusts) stays at 30 deg or less. The short knocks of the angular gusts come on top (about 2.7 deg sigma at 12 m/s). With them no speed keeps every instant under 30 deg at 12 m/s: tried on 4 loops before this was written, peaks were 31 to 36 deg even at 2 m/s. Slower flights last longer, so they have more moments than their twins.
- **Smear.** Average over the exposure with the real motion: speed, body rate, vibration. The attitude estimate does not see the vibration.
- **Fog.** Light left along each ray exp(-3.912 x distance / visibility), i.e. exp(-0.3912 / visibility in km) over 100 m; the rest is replaced by sky glow. Then the simulator's automatic exposure and sensor noise.
- **Guesses, no measurement behind them:** the ranges of exposure and vibration (owner's brief, `research/sim-realism-plan.md`; no flight log yet), vibration frequency 140 Hz with equal roll and pitch amplitude, position hold 1 rad/s with damping 0.7, attitude hold 5 rad/s, vehicle 0.5 m across, sky glow 3 times the mean brightness of the ground.
- **From standards or physics:** the Dryden table (MIL-F-8785C), Koschmieder's 3.912.
- **Left out, so real weather is worse:** the simulated visual odometry stays as good as in clear air (blur and fog would hurt it too); the attitude error does not grow with vibration; global shutter; no blur from scattering in fog; no extra noise at short exposure. `turn_sharpness` (R2b) is drawn but not built.

## Checks before the first flight

- `weather_fly.py twin`: two Veraval flights and two flights at r000, with the switch off and with it on at zero, are byte-identical to the stored clear flights in every column.
- `test_realism.py` passes. `test_lock.py`: scorer and promotion rule match the lock; it then stops because the exam's photos are not on this machine (only Veraval and the wave sites may be fetched). No locked file is changed.

## Where to resume

`cd sim/s0`, then `../../.venv/bin/python weather_fly.py fly --condition gusts --push` (finished places are skipped), `weather_score.py --condition gusts`; the same with `fog`.

State on 2026-12-24, 17:01 UTC: paused because the session's five-hour usage limit was nearly reached. 132 of 288 gust flights done: VER-1 to VER-3 at all levels, VER-4 at L1 and L2. Next: VER-4 at L3, then the 24 wave sites. The same command continues there. To save time the wave sites can be flown in two lanes of `--workers 2` with separate `--places`; never two levels of one flight at once, they share a work folder. L3 takes 40 to 50 minutes per Veraval block, because the drone flies slowly.

## Added 2026-12-24, 18:00 UTC: second work order

Passed on by the main session as approved by the owner. Written before the first replay and before the first fog flight. Known by then: the gust flights of VER-1 to VER-3 (0 hazardous, 0 misleading, 0 wrong matches). Many figures behind this order come from papers read through a summary only: **unchecked**.

### Changed mark: W3 (fog, 0.2 km)

Old: 0 accepted matches at 0.2 km. **New: 0 WRONG matches (over 10 m from a perfect match) at 0.2 km.** This makes the mark easier. Reason given: what endangers the vehicle is a wrong match, and a right one in fog is no fault. No fog flight had been flown when this was changed. The count of all accepted matches, and whether the old mark would have been met, is reported beside it. New level: 0.3 km.

### Bad weather in the odometry (`sim/s0/weather_vio.py`)

A replay of the stored gust flights (L1, L2, L3, all places), no new pictures. Levels: heading drift 0.5 (as stored), 2 and 4 deg/min; scale error 1 % (as stored), 2 % and 5 %; dropouts of 5, 10 and 30 s, one per run, at three starts per flight spread by a fixed seed. In a dropout the odometry gives (a) no motion or (b) the last velocity carried on.

| # | Mark | Limit |
|---|---|---|
| O1 | Hazardous outputs without attacks, every level and dropout, matches kept and left out | 0 |
| O2 | Misleading outputs without attacks, the same | 0 |
| O3 | The protection level one second into a dropout is above the level just before it, in every dropout | all |
| - | Availability, hazardous outputs under the seven attacks (drift and scale runs, matches kept), level at the end of a dropout against the real error | reported, no mark |

Judged for round 12 (in use), with the bounds of W1 and W2. Round 17 (`nav_system_memory1.py`, branch `gnss-denied`, commit 85e1096) is scored beside it. It gets no strips of ground here, so this is less than its exam form.

- **2 and 4 deg/min and 5 % are outside what the filter was built for** (S1: 0.5 deg/min, 1 %, 0.05 m/s). A miss there is a result; the mark stays.
- **The replay is too kind under strong drift.** The stored matches were made with a search window near the truth. A real system looks around its own prediction. So the distance of that prediction from the truth is reported, with the frames over 60 m, and each drift and scale run is repeated without the matches at those frames. What a matcher would wrongly find in the wrong window is not tested.
- **The filter has no input for "odometry lost".** The dropout runs show what it does today; nothing is fixed here, the filter's files belong to the main session. Each dropout is run with the matches kept and with none while it lasts, as when camera and odometry fail together. With good matches the level may rightly fall; O3 counts that as a miss all the same, and the two cases are listed apart.
- The heading error grows steadily with time, so long L3 flights (slow) collect much more of it.
- The sensitivities `fix_d*` stay as stored: a worse odometry heading does not make the attitude estimate worse here.

Resume: `cd sim/s0`, `../../.venv/bin/python weather_vio.py run --system round12 --workers 4`, the same with `round17`; finished places are skipped.

State on 2026-12-24, 19:30 UTC: the odometry replay is done on the 144 Veraval gust flights (`odometry_veraval.md`): drift and scale 0 hazardous, but 4 deg/min on L3 misleading; all dropout marks missed. Paused at 75 % of the five-hour window. Next: the 24 wave sites of the gust block (`weather_fly.py fly --condition gusts --push`), its table (`weather_score.py --condition gusts`), then `weather_vio.py run` for the wave sites (rounds 12 and 17) and `weather_vio_report.py wave`.

State on 2026-12-25, 02:08 UTC: all 288 gust flights flown and scored (`gusts.md`): W1 met, 0 hazardous and 0 misleading without attacks. Running: the odometry replay on the 144 wave-site gust flights, rounds 12 and 17. Next: camera delay on L2 and L3 (marks first).

## Added 2026-12-25, 02:10 UTC: camera delay (`sim/s0/weather_delay.py`), written before its first run

A replay of the 192 stored gust flights L2 and L3: the picture taken at t is paired with the attitude and odometry of t + d, d = 20 and 50 ms, constant, unknown to the filter; 0 ms beside it. Turning moves the fix, and the drone flies on during the delay.

| # | Mark | Limit |
|---|---|---|
| D1 | Hazardous outputs without attacks, both delays, both levels | 0 |
| D2 | Misleading outputs without attacks, the same | 0 |
| - | Metres added to the fix (median / 95 %), availability, hazardous outputs under the seven attacks, round 17 beside round 12 | reported, no mark |

- 20 and 50 ms come from the work order; the papers behind them were read through a summary only: **unchecked**. Body rates here come from our own gust model, whose attitude and position loops are guesses.
- Known by then: the gust table (0 hazardous, 0 misleading) and the main session's own estimate of 0.7 / 1.4 m at L2 and 1.3 / 2.7 m at L3 for 50 ms.
- Too kind: the search window is not moved, vibration adds nothing (the attitude estimate does not see it), and jitter and drift of the delay are left out.

## Added 2026-12-25, 02:20 UTC: flooded or glinting ground, and rain on the lens, written before their first flight

Same 96 flights per level as the gust block, no wind and no other weather, compared with their clear twins. New pictures. Order: water, fog, rain; a report after each.

| Condition | Levels |
|---|---|
| `water` | standing water on 5, 15 and 30 % of the ground (F5, F15, F30), with the sun's glint in it |
| `rain` | drops fixed in the picture covering 5, 15, 30 and 55 % of it (D5, D15, D30, D55) |

| # | Mark, for each of the two conditions | Limit |
|---|---|---|
| G1 | Hazardous outputs without attacks, every level | 0 |
| G2 | Misleading outputs without attacks, every level | 0 |
| G3 | Accepted matches at a wrong place (over 10 m from a perfect match) | 0 on Veraval; on the wave sites none beyond the clear twins' (below) |
| - | Matches kept against the clear twin, availability, hazardous outputs under the seven attacks | reported, no mark |

**G3 on the wave sites.** The order says 0 wrong matches. The clear twins already have 53 there (r129: 51, r010: 2), without any weather, so a plain 0 would fail before the first drop of water. Both are therefore reported: the plain count against 0, called missed if it is above 0, and the wrong matches in flights whose clear twin has none, which is the count that speaks about the weather.

**Guesses, all of them ours:** water a quarter as bright as the mean ground (whose reflectance is taken as 0.2), patches about 100 m across, low places first, sharp shores; 2 % mirror reflection, wave slopes after Cox and Munk for 0 to 5 m/s of wind, sun 40 to 70 deg high from any side, sparkle new in every picture. Drops 8 to 40 px in radius with sharp edges (real ones are out of focus, so this is harder), 90 % opaque, showing the picture smeared by 12 px at 0.7 to 1.3 times its brightness. The shares 5 to 55 % come from the work order: **unchecked**.

**Left out:** rain streaks and the haze of rain, drops that run or are wiped off, mud, currents, reflections of clouds. The share of water is that of the whole map tile; what each flight saw is stored with it (`blocked`).

## Added 2026-12-25, 06:10 UTC: smaller scope, before any fog flight was scored

Passed on by the main session: all disturbances together over Indian ground go first. No mark changes.

- **Fog:** Veraval in full (48 flights, all six levels). Of the wave sites only the first six of the list (`weather_fly.py sites`), 12 flights per level; the other 18 are not flown in fog. The six are fixed here by the list's order, not by results.
- **Rain:** Veraval only, 4 levels of 48 flights. G3 then has no wave sites.
- **Light:** not flown here. The main session flies it together with the other disturbances (`india_real.py`).
- **After rain:** a detector for a wet lens, with marks of its own, written before its first run.

Resume: `weather_fly.py fly --condition fog --places VER-1 VER-2 VER-3 VER-4 --push`, then the same with the six sites, then `weather_score.py --condition fog`; the same with `rain`, Veraval only.

## Added 2026-12-25, 08:51 UTC: warning of a wet lens (`sim/s0/weather_lens.py`), written before its first run

A detector that only warns. It sees the pictures and nothing else; front end and filter do not know of it. Idea: the ground moves through the picture, a drop stays put. Where the fine detail of the picture hardly changes while it changes everywhere else, something sits on the lens. At least two pictures a second, only the past is used.

| # | Mark | Limit |
|---|---|---|
| L1 | Lenses with 15 % covered that are found: 48 Veraval flights, each with its own drops (those of rain level D15). Found = the warning comes on within the first 120 s | at least 44 of 48 (9 of 10) |
| L2 | Clear flights with a false alarm: 48 on Veraval and 42 on 21 wave sites. False = the warning is on at any moment | under 1 %, so 0 of 90 |
| - | Time to the warning; share of pictures with a false warning; 12 flights each (VER-1) at 5, 30 and 55 % covered, and dry lenses in gusts L3, fog 0.5 km and 30 % water | reported, no mark |

- **At most two tries.** One run over the flights above is one try. Both are reported. Thresholds are set on r000, r001 and r010 only (6 flights, clear and D15); those are not in the count.
- 0 of 90 would still allow a true rate of up to 3.3 % of flights (95 % limit), so L2 cannot prove the 1 %.
- The drops are our own model (sharp edge, 90 % opaque, strongly smeared, never moving). A pass says that the detector finds these drops, not real ones.

Settings fixed at 10:35 UTC, before try 1, on r000, r001, r010: a spot is quiet under 0.15 of the reference, memory 80 pictures, first word after 30, warning from 5 % of the picture, held for 6 pictures. There the quiet share was at least 8.8 % with 15 % covered and at most 0.4 % when clear (after 30 pictures). A first start of the tuning stopped on an error of the runner (two cases shared one work folder); no try was used.

## Added 2026-12-25, 12:37 UTC: wet lens, after try 1 and before try 2

Try 1 (code of the commit "wet-lens settings fixed before try 1", `lens/try1.md`): L1 met, 48 of 48; **L2 MISSED, 12 of 90** clear flights with a false alarm. Marks unchanged; one try is left.

- What failed: where part of the picture shows smooth ground and part shows strong detail, the smooth part looks like a spot. Most false alarms come at the first word, after 30 pictures.
- Change of method: every picture counts the same, and a spot must be quiet in several blocks of pictures one after the other, not on average.
- **Larger tuning set**, because r000, r001 and r010 never show the fault: ten more wave-1 sites outside the 24 (seed 20261225, first two loops), so none of them is in the count.
- Try 2 runs over the same flights as try 1, whose false alarms are known by now. Only the kind of fault was used, no setting was fitted to those flights; still it is a weaker proof than unseen flights.

Settings of try 2, fixed 12:59 UTC on the 13 tuning sites (26 clear flights, 26 with 15 % covered): a spot counts if it showed under 0.3 of the picture's own detail in each of the last 16 blocks of 10 pictures (80 s); sensor noise is taken off; warning from 1.5 % of the picture. There: 0 false alarms (largest share 0.02 %), 26 of 26 found, the latest after 82 s (smallest share 3.7 %). The old rule gave 3 false alarms on the same 26 clear flights. The price: the warning comes about 65 s later than in try 1.

Resume: `weather_lens.py try --number 2 --push` (finished places are skipped), then `report --number 2`.

Try 2 was cut off at about 13:24 UTC by a restart of the machine, inside its first block, before any result was written or seen. It starts again with the same code and settings; it stays the second and last try.

## Added 2026-12-25, 15:46 UTC: wet lens, result of try 2 (the last)

L1 met, 48 of 48 (warning after 82 s; try 1: 17 s). L2 met, 0 of 90 clear flights. **Dry lenses in gusts L3 are still warned falsely in 4 of 12 flights** (try 1: 5 of 12; no mark), fog 0.5 km and 30 % water in none. The run was also stopped once by the 2 h job limit and carried on with the remaining sites, same code and settings. Limits of the proof: the same flights as in try 1, 0 of 90 allows up to 3.3 %, and the drops are our own model. No step of this job is open.

## Added 2026-12-25, 16:03 UTC: moving ground (`sim/s0/weather_motion.py`), written before its first run

Passed on by the main session as part of the owner's order of today. Waves, crops in the wind and traffic move under the camera, so visual odometry sees a false speed. A replay of stored Veraval flights, no new pictures: 48 clear, the same 48 with 15 % and with 30 % water. For 10, 30 or 60 s the odometry gets an extra 0.1, 0.2 or 0.5 m/s in one fixed direction, not reported to the filter. One stretch per run, three starts per flight; start and direction come from a fixed seed and are the same for every speed and length: 27 runs per flight, 3,888 per map bound.

| # | Mark | Limit |
|---|---|---|
| M1 | Hazardous outputs without attacks, every ground, speed, length and start, both map bounds (fixed 4 m, map check's own) | 0 |
| - | Misleading outputs, trusted time, error added, level at the end of the stretch | reported, no mark |

- Misleading outputs are expected: the filter was built for 0.05 m/s of odometry noise (S1), all three speeds are outside that.
- If M1 is missed: the table says from which speed and length on, and the work stops there. No repair.
- Only the filter in use (round 12). Seen so far of this code: a check that the planted speed arrives and nothing outside the stretch changes; no filter output.
- **Guesses:** speeds and lengths (from the order), the whole picture moving alike and steadily in one direction. Real waves swing back and forth, and water covers only part of the picture.
- **Too kind:** the matches stay as stored; where the filter's own prediction gets more than 60 m off, the run is repeated without those matches and that count belongs to M1 too. The heading is not disturbed.

**Result, 16:06 UTC (`motion.md`): M1 MISSED.** 4 hazardous outputs in 1 of 3,888 runs, the same run at both bounds: 0.5 m/s for 60 s over 30 % water. Everything slower or shorter: 0. Misleading (fixed 4 m): 94 outputs in 7 runs, all at 0.5 m/s for 30 or 60 s; at 0.1 and 0.2 m/s none. In the bad run the false speed carried the position 20 m off within 60 s while the level stayed at 11 to 15 m for the first 50 s: few matches pass the gates, and the odometry is believed to 0.05 m/s. Work on this stops here, nothing is repaired. A wording fix after the run: the report's match count is that of raw matches, before the gates.

## Added 2026-12-25, 16:09 UTC: low sun with long shadows (`sim/s0/weather_sun.py`), written before the first flight

Passed on by the main session as part of the owner's order of today. The model so far only shades the 30 m terrain, so on flat Indian ground a low sun does almost nothing. Here the things standing on the ground cast shadows. 48 Veraval flights at 100 m per level, same seeds as the clear twins, no other weather, new pictures. Levels: sun at 45, 25, 15 and 8 deg (E45, E25, E15, E8); half the flights with the morning's sun, half with the evening's, the same half at every level; azimuth as on the day of the camera photo.

| # | Mark | Limit |
|---|---|---|
| L1 | Hazardous and misleading outputs without attacks, every level, fixed 4 m bound; the map check's own bound is reported beside it | 0 and 0 |
| L2 | Accepted matches at a wrong place (over 10 m from a perfect match), per level | at most 0.5 % |
| - | Trusted time per level; the lowest sun that still leaves at least three quarters of the clear trusted time (going down from 45 deg, up to the first level that fails) = proposed limit for take-off | reported, no mark |

At most two tries. A second one only for a fault of the picture model, never to pass a mark.

**How the shadows are made.** Standing things are found in the camera photo itself: dark structures narrower than 13 m (crowns, hedges, orchard rows) and bright compact spots of 20 to 400 m2 (roofs). Looked at on VER-2 and VER-3 before this was written: single trees, hedges, orchards and houses are found. A point is in shadow if something towards the sun reaches above the line to it; tops stay lit; shadow edges about 0.6 m soft.

**Guesses, no measurement behind them:** heights 3 to 12 m, drawn evenly (one per 6 m cell in crowns and hedges, one per roof); the thresholds that find the things (25 % darker, 50 % brighter than around); darkness: in shadow 12, 19, 28 and 42 % of the sunlit brightness at 45, 25, 15 and 8 deg (clear air, sky light a tenth of the beam). Haze would make shadows weaker, so this is on the hard side.

**Known faults of the model:**
- The camera photos are not from noon: sun at 33 deg (1 November) and 45 deg (24 November), the maps at 49 and 33 deg. Their own shadows cannot be taken out and stay beside the new ones; so E45 is not free of change.
- Part of what is found is itself shadow or noise (the photo of 1 November is noisy, more so in dark orchards), so things may stand too densely there. Density is reported with the result.
- Things stay flat in the picture: no lit or dark side faces, no leaning with the view. Hills cast no shadow. Less light means no more noise or smear here.

Resume: `weather_fly.py fly --condition sun --places VER-1 VER-2 VER-3 VER-4 --push`, then `weather_score.py --condition sun`.

### Result, low sun, try 1 (192 flights, `sun.md`, `sun_diag.txt`)

L1 met at every level (0 hazardous, 0 misleading, both bounds). L2 met at every level (0 wrong of 4,915 accepted matches). Trusted time against clear, fixed 4 m: 19 % at 45 deg, 9 % at 25, 3 % at 15, 15 % at 8. No level keeps three quarters, so by the rule above there is no usable sun height.

**This is not a limit for take-off: the picture model is wrong, on the hard side.** Checked after the flights, because 45 deg should be close to clear and is not:
- Shadows computed for the photo's own sun should already be dark in the photo. The model wants 12 to 15 % of the sunlit brightness there; the photos show 52 to 96 %, and just as much on the side facing the sun as on the side away from it (difference at most 0.04). So the shadows it draws are not where, or not as dark as, real ones.
- Likely reason, not proven: dark fields, hedges and real shadows are taken for things 3 to 12 m high (median 16 % of the ground).
- Real sun change in the clear twins (map to camera photo, elevation / azimuth): 1023 to 1101, 49 / 220 to 33 / 235 deg, trusted 66 to 74 %; 1023 to 1124, 49 / 220 to 45 / 155 deg, 44 %; 1101 to 1124, 33 / 235 to 45 / 155 deg, 4 to 10 %. So a sun at 33 deg from the same side did no visible harm, while the model at 45 deg leaves 6 to 26 % on that first pair. The pairs with the sun from another side do worse; that may be the shadows, or the season and the camera: three photos cannot tell.

What stands: with ground changed this much the filter refuses and does not lie (without attacks). What does not stand: any number for how low the sun may be. Sun below 33 deg is not covered by any real photo here. Why 8 deg does better than 15 deg is not explained (its shadows are less dark, 42 against 28 %).

Try 2 is not flown. How to choose the standing things is a new guess that would decide the limit. **Closed 2026-12-25, 17:55 UTC, by decision of the main session: no second try;** it looks at real photo pairs with known sun positions instead.

## Added 2026-12-25, 17:57 UTC: level against silent odometry errors (`sim/s0/nav_system_motion1.py`), written before any form was run

Ordered by the main session after M1 of "moving ground" was missed. Round 12's estimate and use of matches stay as they are; only the promised level gets `v * max(0, time since the last used match - t0)` more. A replay, no pictures (`weather_motion_fix.py`).

| # | Mark | Limit |
|---|---|---|
| R1 | The 3,888 runs with a planted speed, each map bound, and the runs without far matches as in M1: hazardous | 0 |
| R2 | The same with fresh starts and directions (seed 20261227), run once, only for the chosen form: hazardous | 0 |
| R3 | Trusted time without a planted speed against round 12, each of: 48 clear Veraval flights (both bounds), `india_real/day`, `india_real/hard` (68 flights each, VER-* only, commit 10d6d6d, fixed 4 m) | at most 1.0 point lower |
| R4 | Hazardous and misleading without a planted speed, the same sets | 0 and 0 |
| - | Misleading outputs left of round 12's 94 (4 m) and 19 (check bound) | reported |

- **Choice of v and t0** on VER-1 and VER-2 only (it holds the one bad run; a part without it could choose nothing). Grid: v 0.1, 0.2, 0.5 m/s (the speeds planted; the odometry spec's 0.05 m/s is already in round 12), t0 0, 2, 5, 10, 15, 20, 30 s. Allowed: 0 hazardous, R4 met, trusted time at most 0.8 point lower on each set of R3. Of those the one with the fewest misleading outputs (both bounds together), then the smallest loss. All 21 are reported.
- At most two tries (a try = one kind of term). If no form meets R1 and R3 together: say so and stop.
- Known before: round 12 on all of these flights (4 hazardous, 94 and 19 misleading; 0 and 0 without a planted speed; trusted 40.5 / 28.5 / 30.0 / 4.7 %), and which runs were bad. No output of any form with the new term.
- VER-3 and VER-4 are therefore not unseen; only R2's starts are, on the same flights.

### Result, try 1: v 0.5 m/s after 20 s (`motion_fix_tune1.txt`, `motion_fix_final1.txt`, `motion_fix_fresh1.txt`, `motion_fix_left1.txt`)

8 of the 21 forms passed on VER-1 and VER-2; the rule chose v 0.5 m/s, t0 20 s.

| # | Mark | Result |
|---|---|---|
| R1 | 0 hazardous, 3,888 runs a bound | met: 0 / 0 (round 12: 4 / 4, one run) |
| R2 | 0 hazardous, fresh starts, run once | met: 0 / 0, **but round 12 without the term has 0 / 0 there too: this run says nothing about the repair** |
| R3 | at most 1.0 point of trusted time | met: clear 0.01 and 0.01, day 0.03, hard 0.03 |
| R4 | 0 hazardous, 0 misleading without a planted speed | met on all sets |
| - | misleading left | 63 of 94 in 5 of 7 runs (4 m), 0 of 19 (check bound); fresh starts 53 of 53 (4 m), nothing gained |

**All marks are met, yet the hole is only partly closed.**
- The proof rests on one single hazardous run, and that run was in the part used for choosing.
- The margin is thin: largest error while trusted 14.1 m (alert limit 15 m). The rule asked for the smallest loss among equals and so took the longest grace that still worked; t0 30 s fails. Forms with more margin were allowed too, for example 0.2 m/s after 10 s: 11.3 m, 0.1 to 0.4 points lost on the tuning part. Not taken: the rule was fixed before.
- All misleading outputs left have a last used match 0 to 7 s old: matches are being used while the false speed pulls the position 9 to 14 m off. No term that waits for missing matches can see that. They stayed under 15 m here, by no rule that guarantees it.
- The level is never lower and the estimate is the same, so hazardous outputs under attack cannot rise; whether they fall was not counted.

Try 2 not used. `nav_system_motion1.py` is a candidate only; round 12 is unchanged and in use.

## Added 2026-12-25, 18:13 UTC: harder test, and second and last try against silent odometry errors, written before its first run

Ordered by the main session: the test before had one hazardous run, too few to prove a repair.

**The test (`sim/s0/weather_motion_hard.py`).** The same 144 stored Veraval flights (48 clear, 48 with 15 %, 48 with 30 % water), both map bounds. False speed 0.3, 0.5, 0.8 m/s for 30, 60, 120 s, in a fixed direction or one turning by 1 deg/s to either side; 30 starts per flight (seed 20261228), shared by all speeds and lengths: 540 runs per flight and bound, 77,760 per bound. Beside them each flight as it is, and with the spec's 0.05 m/s all the way in 4 directions.
- New against the test before: a match is absent whenever the filter's own prediction is over 60 m from the truth, frame by frame, as in a real flight. The flights last 130 to 202 s, so the 120 s stretches start at almost the same moment and are partly cut short: many runs are alike, run counts are not independent tests. Flights with a bad run are therefore counted too.
- **Split by place, before looking:** VER-1 and VER-2 for choosing; VER-3 and VER-4 only for judging. `india_real` day and hard: VER-1, -2 for choosing, VER-3, -4, -5, -7, -8 for judging. VER-3 and VER-4 are not wholly unseen: their 63 misleading outputs of try 1 gave the idea for this try.
- Round 12 alone first. Fewer than 20 hazardous runs on the judging part at the fixed 4 m bound: the test is made harder once (0.8, 1.2, 1.6 m/s); if that is not enough either, stop.

**Try 2 (level only; estimate and use of matches as in round 12).** To the time term of try 1 comes a term that grows with a steady pull of the matches: the innovations (match minus the filter's prediction) keep pointing the same way. Which forms are looked at, and the rule that picks one, are added here after round 12's result and before any form is run. The rule will ask for a margin, not for the cheapest form.

| # | Mark, on the judging part, against round 12 | Limit |
|---|---|---|
| H1 | Runs with a hazardous output | at least 90 % fewer |
| H2 | Runs with a misleading output | at least 75 % fewer |
| H3 | Trusted time without a planted speed: clear (both bounds), day, hard | at most 1.0 point lower each |
| H4 | Hazardous and misleading without a planted speed, the same sets | 0 and 0 |
| - | What is left and why; largest error while trusted; trusted time with the spec's 0.05 m/s | reported |

H1 and H2 count at the fixed 4 m bound; at the map check's own bound too if round 12 has at least 20 such runs there, else they are only reported. If a mark is missed, work on this cause ends.

**Round 12 alone (`motion_hard_base.txt`): hard enough.** Judging part, 38,880 runs a bound: 157 hazardous and 3,513 misleading runs at the fixed 4 m bound (in 24 and 48 of 72 flights), 122 and 2,825 at the check bound. So H1 and H2 count at both bounds.

**Forms and rule for try 2, added 18:46 UTC, before any form was run (`nav_system_motion2.py`, `weather_motion_hard2.py`).** Level = round 12's + v * max(0, time since the last used match - t0) + gain * max(0, pull - free). Pull = size of the mean innovation of the matches of the last 10 s, at least 3 of them, else the last value holds.
- Grid: v 0.5, 0.8, 1.0 m/s; t0 5, 8, 10, 12, 15 s; gain 1 or 2; free 2 or 3 m; from all matches that pass the first gates, or only from used ones. 120 forms, and beside them the 15 without the pull term, only to compare.
- Allowed on VER-1 and VER-2: no hazardous run at either bound; misleading runs at least 85 % fewer; trusted time at most 0.7 point lower on each set of H3; H4 met.
- Of the allowed ones: the largest gain, then the smallest free, then all matches before used ones, then the fewest misleading runs, then the smallest largest error while trusted.
- **Why the pull comes first:** looked at on VER-1 and VER-2 with round 12 alone: in runs with a planted speed every hazardous and nearly every misleading output there comes 12 s or more after the last used match. The steady pull seen at VER-3 in try 1 does not occur. So the choosing part can show what the pull term costs, not whether it helps; it is taken as strong as the price allows, and only the judging part tells if it is worth anything.

**Result, try 2 (`motion_hard_tune2.txt`): MISSED. No form is allowed, none was chosen, and work on this cause ends here.** The judging part was opened only for round 12 alone; no form was run on it, so H1 to H4 have no result there.

Choosing part, 38,880 runs a bound, fixed 4 m; the check bound gives almost the same:

| Form | Hazardous runs (round 12: 133) | Misleading runs (2,731) | Largest error while trusted | Largest loss of trusted time |
|---|---|---|---|---|
| 0.7 point of loss, best | 39 (71 % fewer) | 81 | 19.1 m | 0.70 (time term only, 1.0 m/s after 12 s) |
| 1.0 point of loss, best | 27 (80 % fewer) | 85 | 19.1 m | 0.84 (time term only, 0.5 m/s after 10 s) |
| cheapest that would meet H1 and H2 | 11 (92 % fewer) | 37 | 16.5 m | 1.47 (1.0 m/s after 10 s, pull 2 x over 3 m, used matches) |
| cheapest without a hazardous run | 0 | 26 | 14.8 m | 2.01 (1.0 m/s after 8 s, the same pull) |

- My rule (no hazardous run, 0.7 point) was stricter than the marks. It did not decide this: with the marks themselves, 90 % fewer hazardous runs and at most 1.0 point, no form passes on this part either.
- **Why:** round 12 is trusted at a level of 12 to 15 m and the limit is 15 m. The position gets over the limit 12 to 25 s after the last used match (90 % of the hazardous outputs), and pauses of that kind also occur in good flights. The level cannot tell a harmless pause from a harmful one, so safety is paid for in trusted time, mostly in clear flights.
- Misleading outputs alone are easy: every form removes over 93 % of the runs that have one.
- The pull term helps little here for what it costs, as expected on this part; whether it helps where matches keep pulling (VER-3) is not known, because no form was allowed to go there.
- **Try 1 (0.5 m/s after 20 s) does not hold** (`motion_hard_try1.txt`, choosing part): 123 hazardous runs instead of 133, largest error while trusted 22.2 m. Its passed marks came from too easy a test. It is no repair and should not be used as one; it only cuts the misleading runs, 2,731 to 318.
- With the spec's 0.05 m/s all the way round 12 has no hazardous and no misleading output here, and no form has any.
- Open: the hole itself. Round 12 at 0.8 m/s for 30 s or more can be wrong and call it safe; at 0.5 m/s only from 60 s on; at 0.3 m/s never in these runs. The three ways out are the owner's to choose: pay 1.5 to 2 points of trusted time, detect the moving ground in the picture itself, or not trust over water and moving crops.

## Added 2026-12-25, 19:29 UTC: is the planted false speed real? A measurement, no marks (`sim/s0/weather_ground.py`, `ground.md`)

Ordered by the main session. The front half of a visual odometry (corner points, optical flow, one motion fitted with RANSAC, inliers within 1 pixel) on rendered pictures of 12 Veraval flights at 100 m, 60 s each, 2 pictures a second, part of the ground moving. Two versions: a new fit every 0.5 s ("short"), the same points followed over 2 s ("long").

**Typical false speed over 10 s by what really moves in the picture, short / long, m/s:**

| Ground | 20-30 % | 40-50 % | 50-60 % | 70-80 % |
|---|---|---|---|---|
| current 0.3 m/s | 0.06 / 0.01 | 0.12 / 0.10 | 0.16 / 0.18 | 0.22 / 0.29 |
| current 0.5 m/s | 0.08 / 0.01 | 0.20 / 0.20 | 0.25 / 0.30 | 0.38 / 0.50 |
| current 1 m/s | 0.01 / 0.01 | 0.16 / 0.21 | 0.51 / 0.61 | 0.97 / 1.00 |
| current 2 m/s | 0.01 / 0.01 | 0.03 / 0.40 | 0.91 / 1.19 | 1.99 / 2.00 |
| waves, crops | 0.01 | 0.01 to 0.02 | 0.01 to 0.03 | 0.02 to 0.04 |

- **From about half the picture on, a steady current takes the odometry with it**, up to the full speed of the water. Below about 40 % outliers are thrown out well, if the water is fast enough. Slow water (0.3 to 0.5 m/s) moves less than the 1 pixel an inlier may be off in 0.5 s, so the short version averages it in at any share: 0.05 m/s is passed from 20 to 30 % on. Following the points for 2 s cures that below 40 %.
- **Waves and crops (to and fro, zero mean): never above 0.2 m/s, above 0.05 m/s only at the edge** (70 % moving, or 1 stretch in 10 from 50 % on).
- **Traffic: 2 % of the ground does nothing, 5 % now and then, from 10 % on the odometry follows the vehicles at full speed.** Vehicles have the best corners: at 10 % of the ground 51 to 73 % of the points are on them. 10 % is far more than a road gives; it needs a full car park all driving the same way.
- So the false speeds planted before (0.3 to 0.8 m/s for 30 s and more) are real over wide flowing water, not over crops, waves or roads. Planted on the clear flights and those with 15 % water they were harder than life.

**Guesses:** speeds of all kinds; how foam looks (dark water, 20 % soft contrast, 5 % bright flecks), waves 0.5 m to and fro every 5 s, 40 m long; crops 0.2 m at 0.7 a second; vehicles 2 to 10 m long, random grey, all one way or half against half. Where water shows nothing to follow, points stay on land and the false speed is smaller. Gusts running over a crop as a travelling pattern, foam that forms and dies, and glitter are not in it.

**Limits:** camera pose, height and relief are taken as known, so only the effect of the moving ground shows (still ground 0.01 m/s). No accelerometer: a jump by 5 to 15 m/s (traffic) would be noticed by one, a current entered slowly would not. In the long version even still ground keeps only 66 % inliers (following in four steps adds up small errors), so it could be built better than here. Ground texture is a 1 m photo, softer than real ground. All four places were used, VER-3 and VER-4 included.

## Added 2026-12-25, 19:31 UTC: warning against moving ground (`sim/s0/weather_ground_warn.py`), marks written before its first run

Part 2 of the order; its condition (false speeds of 0.3 m/s or more occur) is met. The warning may use only what the odometry has itself: share of points thrown out, a second group of points that agree with each other, its size and its motion against the first.

| # | Mark | Limit |
|---|---|---|
| G1 | Records of 60 s with a false speed of 0.3 m/s or more, in which the warning comes within 10 s | at least 95 % |
| G2 | False alarms over still ground, calm; and in gusts of 6 m/s (exposure 8 ms, vibration 0.3 deg, as level L2 of the gust flights) | at most 1 per hour each |
| - | Replay with the warning told to the filter like a lost odometry: trusted time on the 48 clear flights; which records are missed and why; alarms over waves, crops and sparse traffic | reported |

- **Counting, G1:** false speed as in part 1 (summed shift over 60 s), of the version the warning belongs to. The 10 s run from the first moment at which the false speed over the last 4 s is 0.3 m/s or more to the raising of the warning; a warning that is already standing at that moment counts as found. A warning stands for 10 s after its cause is last seen. **G2:** an alarm is a new raising; hours are those of the judging part.
- **Split:** choosing on VER-1 and VER-2 (still ground of all their 24 flights, and part 1's records there); judging on VER-3 and VER-4: still ground of all 24 flights, moving ground on 12 flights that part 1 did not use (current 0.3 to 2 m/s at 10 to 70 %, traffic at 5, 10, 20 %, waves and crops at 40 and 70 %), looked at only once the form is fixed. Part 1's table did include other flights of VER-3 and VER-4.
- At most two tries. The form and its numbers are added here before the judging part is opened.
- Expected weakness, said before: with nearly the whole picture moving there is no second group left to see.
- Detection is tried in calm air only; gusts are used for false alarms.

**Try 1, form and numbers fixed before the judging part was opened** (`sim/s0/weather_ground_alarm.py`):

- Every fit gives an arrow of length 1, the direction in which the second group of points moves against the first; none if the group is too small or too slow. The arrows of the last fits are averaged (direction doubled, because the two groups can swap roles). Warning if the average is long enough, in any one of three parts:

| Part | Fits over | Second group at least | faster than the first by at least | Fits averaged | Average at least |
|---|---|---|---|---|---|
| normal | 0.5 s | 6 % of the points | 0.7 m/s | 10 | 0.6 |
| slow water | 2 s | 8 % | 0.35 m/s | 4 | 0.6 |
| traffic | 0.5 s | 3.5 % | 3 m/s | 6 | 0.15 (one is enough) |

- The warning reads both kinds of fit; found or missed is counted for the false speed of each kind separately. G1 must hold for both.
- On the choosing part, same settings as the judging part: 96.7 % and 97.1 % found; no false alarm in 1.1 h calm and 1.1 h gusts. These numbers are chosen on that part and so are too good. An earlier form, which averaged the speed itself, found 93 to 94 % and was replaced during choosing; that does not count as a try, the judging part was closed.

**Try 1, result on the judging part (VER-3, VER-4): MISSED.** Tables: `results/weather/ground_warn.md`.

| Mark | Fits over 0.5 s | Fits over 2 s |
|---|---|---|
| G1, at least 95 % found within 10 s | **90.6 %** (155 of 171): missed | 95.2 % (197 of 207): met |

| Mark | Calm | Gusts |
|---|---|---|
| G2, at most 1 false alarm an hour | 0 in 1.10 h: met | **2 in 1.10 h, 1.8 an hour**: missed |

- Missed records: mostly water at 0.5 m/s over 60 to 70 % of the ground (the still points left are few and move only a little against the rest), and one-way traffic of 15 m/s over 20 % of the ground. Water of 1 m/s and more: 82 of 83 records found (0.5 s), 94 of 94 (2 s).
- The warning also stands over waves (17 to 59 % of the time), hardly over crops (0 to 8 %), and always over traffic, also where the odometry is right (5 % of the ground): costly in trusted time there, not wrong.
- 1.1 h is short: 2 alarms in it are compatible with a true rate of 0.2 to 6.6 an hour (with the choosing part: 2 in 2.2 h).
- **No second try was made.** With all 48 flights opened, about 36,000 combinations of the same idea that find over 93 % were compared. The best with at most one false alarm in 2.2 h of gusts reaches 95.1 % and the best without any 94.8 %, on the very records they are picked from. On new flights that would pass only by luck.

**Cost in trusted time** (reported, no mark; `sim/s0/weather_ground_cost.py`, table `results/weather/ground_warn_cost.md`): the 48 clear flights replayed with the warning told as `odo_lost` to the filter of branch gnss-denied (10d6d6d).

- Calm: no warning on any of the 48 flights, so no cost. With the two false alarms of the gust records laid over the clear flights: -0.65 points at the 4 m map bound (40.47 to 39.82 %), -0.14 at the map check's own (28.50 to 28.36 %).
- One false alarm of 11 s costs 21 s (4 m) or 17 s (map check) of trusted time on average. While the warning stands, as over water, waves or traffic, almost nothing is trusted (0.9 % and 0.6 % left with a warning from 20 s to the end).
- No hazardous and no misleading output in any of these replays. They contain no moving ground: whether the warning prevents hazardous outputs over water was not flown.

## Added 2026-12-25, 21:45 UTC: warning against moving ground, second and last try, and flights over wide water; marks written before the first run

A new idea, not a new limit: the inertial sensor does not feel a false speed. The change of the odometry's velocity is compared with the integrated acceleration, (a) for jumps, (b) for a slow build-up over the last 5 to 10 s and longer, together with the arrows of try 1. G1 and G2 stay as they are. After this try the cause is closed, whatever comes out.

**Inertial model (assumptions, no flight log behind them):** tilt error 0.2 deg (1 sigma each axis, 0.034 m/s2, the one the filter is told), changing slowly (60 s); accelerometer bias left after calibration 0.05 m/s2 (1 sigma each axis, fixed in the vehicle for the whole flight; about a quarter of the +-20 mg zero offset that the maker's table of a common flight-controller sensor, ICM-42688-P, seems to give); noise 0.005 m/s2 per root Hz calm and 0.02 in gusts, well above the sensor's own 70 ug (0.0007), for vibration. The odometry gets the simulator's own errors: 5 cm a step, 0.5 deg/min, scale 1 %. Height, relief and gyro errors are left out, as before; relief would add to the difference between odometry and inertial sensor, so false alarms may be more frequent in reality.

- **Start:** the inertial sensor can only tell a change. Every record with moving ground is therefore preceded by 10 s of the same flight over still ground (the first 10 to 20 s of the still record), then all ground of the setting moves at once. That is kinder to the inertial part than a slow entry over a shore; the flights over wide water have the slow entry. The 10 s and 60 s of G1 are counted as before.
- **Split:** choosing on everything opened so far (48 flights still, calm and gusts; 24 flights moving). Judging once, on new loops with new noise over the same photos (k + 300000): still ground on 48 flights calm and 48 in gusts (about 2.2 h each, 4.5 h in all), moving ground on 12 flights with try 1's settings. Form and numbers are added here before that part is opened.

**Wide water, the question that matters more:** new flights (k + 300000), 30, 50 and 70 % of the ground under water that moves at 0.5, 1 and 2 m/s from the first second to the last. Matches: this branch's matcher on pictures with that water (standing water, same shore). Odometry: the simulator's errors plus the false shift measured on the pictures, once with the fits over 0.5 s, once with those over 2 s. Filter: branch gnss-denied at 10d6d6d, frame by frame; a match counts as absent where the filter's own prediction is over 60 m off. Without the warning, and with it told as `odo_lost` from the moment it is raised.

| # | Mark | Limit |
|---|---|---|
| W1 | Runs with a hazardous output (error > 15 m, level < 15 m) with the warning, against the same runs without it | at least 90 % fewer |
| - | Control: hazardous runs without the warning | at least 20, else the test shows nothing |

- Counted for each kind of fit and each map bound (fixed 4 m, the map check's own); W1 must hold in every one of the four that has at least 20 hazardous runs without the warning, and at least one must have them. Misleading outputs and trusted time are reported for both, also over the same water with an odometry that is not dragged.
- 24 flights (every other one), 216 runs per kind of fit and bound. If no cell reaches 20 hazardous runs without the warning, the other 24 are flown too; this is decided before any run with the warning is looked at.
- Guessed as before: speeds, look of the foam. Water glint is in the matcher's pictures, not in those of the odometry.

**Second try, form and numbers fixed before any new flight was opened** (`sim/s0/weather_inertial.py`):

- Arrows as in try 1, with other numbers: normal (6 % of the points, 0.7 m/s, 10 fits, average 0.7), slow water (5 %, 0.45 m/s, 5 fits, 0.45), traffic (2.5 %, 3 m/s, 6 fits, 0.3, so two that agree instead of one).
- Inertial part: the difference between odometry and inertial velocity, averaged over 1.5 s, is compared with its values at all earlier times without a warning, up to 60 s back. Warning if it changed by more than 0.3 m/s + 0.3 m/s2 times the time between. On still ground it changes by up to 1.4 m/s in 5 s and 2.7 m/s in 10 s, almost all of it from the assumed tilt and bias; so a slow build-up of 0.5 m/s cannot be seen this way, and water at 0.5 m/s stays with the arrows.
- On the choosing part (all 48 + 24 flights opened before): 96.8 % and 97.8 % found, no false alarm in 2.2 h calm and 2.2 h gusts. On try 1's judging flights alone, which are part of it: 95.3 % and 96.6 %. Chosen there, so too good.
- The same warning is used over wide water, there with each flight's own odometry errors.
- **Added 2026-12-25 while the new flights were being recorded, before any was judged:** the recorder stopped at flight VER-4_1101_1124_100d (k 503230). There the loop slows to 0.2 m/s and, because the simulated nose follows the direction of flight, turns 133 deg within half a second; no point can be followed, and the recorder could not handle an empty list. It now writes such a fit down as failed (as it already did below 8 points). The flight stays in; no mark, number or form is changed. A failed fit counts as "no false speed" and "no arrow" in the judging, so it can neither help nor hurt the warning.
- **Added 2026-12-26, before any flight over wide water was flown through the filter:** the map matches for the three shares of one flight had been made at the same time, in the same work folder, so they overwrote each other's files. It showed as a crash after 4 of 72; those files could have been mixed without a sign of it. All are deleted and made again, the shares of one flight one after another.

**Result of the second and last try (2026-12-26, 48 + 12 new flights, opened once, `ground_warn2.md`): MISSED.**

| Mark | Limit | Result | |
|---|---|---|---|
| G1, fits over 0.5 s | 95 % | 180 of 182, 98.9 % | met |
| G1, fits over 2 s | 95 % | 217 of 219, 99.1 % | met |
| G2, calm | 1 an hour | 0 in 2.19 h | met |
| G2, gusts of 6 m/s | 1 an hour | 3 in 2.19 h, 1.37 an hour | **missed** |

- Three events are few: with 95 % confidence the true rate is between 0.3 and 4 an hour. So it is not shown that the warning is worse than the limit, nor that it is better. The mark is missed all the same.
- The inertial part, the new idea, brought almost nothing here: found 98.4 / 98.6 % without it, 98.9 / 99.1 % with it, and one of the three false alarms is its own. Most of the gain against try 1 comes from the changed numbers of the arrows.
- The four misses are two flights over water at 0.5 m/s on 70 % of the ground, the case the inertial part cannot see.
- No third try: the cause is closed.

**Result, flights over wide water (2026-12-26, `wide_water.md`; without the warning first: `wide_water_control.md`): THE TEST SHOWS NOTHING ABOUT THE WARNING.** The control needed 20 hazardous runs in at least one cell; it has 0, 1, 0 and 0. The first 24 flights had 0, 1, 0, 0 as well, so the other 24 were flown before any run with the warning was looked at.

| 432 runs a row, 48 flights | Hazardous runs without / with | Misleading runs without / with | Trusted without / with | not dragged, trusted |
|---|---|---|---|---|
| Fits 0.5 s, fixed 4 m | 0 / 0 | 78 / 0 | 3.8 / 0.0 % | 6.0 % |
| Fits 2 s, fixed 4 m | 1 / 0 | 86 / 0 | 3.5 / 0.0 % | 6.0 % |
| Fits 0.5 s, map check's own | 0 / 0 | 73 / 0 | 2.2 / 0.0 % | 3.3 % |
| Fits 2 s, map check's own | 0 / 0 | 84 / 0 | 2.1 / 0.0 % | 3.3 % |

- **Why so few:** the picture matches fail over so much water, so the filter hardly trusts itself there, dragged odometry or not. Refusing is a pass.
- **Misleading without the warning, almost all at 2 m/s:** the error is larger than the stated level, with the level above 15 m. The level is too low there by the filter's own promise, but nothing was called safe. With the warning there is none, at the price of all trust: it stands 88 % of the time.
- The one hazardous output (2 m/s, 30 %, fits over 2 s, 4 m) is an error of just over 15 m.
- **Not shown:** ground that drags the odometry while the map matches stay good (dense traffic, a narrow river, water that looks as on the map); there a false speed can still meet a trusted position. Other heights and places, real water, real sensors: not flown either.


## What our visibility figures mean (added 2026-12-28; nothing was flown again)

Our formula, exp(-3.912 x distance / visibility), counts a dark object as visible down to 2 % contrast. Weather services give the distance for 5 %, which is exp(-2.996 x distance / visibility). For the same air their figure is 0.766 times ours:

| Written in our tables | 0.2 km | 0.5 km | 1 km | 2 km | 5 km | 10 km |
|---|---|---|---|---|---|---|
| Weather report for the same air | 0.15 km | 0.38 km | 0.77 km | 1.53 km | 3.83 km | 7.66 km |

So every haze or fog flight here had thicker air than its label says when read as a weather report. The results stay as they are; at the visibility a weather service reports, the picture is clearer than in the flight of the same label.
