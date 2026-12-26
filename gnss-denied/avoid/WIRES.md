# How much of a wire must the camera report? A measurement, no pass mark

Written 22:37 UTC, 2026-12-25, before the run. **Why:** wires that the depth picture never shows were hit in 17 of 100 worlds, wires it always shows in none (`PASS_MARKS.md`, end). A real camera lies in between. This says how good it has to be, as a requirement for choosing it; it does not make the layer see better.
**How** (`wire_share.py`): worlds with three lines of 6 to 12 mm wires across the way, the layer with moving things (`moving.py`). Of every wire point only a share is reported: "points", each on its own; or "pictures", the whole wire in that share of the pictures and not at all in between (light, background). What is not reported shows what lies behind. 60 worlds each (21,300 to 21,359), shares 30, 10, 3, 1 % of the points and 50, 20, 10, 5 % of the pictures.
**Read with care:** the picture has 64 x 48 points; a wire of 1 cm at 10 m fills a fiftieth of a point's width. "Reported" here means the camera gives a distance for the point it crosses. Only a real camera in front of a real wire tells which share that is.

## Result, 00:13 UTC, 2026-12-26

| Reported | Share | Worlds with a hit (all on wires) | Arrived |
|---|---|---|---|
| points, each on its own | 30 % | 2 of 60 | 95 % |
| points, each on its own | 10 % | 10 of 60 | 83 % |
| points, each on its own | 3 % | 13 of 60 | 78 % |
| points, each on its own | 1 % | 14 of 60 | 77 % |
| whole wire, in this share of the pictures | 50 % | 6 of 60 | 90 % |
| whole wire, in this share of the pictures | 20 % | 11 of 60 | 82 % |
| whole wire, in this share of the pictures | 10 % | 12 of 60 | 80 % |
| whole wire, in this share of the pictures | 5 % | 13 of 60 | 78 % |

Every point, every picture (`moving_judged/try2_wires.json`, the same layer, other worlds): 0 of 60.
- **The camera has to show nearly every wire in nearly every picture.** With 30 % of the points 2 of 60 are still hit, with every second picture 6 of 60. At 10 % of the points or every fifth picture the layer hardly helps: 10 and 11, against 13 or 14 where next to nothing is reported.
- 60 worlds per line: neighbouring lines cannot be told apart (2 of 60 can be 0.4 to 11.5 % in truth).
- **What a share means in readings.** The simulated picture is coarse and a point sees a wire only if its ray hits it. So even at 100 % one level wire across the view gives only 1.7 readings per picture at 15 m, 2.4 at 10 m, 4.8 at 5 m, 8.3 at 3 m. 30 % is therefore 0.7 readings per picture at 10 m, or 11 a second.
- **Requirement for choosing a camera, to be measured in front of a real wire of 6 to 12 mm:** more than one reading on the wire per picture at 10 m and more than two at 5 m, over the whole width of the view, after the picture has been made smaller by keeping the nearest value. That is a demand on true readings, not on resolution. Below it wires need another answer: a wire detector on the grey picture, a map of power lines, or a height above them.
- **Where it is lost:** the layer keeps a reading for 0.7 s, and nearer than 3.5 m for up to 6.5 s, but only until a newer picture looks through the place. A wire that is reported now and then is looked through all the time and so forgotten each time. The single readings of a second or two, taken together, would lie on one straight line. Looking for that line is the next thing to try, on new worlds and with marks first.
