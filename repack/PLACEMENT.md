# Placement choice

Placement A is the one to build. Placement B is not.

The front of the verified board has no free rectangle for the ADG7421F. The left edge is the buzzer parts, the GNSS connector, and the H1 mounting hole. Shrinking the dividers to 0402 does not shrink the switch. That is why placement B stops.

The back does have room, once front-side parts are not treated as blocking it. A back-side part can sit opposite a front-side part. The copper that matters is vias and back-side tracks. That search finds a clear 3.2 × 3.7 mm courtyard, including around (92.5, 80.0). The earlier “no site” result counted front courtyards against a back-side part, which is why the build stopped.

The next sense copy places the switch on the back at that courtyard, with a 0.15 mm escape off the outer end of each pad, and does not reuse `repack/sense/`.
