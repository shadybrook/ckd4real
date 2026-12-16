"""Verify the installer connector and front test-pad mapping from native PCB data."""

import argparse
from pathlib import Path

import sexpdata

from link_schematic import entries, singleton


CONNECTORS = {
    'J1': {
        'A1': 'GND', 'A4': 'USB_VBUS', 'A5': 'CC1', 'A6': 'USB_DP',
        'A7': 'USB_DM', 'A8': 'unconnected-(J1-SBU1-PadA8)', 'A9': 'USB_VBUS', 'A12': 'GND',
        'B1': 'GND', 'B4': 'USB_VBUS', 'B5': 'CC2', 'B6': 'USB_DP',
        'B7': 'USB_DM', 'B8': 'unconnected-(J1-SBU2-PadB8)', 'B9': 'USB_VBUS', 'B12': 'GND', 'SH': 'GND',
    },
    'J2': dict(zip('123456', ('GND', 'M1', 'M2', 'M3', 'M4', 'ESC_TLM')), MP='GND'),
    'J3': dict(zip('1234', ('GND', 'V5_RX', 'CRSF_TX', 'CRSF_RX')), MP='GND'),
    'J4': dict(zip('123456', ('V5_GNSS', 'GPS_TX', 'GPS_RX', 'MAG_SCL', 'MAG_SDA', 'GND')), MP='GND'),
}
TEST_PAD_SIGNALS = (
    'V5_IN', 'GND', 'VDD', 'V5_CORE', 'GND', 'SWDIO', 'SWCLK', 'NRST', 'BOOT0',
    'VMON_ADC', 'IMON_ADC', 'AUX_TX', 'AUX_RX', 'BEEP', 'LED', 'V5_CORE', 'GND',
    'TIM4_SPARE', 'BUZ_5V', 'BUZ_SW', 'IMU_3V3', 'M1', 'M2', 'M3', 'M4',
)


def pin_nets(footprint):
    pins = {}
    for pad in entries(footprint, 'pad'):
        number = pad[1]
        if number and (net := singleton(pad, 'net')):
            if number in pins and pins[number] != net[-1]:
                raise ValueError(f'Repeated pad {number} maps to more than one signal')
            pins[number] = net[-1]
    return pins


def check(pcb, protected_adc):
    board = sexpdata.loads(pcb.read_text())
    refs = {next(p[2] for p in entries(fp, 'property') if p[1] == 'Reference'): fp
            for fp in entries(board, 'footprint')}
    actual_interfaces = {ref for ref in refs if ref.startswith(('J', 'TP'))}
    expected_tp = {f'TP{i}': name for i, name in enumerate(TEST_PAD_SIGNALS, 1)}
    if protected_adc:
        expected_tp.update(TP10='VBAT_SENSE_IN', TP11='ESC_CURR_IN')
    expected_interfaces = set(CONNECTORS) | set(expected_tp)
    if actual_interfaces != expected_interfaces:
        raise ValueError(f'Unexpected interface count or refs: {actual_interfaces ^ expected_interfaces}')
    for ref, expected in CONNECTORS.items():
        fp = refs[ref]
        actual = pin_nets(fp)
        if actual != expected:
            raise ValueError(f'{ref}: expected {expected}, found {actual}')
        print(f'{ref} {fp[1]}: ' + ', '.join(f'{pin} {actual[pin]}' for pin in expected))
    for ref, expected in expected_tp.items():
        fp = refs[ref]
        pads = entries(fp, 'pad')
        if len(pads) != 1 or pin_nets(fp) != {'1': expected}:
            raise ValueError(f'{ref} does not map to one {expected} pad')
        pad = pads[0]
        if not {'F.Cu', 'F.Mask'} <= set(singleton(pad, 'layers')[1:]):
            raise ValueError(f'{ref} is missing front copper or front soldermask opening')
        x, y = singleton(fp, 'at')[1:3]
        w, h = singleton(pad, 'size')[1:3]
        print(f'{ref:<4} {expected:<15} front pad {w:.2f} × {h:.2f} mm at ({x:.3f}, {y:.3f})')
    print(f'PASS {len(CONNECTORS)} connectors and {len(expected_tp)} front test pads checked')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pcb', type=Path)
    parser.add_argument('--protected-adc', action='store_true', help='Expect the protected harness-side sense pad nets')
    check(**vars(parser.parse_args()))
