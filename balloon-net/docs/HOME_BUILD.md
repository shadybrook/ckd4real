# Build the balloon at home from plastic sheet

This is the Tier L envelope, a **tetroon** (a tetrahedron-shaped bag), built on a terrace or hall floor from sheet you can order online. Every seam is a straight line, and you never have to measure a volume: you size it with `sim/envelope_design.py` and fill it against a bucket of known weight.

Numbers: [`out/envelope_design.md`](../out/envelope_design.md). Cut and seal diagram: [`out/tetroon_pattern.svg`](../out/tetroon_pattern.svg). Rerun with `python3 sim/envelope_design.py` (standard library only) after you change the film, payload or float height.

## 1. What size

The balloon floats where the bag is just full. With 170 g of payload and 250 g of sand, on hydrogen:

| film (weigh 1 m² to tell) | full at 10 km | full at 12 km |
|---|---|---|
| **LDPE/LLDPE 20–25 µm** (18–23 g/m²), the design film | edge 2.41 m, 217 g | **edge 2.66 m, 259 g** |
| HDPE 10 µm painter's drop cloth (9–10 g/m²) | edge 2.28 m, 115 g | edge 2.48 m, 133 g |
| LDPE 30 µm drop cloth (~28 g/m²) | edge 2.57 m, 349 g | edge 2.87 m, 428 g |
| LDPE 50 µm "transparent sheet" (~46 g/m²) | edge 2.93 m, 724 g | too heavy, practice only |

Envelope masses include 12 mm seam overlaps, packing tape over the seams, the appendix and the load patches.

**Recommended build: 20–25 µm LDPE, edge 2.66 m.**
- Cut one sheet **5.33 × 2.32 m** and fold it in half, which needs one side seam. Or cut two pieces of 2.67 × 2.32 m, which need two side seams.
- Volume 2.61 m³, envelope 285 g.

Sizes use the mean GFS atmosphere over India (−75 °C at the tropopause), not ISA. With it, the home build with tape comes out at 2.66 m, the same as the sim's Tier L (2.65 m); build 2.41 m to accept about 10 km.

The 10 µm drop cloth is the lightest option. However, it is crinkly HDPE that runs from any nick, often has pinholes, and is usually recycled. Use it for a second build once your sealing is good.

## 2. Shopping list

Search Amazon.in, Flipkart or a local packaging shop.

**Listings misstate thickness all the time.** Indian listings often give "gauge", where 100 gauge = 25 µm. **Weigh a 1 m × 1 m piece on a kitchen scale** before you cut anything.

| item | look for | ≈ ₹ |
|---|---|---|
| Film | "LDPE film roll 25 micron" / "100 gauge polythene roll", ≥ 2.5 m wide (or 4 × 5 m dust sheets). Clear, not black, not recycled | 300–800 |
| Sealer | impulse sealer, 300–400 mm bar (a 400 mm unit is ~₹3.3k at industrial suppliers) — **or** your clothes iron | 0–3,300 |
| Baking paper | parchment / butter paper roll, for ironing seams | 150 |
| Clear packing tape | 24 mm, to cover each seam on the outside | 100 |
| Fibreglass strapping tape | "filament tape", for the load patch | 250 |
| Appendix | a 10 cm wide lay-flat poly tube, or a long thin polythene bag with the bottom cut off | 50 |
| Straight edge | a 2.5–3 m aluminium level or a straight wooden batten | 0–600 |
| Also | measuring tape, marker, masking tape, scissors, kitchen scale, a bucket, an old bedsheet | — |

## 3. Workspace

- **Floor:** you need a clean, flat floor about 6 × 3 m. A terrace or a cleared hall both work.
- **Prepare it:** sweep it, then mop it, then lay an old bedsheet down. One grain of sand under the film turns into a pinhole when you press a seam over it. Ironically, the sand only belongs in the payload.
- **Wind:** none.
- **Fans:** off. A 5 m sheet of 20 µm film is basically a kite that wants to escape.

## 4. Practise the seal first (30 min, the most important step)

On offcuts, make ten 20 cm seals, then pull each one apart by hand.

- **Good seal:** the film tears or stretches *beside* the seal, and the seal line stays intact. It looks clear and even.
- **Too cold:** the two layers peel apart cleanly.
- **Too hot:** the seal line is thin and stringy, with holes, and the film has shrunk and puckered.
- **With an impulse sealer:** start at setting 3 of 8 and hold for 1 s. Seal the long seams in bites that overlap by 2 cm.
- **With an iron:** use the "synthetic/silk" setting for LDPE, or "wool" for HDPE, which melts higher. Put baking paper above and below the film. Press and slide slowly along the straight edge, about 10 cm/s. Do two passes 5 mm apart: a double seal is cheap insurance.

Also do a **cold check**. Put a sealed strip in a freezer overnight and bend it while it is still cold. Do the same with dry ice (−78 °C) if you can get it, because 12 km is about −45 °C.

## 5. Build (about 2 hours, two people)

1. **Cut** the sheet to 5.33 × 2.32 m. Use masking tape to hold it flat while you mark it.
2. **Fold** it in half along the long side so it lies flat as 2.67 × 2.32 m.
3. **Side seam:** seal the open 2.32 m side, 6 mm in from the edge. You now have a flat tube.
4. **Bottom seam:** seal one 2.82 m end. While doing this, **seal in the appendix sleeve 15 cm from one corner**: slip 5 cm of the sleeve between the layers and seal across both.
   - That corner becomes the **bottom corner**.
   - Leave 30 cm of sleeve hanging outside, and tie it shut with a twist tie for now.
5. **Top seam:** open the tube out at the other end and flatten it **the other way**, so this seal runs at 90° to the bottom seal. The side seam ends up in the middle of the face. Seal it. It is now a tetrahedron: the tetra-pak trick at balloon scale.
6. **Tape:**
   - Run clear packing tape over every seam on the outside.
   - Put a 10 cm patch of tape over all four corners. The seams meet there, and corners are where tetroons tear.
7. **Load patch:**
   - At the bottom corner, lay a star of 6 strips of filament tape, each 25 cm long, fanned out across the three faces.
   - Fold the corner over a 5 mm loop of cord and tape it in. This loop carries the payload, so pull-test it at 2 kg.
8. **Valve (Tier S and L+ only):** in the middle of the face opposite the bottom corner, first stick down a **stress patch**: a 90 mm disc of packing tape, or two crossed layers. WindBorne does the same before cutting its valve hole. Then cut a 40 mm hole through the patch and clamp the valve with its film clamp ring and butyl tape (see [VALVE_AND_BALLAST.md](VALVE_AND_BALLAST.md)). Tape the valve's wire down the outside of the envelope so it can't snag at launch. Valved balloons have no appendix: see §8.

## 6. Leak test with air (the day before)

**Why not fly it on air?** Air in an air-filled sky lifts exactly nothing. Air is only for testing.

1. **Inflate:** fill the balloon through the appendix with a hair dryer on cold, or a vacuum cleaner's blow port. It will lie on the floor as a big 2.8 m pyramid.
2. **Seal it:** clip the appendix shut.
3. **Look:** shine a torch from inside in a dark room, or hold it against the sun. Pinholes glow.
4. **Listen and feel:** squeeze gently and listen along the seams. A wet hand finds leaks you can't see.
5. **Leave it** for 12 h. It should still be taut-ish. Patch any holes with packing tape on both sides.
6. **Store it:** deflate, fold it loosely and keep it in a clean bag.

## 7. Filling: by weight, not by volume

At launch the balloon is **only 31 % full**: 0.69 m³ H₂ or 0.75 m³ He in a 2.22 m³ bag. It should look like a limp, wrinkled sack. That is correct. The gas expands 3.2× on the climb and fills the bag at float, and any extra gas spills out of the open appendix.

1. **Make up the bucket:** put the payload and sand in it, then add water until the bucket weighs **495 g**. That is payload 170 g + sand 250 g + 11 % free lift on the 679 g system. The envelope lifts itself, so it is not in the bucket.
2. **Tie on:** tie the bucket to the load loop.
3. **Fill** through the appendix until the bucket *just* leaves the ground and stays up.
4. **Swap and launch:** take out the water, hang the real payload and sand, and untie the appendix. **The appendix must be open for flight.**

Gas safety:
- **Helium:** comes from balloon-decor suppliers or industrial gas dealers. You need about 0.8 m³, which is a small cylinder.
- **Hydrogen:** never fill with hydrogen indoors, on a terrace or near a road. It needs an open field, no sparks, an earthed cylinder and someone who has done it before, as IMD does at its radiosonde stations.
- **Permission:** the flight itself still needs DGCA/AAI permission and a NOTAM (see the main README). The home build is the easy part; the paperwork is the long pole.

## 8. Valved balloons (Tier S, Tier L+): the WindBorne way

WindBorne fills through the same vent it uses in flight, and its envelopes have no open bottom tube. If a balloon is overfilled, the controller simply vents the extra on the way up. For any balloon with our valve:

- **Leave out the appendix sleeve** in step 4, and seal the bottom seam right across.
- **Fill through the valve.** Command it open (60° on the rotor) and push a hose over the cage. Fill against the bucket exactly as in §7. Then close it and check that the hall sensor reads "closed" before you let go.
- **Size it for the extra weight.**
  - Tier S now flies at WindBorne height, full at 20.5 km ([TIER_H.md](TIER_H.md)). With the RockBLOCK, LiPo, panels, valve and 300 g of sand (1300 g in all) on 15 µm cold-rated mLLDPE it needs an **edge of 5.14 m**: cut 10.29 × 4.46 m from a 6 m roll. Kept at 12 km on 20 µm LDPE it would be 2.96 m (938 g).
  - Tier H (LoRa only, 1143 g) is 4.92 m on the same film: cut 9.87 × 4.28 m.
  - Rerun `sim/mass_cost.py`, which sizes it with `sim/envelope_design.py`, if you change the payload.
- **Fit a Mylar heat shield**, a small pyramid of space blanket over the board and LiPo, shiny side in. It bounces the Earth's warmth back onto the battery at night.
- **Spread the sand out:** hang it in a long thin sleeve above the doser, not one heavy lump. If a plane ever hits it, less mass meets the windscreen in one place.
- **Recovery sticker on every balloon:**
  - the wording: "I am a weather balloon, not dangerous". In English, Hindi, Marathi and Gujarati, as WindBorne does in five languages;
  - a QR code to a found-it form, a phone number, and a promise to pay the return postage.

## Assumptions (ASSUMED in the code)

- **Air:** the atmosphere is ISA + 15 K for tropical India: 30 °C at the ground, −41 °C at 12 km.
- **Tape:** packing tape weighs about 1.3 g per metre of seam.
- **Seals in the cold:** heat seals made at home hold at −45 °C. This is unverified: do the cold check in §4.
- **Gas loss:** the same 0.35 %/h H₂ loss through the film that the simulator uses. The 12 h air test only shows big leaks; weigh a small H₂ test bag daily to get the real rate.
