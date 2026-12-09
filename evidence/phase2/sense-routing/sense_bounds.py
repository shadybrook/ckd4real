"""Phase 2 bounded resistor-network checks. Fault transient figures are planning estimates."""

from itertools import product
from math import exp, pi


def corners(nominal, tolerance):
    return (nominal * (1 - tolerance), nominal * (1 + tolerance))


def sense(raw, vbias, rh, rl, rb, rf, rp, ron=0):
    output_path = rf + rp + ron
    unbiassed = (raw / rh) / (1 / rh + 1 / rl + 1 / output_path)
    if vbias >= unbiassed:
        pre = (raw / rh + vbias / rb) / (1 / rh + 1 / rl + 1 / rb + 1 / output_path)
    else:
        pre = unbiassed
    return pre, pre * rp / output_path, (raw - pre) / rh, max(0, (vbias - pre) / rb)


def fmt_span(results, index, scale=1):
    data = [row[index] * scale for row in results]
    return f"{min(data):.6f} to {max(data):.6f}"


normal_limits = ((3.185, 3.415), (0, 1.1))
for channel, rhi, rlo, raw_inputs in (
    ("battery", 112400, 10000, (0, 16.8, 25.2)),
    ("current", 15000, 27400, (0, 3.3)),
):
    components = (
        corners(rhi, 0.0022), corners(rlo, 0.0022), corners(100000, 0.015),
        corners(4700, 0.015), corners(100000, 0.015), (12, 23),
    )
    print(channel)
    nominal = [sense(raw, 2.75, rhi, rlo, 100000, 4700, 100000, 12) for raw in raw_inputs]
    gain = (nominal[-1][1] - nominal[0][1]) / raw_inputs[-1]
    tau = ((1 / (1 / rhi + 1 / rlo + 1 / 100000) + 4700 + 12) ** -1 + 1 / 100000) ** -1 * 1e-7
    print(f"  nominal ADC offset {nominal[0][1]:.6f} V, gain {gain:.6f} V/V")
    print(f"  nominal tau {tau * 1000:.3f} ms, -3 dB {1 / (2 * pi * tau):.1f} Hz")
    for raw in raw_inputs:
        sweep = [sense(raw, vdd - vf, *parts)
                 for vdd, vf, *parts in product(*normal_limits, *components)]
        print(f"  raw {raw:.1f} V, S {fmt_span(sweep, 0)} V, ADC {fmt_span(sweep, 1)} V,")
        print(f"    raw current {fmt_span(sweep, 2, 1e6)} uA, VDD bias {fmt_span(sweep, 3, 1e6)} uA")
    pre_max = 25.2 * max(components[1]) / (min(components[0]) + max(components[1]))
    print(f"  passive-divider ±25.2 V fault source magnitude ≤{pre_max:.6f} V")
    print()

# Hard transient-source upper bound at D; 3 us is an illustrative rectangular pulse.
tau = 4700 * 0.985 * 60e-9
fraction = 1 - exp(-3e-6 / tau)
print(f"3 us positive drain step, ADC increase with D=4.115 V and ADC from 0 V: {4.115 * fraction * 1000:.2f} mV")
print(f"3 us negative drain step, ADC decrease with D=-0.7 V and ADC from 0 V: {0.7 * fraction * 1000:.2f} mV")
print(f"Charge injection at 40 pC typ and 60 nF min: {40e-12 / 60e-9 * 1000:.3f} mV")
print(f"Settled grounded-supply drain leakage at 2.5 nA and 101.5k: {2.5e-9 * 101500 * 1000:.3f} mV")
print(f"Settled grounded-supply drain leakage at 30 nA and 101.5k: {30e-9 * 101500 * 1000:.3f} mV")
vb_nominal_fault = 25.2 * 10e3 * 1.0022 / (112.4e3 * .9978 + 10e3 * 1.0022)
im_nominal_fault = 25.2 * 27.4e3 * 1.0022 / (15e3 * .9978 + 27.4e3 * 1.0022)
print(f"Conservative droop through both bias paths at negative fault with VDD disconnected: "
      f"{(vb_nominal_fault + im_nominal_fault) / 98500 * 1015:.6f} V")
print(f"Whole 25.2 V across min R49 bound: {25.2**2 / (15000 * .9978) * 1000:.2f} mW")
print(f"Whole 25.2 V across one min R45 or R46 bound: {25.2**2 / (56200 * .9978) * 1000:.2f} mW")
