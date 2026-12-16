# Motor isolation envelope

ESTIMATED. Default-off and the supply ramp must keep both ESC pins at or below 0.8 V while the MCU pin is driven high. The driven short is required to exceed the 20 mA STM32H743 per-pin absolute maximum; that is the finding, not a pass of the pin. The stuck-enable control must produce a pin above 0.8 V. The 5 V powered-off control is outside the 3.6 V rating. The model does not invent a breakdown current above 3.6 V.

R70 is assumed to be 100 kohm because the capture is not in this checkout. The TMUX1511 internal select pulldown is 6 Mohm. Channels 3 and 4 are copies of the witness.
