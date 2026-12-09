# Accessory envelope notes

ESTIMATED. Behavioral ngspice envelope, not a vendor macromodel.

Copper assumption for tj_udfn: Diodes AP7361C Note 9, U-DFN3030-8 on a 2 x 2 inch FR-4 board with the minimum recommended pad and thermal vias. This is not the 46 mm flight board. tj_sot223 uses the datasheet SOT-223 reference of 110 C/W and is the rejected package. The continuous limit in this review is 125 C at 70 C ambient. Thermal shutdown in the datasheet is 150 C typical.

Forced-PWM switching ripple is not in this averaged model. The 50 mV figure in the TPS63070 datasheet is the PFM comparator ripple and is not applied here.

The slow load-step row is a 20 us loop bound. It is not the primary gate.
