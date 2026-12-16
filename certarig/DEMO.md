# Professor demo

Open http://127.0.0.1:8765. Leave the source on **Fresh ngspice**. Read this once before the demo. The spoken lines are the paragraphs in quotes.

The story has three boards:

1. **Board B** is an early 1S concept. It has a circuit model and no PCB. One scenario fails electrically.
2. **Board A** is the earlier Rev C layout. Its saved model includes a supply outage, and the test detects that outage.
3. **Board C** is the current 2–6S design. In the three scenarios included here, the 5 V and core results stay inside their stated windows.

Say this before touching the controls:

> “This is a local test workbench for circuit models I already have. Pressing Run starts ngspice on this computer. The numbers are calculated voltages, not measurements from a built board. A pass means the calculated samples met that check’s rule.”

## 1. Board B: an unfinished concept with a detected failure

Choose **Board B · 1S functional diagram**. The layout says **No CAD**. These blocks are not component positions.

Select **Core voltage** under **Connector bounce · 1 ms**. Read the card aloud:

> “The cell is 3.30 V, and the connector opens for 1 ms at 20.01 ms. The question is whether the core falls below its ride-through floor. This check expects that fall. If it passes, the test detected the drop. That does not mean a physical board survives.”

Click **Run test**. When the trace reaches about 21 ms, the core falls to about **1.063 V**. The result says **Expected fault detected**.

Click **FC**, then follow the logical path **CELL → BAT → SW → DIO → RES → BB → FC**.

> “The arrow is the model’s power order. The reservoir is supposed to hold the computer up while the connector is open. In this 100 microfarad model, it does not hold.”

Open **Explanation** only if there is time. It records the same result and says no physical board was qualified.

## 2. Board A: the earlier board can also detect a fault

Choose **Board A · Rev C**. Select **Core voltage** under **Sustained supply loss**.

> “This is the earlier flight-computer layout. Its supply falls to 0 V from 8 ms until 16 ms. The check expects the rails to drop, so a pass here means the model and the test both saw the outage.”

Click **Run test**. The core falls well below 3.185 V during the outage, and the verdict is **Expected fault detected**. The chart marks **Supply lost** and **Supply restored**.

If asked about the receiver instead, choose **Receiver voltage** under **Unsafe control · regulator defeated**. Its pass means the receiver rail left its window while the core stayed inside its own window.

## 3. Board C: the current design in three modeled conditions

Choose **Board C · 2–6S**. Select the first row, **Buck input voltage**, under **4S full · load step**.

> “Board C has a real PCB layout. The card says a full 4-cell pack is modeled at 16.8 V, and the 5 V load changes from 0.5 A to 2 A at 10.01 ms. The useful question is whether the 5 V output stays between 4.75 and 5.25 V and the core stays within 3.3 V plus or minus 3 percent.”

Click **D1**.

> “D1 is highlighted because it sits on the input node, but it is a protection diode to ground. The logical path goes from J2 to U4. It does not pass through D1, and this arrow is not the copper on the PCB.”

Click **Run test** and let the chart pass the **Load changes** marker at 10.01 ms. The input remains near 16.7 V. Then select **Buck output voltage** and **Core voltage** for the same 4S scenario. The output is about **4.99 V**. The core is about **3.29 V**. Both are inside their windows.

> “I do not call the buck-input pass evidence of regulation. Its window is only 0 to 38 V. The output and core checks are the regulation results. The same model also has a low 2-cell case and a 35 V surge at 6 cells. Those are the three scenarios this workbench solves for Board C.”

## Close

> “Board B showed a real modeled failure. Board A showed that an outage is detected rather than hidden. Board C’s three power scenarios stay inside the limits stated on the screen. All of this is behavioral ngspice. It screens the design before hardware. It does not qualify a manufactured board.”

If the solver is unavailable, switch that board to **Replay**. Say that replay checks saved samples and does not launch ngspice. Do not describe a replay as a fresh calculation.

## What not to say

- Do not say Board C has no faults. Say these three modeled scenarios met their stated limits.
- Do not say the animation shows copper or measured current.
- Do not say 10.01 ms is a speed. It is 10.01 milliseconds.
- Do not say the workbench tested firmware, motors, radio, or a physical PCB.
- Do not rebuild the dashboard live. The reproducible demo is this workbench running the reviewed models.
