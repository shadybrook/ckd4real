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
