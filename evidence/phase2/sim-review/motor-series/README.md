# Motor series resistor

ESTIMATED. A 0 ohm driver is the stiff bound. A 65 ohm driver is the weak bound from VOH = VDD-1.3 V at 20 mA. Harness capacitance is assumed.

The 33 ohm control into the stiff driver sources 87.9 mA. The checker requires that current to exceed 20 mA.

Smallest surveyed resistor that keeps a stiff-driver short at or below 20 mA, and at or below 8 mA when one exists, while a 1.25 µs pulse stays inside ±10% at the assumed 100 pF lead: 470 ohm.
Stiff-driver short current 6.95 mA. Weak-driver short current 6.12 mA.
That current is also at or below the 8 mA ordinary GPIO source current.
At an assumed 470 pF lead this resistor misses the ±10% pulse window. That lead is not covered.
At an assumed 1 nF lead this resistor misses the ±10% pulse window. That lead is not covered.

