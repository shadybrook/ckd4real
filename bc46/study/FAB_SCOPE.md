# From here to fabrication, 24 Dec 2026

"Owner" = only you can do it. Nothing has been ordered, quoted or uploaded.

## BC46 pair (fc10 + esc5): files ready, not signed off

| # | Step | Who |
|---|---|---|
| 1 | First-board limits: full throttle capped at 10 A of motor current per motor (8.5 A on 2S, as before), no 15 A burst, first power-up on 2S with a fan and an oscilloscope | **Decided by the owner, 24 Dec 2026** |
| 2 | ESC: build esc5 as it is and measure, no snubber redesign | **Decided by the owner, 24 Dec 2026** |
| 3 | Correct the release notes: heat figures, bench test with a fan, crystal maker (SOSET, not YXC) | **Done 24 Dec 2026** in the fork session (commit 293bd27, not pushed) |
| 4 | Check the frame: about 19 mm of height, 30.5 mm holes | Owner |
| 5 | Pre-order the video chip RTC6705 (0 in stock, minimum 9), wait for it to arrive | Owner |
| 6 | Upload the panel files, check 21 part rotations in JLC's preview | Owner uploads, Claude can read the preview |
| 7 | Re-read stock for every part on order day | Claude |
| 8 | Sign off and order | Owner |

Steps 3-5 can run at the same time. Step 5 has the longest wait (about 11 days when read on 11 Dec 2026).

**First bench session, changed by the simulation**
- Strong fan (about 10 m/s) on the ESC before any run above 5 A. In still air 10 A passes 110 C after about 45 s.
- 2S first. Scope each low-side transistor with a short ground spring. Go to 3S, then 4S, only if the peak stays under 24 V (80 % of 30 V).
- Skip the 15 A step. Set AM32's temperature limit to exactly 70 C: the hottest transistor can be up to 40 C above the sensor, and AM32 2.22 switches the limit off if it is set below 70.
- The rating is motor current; the board shows battery current. With the output cap at c %, the display may show at most 4 x 10 A x c / 100 (28 A at 70 %), not 40 A. Raising the cap until it shows 40 A models at 159-218 C.
- Before every bigger pack, put `motor_output_limit` back to its low starting value: at the same cap, current rises roughly with voltage squared.
- Added 24 Dec 2026 from the flight simulation (`BOARDS_REPORT.md`): scope **quick throttle jabs** too, since they reach about 35 A for milliseconds even with the cap.
- First **flight** on 3S, not 2S: AM32's low-speed guard leaves almost no lift on 2S at half charge.
- Video transmitter off or at its lowest setting unless a fan is running.

## Board C: files ready, not signed off

| # | Step | Who |
|---|---|---|
| 1 | Measure the 4-inch frame, or accept the standard 36 x 36 / 30.5 mm stack (`C_frame_fit`) | Owner |
| 2 | Secure the main chip STM32F722RET6: 8 orderable on 23 Dec 2026 | Owner |
| 3 | Panel of at least 70 x 70 mm for JLC Standard assembly | **Made 24 Dec 2026**, `boardc_panel/README.md`. Rebuilt after 3b |
| 3b | Reset via moved 0.1 mm away from the USB socket (was 0.258 mm, JLC minimum 0.28) | **Done 24 Dec 2026**; all Board C checks rerun |
| 4 | Rotations in JLC's preview, stock re-read | Owner uploads, Claude reads |
| 5 | Sign off and order | Owner |

Bench check to add: crystal Y1 is rated for only 10 uW of drive, so measure it. The start-up rule passes (0.79 against 1.0 mA/V).

## Parked

All-in-one `aio8`: not manufacturable (stacked and overlapping laser vias, two failed gates).
