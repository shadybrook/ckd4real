# A small sealed map for one flight: result

2026-12-26. Simulation over photos of development sites, no real flight. Marks: `PASS_MARKS.md`, written first. Code: `onboard_map/`. What others do: `LEARNED.md`.

**Short.** The map can be packed about 6 times smaller than lossless, to **0.27 MB per km2**, with no new wrong match and 99.7 % of the correct ones kept. A 21 km corridor fits in about 4 MB. The first choice (AVIF 50) missed the time mark; the second candidate named beforehand (JPEG 45) met every mark on the US sites. On the Veraval photos both **missed** the 98 % mark by 0.1 points. The map is smaller and safer to carry; it does not find the place better.

## Against the marks (US sites, loops 1 and 2, 4,572 pictures)

| # | Mark | AVIF 50 (first choice) | JPEG 45, coarser heights (second candidate) |
|---|---|---|---|
| a | New wrong matches: 0 | 0, met (14 wrong with today's map, the same 14) | 0, met (the same 14) |
| b | Kept: at least 98 % | 1,827 of 1,835 = 99.6 %, met | 1,830 of 1,835 = 99.7 %, met |
| c | Moved: median under 0.3 m, 95 % under 1 m | 0.01 / 0.07 m, met (largest 2.5 m) | 0.01 / 0.06 m, met (largest 1.5 m) |
| d | At most 0.3 MB per km2, mean | 0.231, met (worst 0.404) | 0.269, met (worst 0.510) |
| e | Window under 20 ms, 95 % | **22.2 ms, missed** | 2.8 ms, met |
| f | Changed or cut file refused | 1,000 of 1,000 changes, 200 of 200 cuts, met | the same, met |
| g | Tile bad in the air: no position | 300 windows, 0 exceptions, met | the same, met |

**Flown again** (loop 1, photo and heights read from the file by the unchanged `navfix.py`, 2,220 pictures with 876 correct): JPEG 873 kept, AVIF 871 kept, 0 new wrong in both.

**Veraval,** pairs of photos, 1 m, 2,400 cuts, no simulated flight, photo only (no heights fetched): 0 wrong, positions within the mark (median 0.04 m, 95 % 0.34 m for JPEG), but **97.9 % kept in both, mark missed**. Most of the loss is VER-6, trees and coast (112 of 125 in one pair). 45 to 47 other matches were gained, so the number of matches does not fall; but matches that come and go lie near the acceptance limit.
Second try, after seeing this, on the same photos (so not a fresh test): JPEG 75, 98.8 % kept, 0.199 MB per km2.

**Worst cases.** Idaho conifer forest: 0.51 MB per km2, and all 14 wrong matches, the same with today's map. Five sites (Amboy, Kelso mixed, west Texas, Garden City, Idaho) give 94 % of all correct matches; the other seven say little. Black Rock and Louisiana marsh give none with either map.

## Every setting tried (loop 0, every second picture, 430 correct with today's map)

| Stored | MB per km2 | Kept | New wrong |
|---|---|---|---|
| Lossless PNG | 1.660 | 100 % | 0 |
| WebP 5 / 10 / 20 / 30 / 50 | 0.114 / 0.135 / 0.169 / 0.202 / 0.262 | 94.9 / 95.8 / 97.2 / 97.4 / 98.1 % | 1 / 0 / 0 / 0 / 0 |
| JPEG 10 / 20 / 35 / 50 | 0.118 / 0.180 / 0.254 / 0.311 | 93.3 / 97.4 / 98.6 / 99.5 % | 0 |
| AVIF 20 / 40 | 0.096 / 0.164 | 94.0 / 98.6 % | 0 |
| 0.9 m pixels, WebP 20 / 50 | 0.104 / 0.150 | 94.7 / 96.3 % | 1 / 0 |
| 1.2 m pixels, WebP 30 / 60 | 0.084 / 0.109 | 91.9 / 95.6 % | 2 / 1 |
| 16 / 8 grey steps | 0.548 / 0.364 | 97.9 / 95.6 % | 0 |
| Local contrast in 8 / 4 / 2 steps | 0.709 / 0.454 / 0.410 | 97.4 / 94.2 / 93.3 % | 0 |
| Local contrast, WebP 20 | 0.446 | 98.1 % | 0 |
| *Second try:* AVIF 50 / 60 | 0.231 / 0.318 | 99.5 / 99.8 % | 0 |
| *Second try:* JPEG 45 / 50, heights every 9.6 m in 0.1 m steps | 0.269 / 0.287 | 99.5 / 99.5 % | 0 |

**Storing only what the matchers use did not pay.** Removing local contrast lifts the noise of flat ground to full strength, and noise does not compress. DSMAC's 1-bit idea keeps 93 % and is larger than a plain JPEG. Packed edge channels (8 per pixel) were not tried: they start 8 times larger. Coarser pixels are small but bring new wrong matches.
Heights cost 0.034 MB per km2 finely stored, about 0.011 coarsely.

## Size, time, memory (JPEG 45, one core here)

| Plan at 100 m, bank up to 30 deg | km2, drift 60 m | MB | km2, drift 200 m | MB |
|---|---|---|---|---|
| 1 km out | 1.0 | 0.3 | 1.8 | 0.5 |
| 5 km out | 3.5 | 0.9 | 5.5 | 1.5 |
| 3 x 3 km, lines 300 m apart | 13.6 | 3.7 | 15.9 | 4.3 |
| 21 km corridor | 13.3 | 3.6 | 20.2 | 5.4 |

MB from the mean of 0.269; over dense forest up to twice that. A plan is cut with everything any search window within the drift can touch.

- **Tile size:** 256 pixels. 64 costs half as much file again; 512 saves 3 % and holds nearly twice the memory.
- **Read:** one window with its border 2.2 ms median, 2.8 ms at 95 %, from a file dropped from the cache. The edge channels after it take about 31 ms; packing does not change that.
- **Memory:** the reader holds at most 4 MB of decoded tiles (can be set; tested at 1 MB). One read peaks at 1.1 MB. The 8 edge channels of a window are another 7 MB (334 x 334 x 8 x 4 bytes, calculated).
- **Small Linux computer:** size and memory are no obstacle. Time there was not measured; none was here.
- **Bare microcontroller with a card:** the file would fit; the matchers would not as written. One window is 112 kB as bytes and 0.9 MB as 8 edge channels of one byte each (calculated). Nothing was run on one.
- **Board C** (read only, branch `claude/board-c-and-bc46-aio`): the repository names an STM32F722RET6 and a 16 MB flash chip (W25Q128), described as blackbox memory. No card slot and no RAM size found there. By file size alone 16 MB is about 59 km2, if nothing else used it. The matching belongs on a separate computer.

## Does this make navigation better?
**No. It makes the map smaller, tied to one plan, and safe against damage and mix-ups.** Matches, errors (median 1.7 m, 95 % 5.4 m) and wrong matches are those of today's map. It does not help a flight that has drifted more than 60 m, ground without lasting lines, or a map photo that lies in the wrong place.
What it adds: a file that is refused if one byte is off or if it is not the one for this flight; "no map here" instead of a guess; the map check, date, source and licence travel with the map.
It was already a system of the kind used on Mars. What those have and we still lack is a coarse first search over a wide area. A coarse level would cost little (1.2 m pixels: about 0.1 MB per km2) and could help lost flights; not built, not tested.

**Landmarks instead of a photo** (one try; 2,403 per km2, 16 x 16 pixels of 1.2 m in 2 bits; limit set on loop 0): 0.161 MB per km2 without heights, 1,410 correct against 1,835 with today's map, 7 wrong against 14, error 1.6 m median. 40 % smaller than the photo, a quarter fewer matches. Not worth it as built.

## Limits
- The checksum finds damage and mix-ups. Someone who builds a new file on purpose is stopped only if the expected file number reaches `open_pack()` another way. No signature.
- On maps without older photos the reader keeps the second way shut: the table it needs is not packed yet.
- Not joined to PX4: `reader.pack_front_end()` was run on one bad-tile picture, not in a closed loop.
- `test_lock.py`: scorer, promotion rule and manifests match before and after. It then stops at the photos of the test sites, which this work may not fetch. All 36 files of the 12 development sites match their manifests.
- One machine, one AI, no outside check.

## Found on the way, not repaired: the second way looks at the wrong place
`sim/s0/repeats.py`, `Ground.stable` counts rows from the **north** edge; `px4/chain.py` gives it `map_tex`, whose row 0 is the **south** edge. So on maps without older photos (in use since 2026-12-26) the second way is opened or shut by the look of the place mirrored north to south. At Garden City the answer was different at 23 of 40 random places (`onboard_map/check_mirror.py`). `px4/test_second_way.py` cannot see it: it asks at 240, 240 m on a map of 480 m, the exact middle. Results of `results/second_door/` flown through this path should be looked at again.
