# How others carry a map on board

2026-12-26. **Read as search excerpts only**; the papers themselves (NTRS, APL, arXiv) are blocked here. "Not found" means not in those excerpts, not that it is secret. Maker's claims are marked.

| System | Stored on board | Size, resolution | How the place is found | Computer | Accuracy | Proven |
|---|---|---|---|---|---|---|
| Mars 2020, Lander Vision System | Photo map from orbit | Source photos about 6 m per pixel ([USGS](https://www.usgs.gov/data/mars-2020-terrain-relative-navigation-context-camera-orthorectified-image-mosaic)); file size not found | Coarse: 128 x 128 pixel pieces against 1024 x 1024 windows, by frequency; fine: 15 x 15 against 100 x 100, by correlation ([JPL](https://robotics.jpl.nasa.gov/what-we-do/flight-projects/mars-2020-rover/terrain-relative-navigation)) | Own Vision Compute Element; details not found | Start error up to 3.2 km, goal under 40 m to the map; landed about 5 m from the chosen spot ([paper](https://doaj.org/article/16ac3ff5095c4aebad1328eafc29cc57)) | **Flown**, Mars, 2021 |
| SLIM (Moon) | Crater maps made from orbit photos | not found | Finds craters in the picture, matches their pattern with the map ([paper](https://www.bohrium.com/paper-details/vision-based-navigation-and-obstacle-detection-flight-results-in-slim-lunar-landing/1066934955608637446-4075)) | not found | All 14 fixes judged right; about 10 m or better before the last avoidance step ([JAXA](https://global.jaxa.jp/press/2024/01/file/jaxa_doc01_20240125_e.pdf)); touched down 55 m from the target ([SciAm](https://www.scientificamerican.com/article/how-japans-moon-sniper-mission-hit-its-mark/)) | **Flown**, 2024 |
| Other lunar landers | Reference maps from LRO photos and laser heights ([NASA LuNaMaps](https://ntrs.nasa.gov/api/citations/20210024816/downloads/LuNaMaps_Scitech2022_Nov19.pdf)) | not found | Map or crater matching | not found | not found | Nothing usable found on Chang'e, Chandrayaan-3, Intuitive Machines |
| OSIRIS-REx (Bennu) | Catalogue of chosen landmarks, each a small terrain model | Number not found | Draws each landmark as it should look now, correlates it with the picture ([paper](https://experts.arizona.edu/en/publications/autonomous-navigation-performance-using-natural-feature-tracking-/)) | not found | Within 1 m of the target; contact 3.5 cm from the forecast | **Flown**, 2020 |
| DSMAC (cruise missile) | Photo turned into **black and white, 1 bit** ([APL Digest 1994](https://www.jhuapl.edu/techdigest/Content/techdigest/pdf/V15-N03/15-03-Irani.pdf)) | Not found | Correlation of 1-bit pictures | not found | "The most precise" of the three fixes there; no number found | In service for decades |
| TERCOM | Heights only | not found | Height profile under the path against stored heights ([overview](https://en.wikipedia.org/wiki/TERCOM)) | not found | not found | In service |
| Vantor (Maxar) Raptor Guide | 3D terrain data | Not published per km2 | Camera against 3D data | "Low-power hardware", no extra parts | Under 10 m RMSE, data 3 m SE90, **maker's claim** ([release](https://www.businesswire.com/news/home/20250325579897/en)) | Maker says demonstrated |
| Lockheed Martin Northstar | not found | Not published | Visual positioning | Jetson NX, AGX Orin ([maker](https://lockheedmartin.com/en-ca/northstar.html)) | not published | not found |

## What our system already does the same way
- **It is this kind of system.** Photo map plus heights on board, own picture laid flat with the assumed position and height, correlated with the map, checked, given to a filter with inertial or visual odometry. Mars 2020 does the same in outline.
- **Correlation, not learned features,** as Mars 2020, OSIRIS-REx and DSMAC.
- **The map is checked on the ground first.** Ours is compared with other dates; the Mars team worked its map error down from over 100 m to under 10 m before launch ([JPL talk](https://colorado.edu/event/ippw2018/mro-ctx-imagery-for-mars2020-cheng-jpl)).

## What they have and we do not
- **A map made for one mission, as a sealed product.** That is what this work builds.
- **A wide first search.** Mars 2020 starts 3.2 km off and searches coarse, then fine. We search 60 m; a flight that has drifted further stays lost. A small map does not cure that; a coarse level inside it could help. Not built here.
- **Chosen landmarks** with a forecast of how well each will match (OSIRIS-REx).

## Ideas taken from here
1. DSMAC: one bit per pixel was enough for a correlator. So test few grey steps after removing local brightness and contrast.
2. OSIRIS-REx: landmarks instead of a full photo, only if time is left.
