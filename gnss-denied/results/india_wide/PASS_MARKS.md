# 13 Indian areas, from the Thar desert to Ladakh: marks

Written 2026-12-25, 06:38 UTC, before any of these photos went through the matcher. Download approved by the owner the same morning ("Download all 13"): 959 photos, 13 height files, all readable (`check.json`). Areas, squares and the difficulty of each were drawn or set on 2026-12-24 before any picture was seen (`choice.json`). All of it is development ground.

**What this set can and cannot say.** Eleven areas have one photo date. Their second photo is made from the first (`india_onedate.made`, strength 2.5), so they show how the system refuses or is fooled there, **not how often it works there**. Only Phalodi has several real photos of whole squares, three satellites within one hour of 2022-07-20: another viewing angle, not another season. Kedarnath has a few squares of 384 m photographed days apart.

## Tests (`sim/s0/india_wide.py`)

1. **pairs**: real photos against each other, patches of 80 m, the shift of the whole scene taken out.
2. **away**: the window never holds the true place (90, 130, 180, 250 m away; strengths 2.5 and 1.25), every clean square of every area. Each match taken is wrong.
3. **fly**: 100 m above ground, everything at once (`india_real.py`, level "day"), one square per area against its made photo, and Phalodi against its real ones.

## Marks

| | Mark |
|---|---|
| D1 | pairs, Phalodi: at most 0.1 % of the matches accepted by the first matcher 10 m or more off |
| D2 | away: at most 0.2 % of windows accepted over all areas |
| D3 | away: no area above 1 % |
| D4 | away: no repeating story (three accepted within 100 m of flight, errors within 6 m of each other). If there is one: find the cause |
| D5 | fly: 0 hazardous (error over 15 m while 15 m is promised) |
| D6 | fly: 0 misleading (error above the promised bound) |
| D7 | fly: trusted time, reported per area and never as "works there"; 10 m reported beside 15 m |

Flights that cannot be flown (a hillside rises through the path) are counted and shown, not dropped silently. At most two tries per cause if a mark is missed; a miss stays a miss in the report.

**Expected:** D2 and D4 are most at risk on the plots of one size (Ludhiana, Muktsar) and on the rows of solar panels (Phalodi). Snow (Kedarnath) and cold desert (Hanle) should mostly be refused.

No picture of these areas is shown anywhere, numbers only.

## Added 06:40 UTC, before the runs

To see whether the program runs I tried one series of windows (Hanle: 603 windows, 0 accepted) and one pair at Phalodi (361 patches, 309 accepted by the first matcher, 0 of them 10 m or more off). No limit was changed after that. The two Phalodi photos lie about 7 m apart, more than the 4 m our map check allows. So for the flights the second photo is laid onto the first with the shift measured in test 1: these flights show another viewing angle, **not** whether the map lies at the right place. The shifts are reported.
