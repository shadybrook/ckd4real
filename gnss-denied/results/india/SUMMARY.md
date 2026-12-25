# Test on Indian ground: summary for the iDEX entry

**What was done.** Simulated flights at 100 m height over real satellite photos of India. The drone's view comes from a photo of one day, the onboard map from a photo of an earlier day. Development on Veraval; settings and pass marks were frozen in public (commit 76eaa82) before any photo of the two final sites was opened; each final site was flown and scored once.

| | Porbandar | Visakhapatnam | Both |
|---|---|---|---|
| Ground | farmland | town, forested hills | |
| Flights | 80 | 128 | 208 |
| Accepted matches | 9,015 | 28,005 | 37,020 |
| Matches at a wrong place | 0 | 0 | 0 |
| Wrong-place rate, 95 % upper limit | 0.43 % | 0.14 % | 0.11 % |
| Hazardous outputs (over 15 m off without warning) | 0 | 0 | 0 |
| Misleading outputs (error above the system's own limit) | 0 | 0 | 0 |
| Time with a usable position | 26.3 % | 23.9 % | 24.8 % |
| Error while usable: median / 95 % / largest | 1.7 / 3.6 / 5.7 m | 1.8 / 6.0 / 10.5 m | 1.8 / 4.6 / 10.5 m |

**The bad photo.** One more photo of Porbandar (December 27, 2022) is 11 m off as a whole. Used without a check, it led to 158 hazardous and 885 misleading outputs in 40 more flights. Our map check before the flight flags it in all 20 areas it could compare.

![Plot](figures/errors_and_limits.png)
![A typical match](figures/match_veraval.png)
![The bad photo](figures/shift_porbandar.png)

**The entry may say:** tested in simulation on real satellite photos of three Indian sites; no wrong place in 37,020 matches; no misleading position on normal photos; median error 1.8 m while a position is reported.
**The entry must not say:** that we flew in India; "99.9 % accuracy"; that a position is always there (it was usable a quarter of the time); that the system is safe against every deception (slow, creeping false matches still get through) or on unchecked maps.
**Known limit, found on 2026-12-25, after the test:** the photos of each site were taken 8 to 25 degrees off the vertical, all from the same side. Tall things lean the same way in the map and in the simulated camera picture. A real camera looking straight down would see the top of a 10 m tree up to 4.6 m from its place in the map. The numbers above do not contain this error. A real flight needs a map photo taken nearly straight down.
**Credit, required:** Contains Satellogic EarthView data, CC BY 4.0. Terrain: Copernicus DEM GLO-30. No pictures of Visakhapatnam are shown.

Details: [PASS_MARKS.md](PASS_MARKS.md).
