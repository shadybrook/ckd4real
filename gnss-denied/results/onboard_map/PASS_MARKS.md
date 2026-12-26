# A small sealed map for one flight: pass marks

Written 2026-12-26, before any packed map was measured. Simulation over photos, no real flight.

**Question.** Can the map the drone carries be cut to one flight plan, packed small and sealed, without the matchers noticing?

**Data.** Development sites only.
- 12 US development sites, flights stored by `gauntlet.py --patch-dir` at 1 picture per second (the exam flights use 2), patch sizes 80, 70, 60 m. Loops 0, 1, 2 of each site.
- Veraval blocks VER-5 to VER-8 (1 m, three dates): pairs of photos of two dates, the patch cut from the later one with a random place, no simulated flight. Reported beside the US result, judged by the same marks (a), (b), (c).

**Order.** Settings (codec, quality, pixel size, grey steps, tile size) are chosen on **loop 0** only. The marks are then judged once on **loops 1 and 2**, and once more by flying loop 1 again with both the photo and the heights read from the packed file, through the unchanged `navfix.py` (this is the only test in which packed heights shape the patch). Rule of choice on loop 0: the smallest setting with no new wrong match, at least 99 % kept, and (c) met. If none of them reaches (d), the one that keeps most among those that reach (d).

**Words.** Accepted: `frontend.fuse` gives a fix (either way). Wrong: accepted and more than 10 m from the truth. Correct: accepted and at most 10 m off. "Full map": today's `GauntletSite.map_tex`.

| # | Mark | Limit |
|---|---|---|
| a | Pictures where the packed map gives a wrong accepted match and the full map did not | 0 |
| b | Correct matches of the full map that are still correct with the packed map | at least 98 % over all sites; every site is listed |
| c | Distance between the two positions, where both are correct | median under 0.3 m, 95 % under 1 m |
| d | Size of the file, photo + heights + index + checksums, per km2 stored | at most 0.3 MB, mean over the 12 sites; the worst site is listed |
| e | One search window (the largest, with the border the edge matcher needs) read cold, checked and decoded, one core here | under 20 ms at the 95th percentile |
| f | A changed or cut file | refused when opened, every time: at least 1,000 random single-byte changes and 200 cuts |
| g | A tile that goes bad after opening | no position for pictures that need it, never another position than with the whole file: 0 exceptions |

**Changed from the suggestion, before any run:** (g) is added, because (f) alone says nothing about a memory card that fails in the air. (d) and (e) say what exactly is counted. Nothing is made easier.

**Known beforehand.** `test_lock.py` hashes the photos of all 25 exam sites, 13 of them test sites that this work may not fetch. Here only its first part (scorer, promotion rule, manifests) can pass; the photos of the 12 development sites are checked separately. The checksum shows damage and mix-ups; it does not stop someone who builds a new file on purpose, unless the expected file number is given to the reader from elsewhere.

**Tries.** At most two per idea; every one is reported.

## Choice on loop 0, written before loops 1 and 2 were opened (2026-12-26)
First try, 22 settings: only JPEG 50 kept 99 %, at 0.311 MB per km2. Second try, 4 settings (finer AVIF and JPEG steps, heights every 9.6 m in 0.1 m steps instead of 4.8 m in 0.05 m): three of the four pass the rule under 0.3.
- **Judged against the marks: AVIF 50**, 0.6 m, 256 pixel tiles, heights every 4.8 m (loop 0: 0.231 MB per km2, 428 of 430 kept, none new wrong). The smallest that passes the rule.
- **Second candidate, reported beside it:** JPEG 45 with the coarser heights (loop 0: 0.269, 428 of 430), because JPEG is much quicker to decode. It does not replace the first if the first fails; it is listed as what it is.
