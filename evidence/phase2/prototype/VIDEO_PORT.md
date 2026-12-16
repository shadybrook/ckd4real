# Video port

10 December 2026. This page records the interface. It does not add a regulator, a power pad, or an analog OSD chip. The ground side is not designed in this repo.

## What the reference pictures show

The pictures are from the Instagram account `@fpvvegan`. They show a 1S ducted aircraft, goggles, and a digital stats overlay: arm time, a minimum battery of 4.24 V, RSSI, current, milliamp-hours, and blackbox. That overlay is the lesson. The aircraft is not this one. A 1S pack is not the 5 V BEC contract, and those pictures do not name an air unit, a monitor receiver, or a screen.

## Air side, on this board

| Item | Contract |
| --- | --- |
| Signal | USART2, PD5 and PD6, MSP DisplayPort, plus ground |
| Power | Off this board. The air unit takes power from the battery side or from its own regulator, as its datasheet requires |
| Forbidden feed | The receiver 5 V and the GNSS 5 V. A unit that needs either one does not qualify |
| Regulator on this board | None |
| Analog OSD | None. Adding one is a board change and needs a signature |
| Brand | Not locked. Any air unit that speaks MSP DisplayPort on that UART, and that does not take power from the two 5 V ports, is in scope |

The pads already on the verified board are the signal pads. No new copper is added for video power. If a power pad is added later, its current rating and the copper-width assumption are written beside it before it is used. That addition is not part of this page.

## Ground side, not this board

The picture is viewed on an LCD, not in goggles. The ground receiver has to provide a monitor output. HDMI is the usual output an LCD accepts.

A goggle-only path does not meet the screen requirement by itself. Some air-unit families are built around their own goggles and do not publish a monitor receiver. Those families still use the same UART on this board, and they still need a separate way to reach an LCD before they satisfy this page. The brand of the air unit is not the limit. The limit is MSP DisplayPort on USART2, power that stays off the two 5 V ports, and a ground receiver that can drive the screen.

| Item | Value |
| --- | --- |
| Air unit | Candidate: Walksnail Avatar HD, on USART2, MSP DisplayPort, power from the battery side. Not locked. DJI O4 is a mount the frame page names. It uses the same kind of UART and does not replace the LCD path. |
| Ground receiver | Candidate: Walksnail Avatar VRX. Not part of this PCB. Its manual lists HDMI out at 1080p60, 720p100, and 720p60. A screen that cannot take 100 Hz uses 720p60. Ground power is 7 to 25.2 V. |
| Screen | LCD with an HDMI input. Model not chosen. |
| Output from the receiver to the screen | HDMI |

These rows are candidates, not a locked bill. Separation from carbon and from the GNSS antenna stays ASSUMED until the frame drawing exists. The 1 km range stays ESTIMATED until it is flown. Transmit power, import, and line-of-sight rules stay with the operator.
