# Which Indian terrain no test covers

2026-12-24 18:20 UTC. From data already held, no download. The list of terrain types is general geography, put together by hand; how much of India each one covers was not measured. Percentages: share of the time with a usable position, without attack. US sites: round 17 in the locked exam (`results/gauntlet/score_stripexam_memory1.json`), all with 0 hazardous and 0 misleading outputs. Indian sites: round 12 (`veraval_100.md`, `porbandar_100.md`, `visakhapatnam_100.md`). "Map refused": our map check did not accept the map there, so nothing was matched on purpose. They only say how similar ground behaved, not how the Indian ground will.

| Terrain in India | Nearest ground we have flown (simulated) | Flown over Indian photos? | What is new about it |
|---|---|---|---|
| Small irregular fields, dry season (Gujarat coast) | Veraval 41 %, Porbandar 26 % (round 12) | yes, two places | other regions, wet season |
| Hill forest, Eastern Ghats | Visakhapatnam's forest blocks 23 % (round 12) | yes, one place | - |
| Mid-size town | Visakhapatnam's town block 30 % (round 12) | yes, one block | - |
| **Flooded rice fields** (Ganga plain, deltas, Assam) | none; dry relatives mississippi_delta 0 % (map refused), central_valley 19 % | no | mirror-like water, plots alike, changes within weeks |
| **Near-identical irrigated plots** (Punjab, Haryana) | champaign 0 % (map refused), central_valley 19 %, chandler 0 % | no | small plots of one size: could lock one plot over |
| **Terraced hillsides** (Himachal, Uttarakhand, Nagaland) | none | no | repeating steps and steep ground together |
| **Tea, coffee, coconut, palm plantations** | none | no | even rows, few edges |
| **Braided rivers and sand banks** (Brahmaputra, Kosi) | none | no | the ground itself moves every monsoon |
| **Dense megacity, informal settlements** | wichita 0 %, garden_city 90 % | no | much denser, taller, small roofs |
| **High Himalaya: snow, glaciers, steep valleys** | rocky_mountain 37 %, idaho_conifer 0 % | no | snow hides the map; relief far beyond our sites |
| Cold desert (Ladakh) | craters_moon 73 %, monument_valley 88 % | no | thin air, strong relief |
| Thar desert: dunes | kelso_dunes 0 %, white_sands 44 % | no | dunes move; we expect mostly refusals |
| Salt flats (Rann of Kutch) | bonneville 0 % (map refused), black_rock_playa 0 % (map refused) | no | flooded part of the year; nothing to match |
| **Salt pans, fish and shrimp ponds, backwaters** | none | no | rectangular water, plots alike |
| Mangroves and tidal delta (Sundarbans) | louisiana_marsh 0 % (map refused) | no | the outline changes with the tide |
| Dense evergreen forest (Western Ghats, North-East) | ozarks 0 %, west_virginia 0 % | no | closed canopy, few edges |
| Deccan plateau: scrub, rock, black soil | gila_bend 91 %, west_texas 89 %, amboy 88 % | no | probably our easiest case; never checked |
| Ravines (Chambal) | badlands 0 % | no | - |

**In short:** three of these 18 types have been flown over Indian photos. Eight have no relative at all or only a poor one, in bold. Not covered anywhere either: a map from the dry season against a flight in the monsoon.

**Most useful next, in this order:**
1. **Flooded rice fields and near-identical plots.** Much farmland looks like this, and it holds the most dangerous mistake: a match one plot over that looks perfect.
2. **Terraces and plantations.** The same danger, on slopes.
3. **Dense megacity.**
4. **Braided rivers, snow, dunes, salt flats.** We expect refusals. What has to be shown is that the system refuses.

**Phayeng** (Manipur), the planned unseen proof, is not on this list: it stays closed until its one test. Development ground for the types above needs other photos, each with two dates. That is a download and needs the owner's yes; candidates by name, size, licence and date come first.
