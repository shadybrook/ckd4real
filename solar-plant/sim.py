#!/usr/bin/env python3
"""
Grid-tied solar plant sizing + yield + finance model for Indian sites.

No pvlib needed: hourly sun geometry, Erbs diffuse split, isotropic transposition,
fixed-tilt or horizontal single-axis tracker (HSAT), NOCT cell temperature,
inverter clipping, loss chain, degradation, and a 25-year cash-flow with debt.

Irradiance and temperature inputs are monthly climatology approximations
(NASA POWER-style). Before spending real money, replace them with PVGIS / NREL
NSRDB-India / Solargis TMY data for the exact plot.

Usage:
  python3 sim.py                       # all sites, default budgets
  python3 sim.py --budget 10 --site jodhpur --mount hsat
"""
import argparse
import numpy as np

# ---------------------------------------------------------------- sites
# GHI kWh/m2/day by month, ambient mean degC by month, soiling loss, tariff Rs/kWh
SITES = {
    "jodhpur": dict(name="Jodhpur/Bhadla, RJ", lat=26.3,
        ghi=[4.6, 5.5, 6.4, 7.0, 7.2, 6.8, 5.6, 5.3, 5.9, 5.6, 4.9, 4.3],
        tamb=[17, 20, 26, 31, 34, 33, 30, 28, 28, 26, 22, 18],
        soil=0.04, tariff=3.04, scheme="PM-KUSUM-A (RERC Rs3.04)"),
    "bhuj": dict(name="Bhuj/Khavda, GJ", lat=23.9,
        ghi=[4.9, 5.7, 6.6, 7.1, 7.2, 6.3, 5.0, 4.8, 5.6, 5.6, 5.0, 4.6],
        tamb=[19, 22, 27, 30, 32, 32, 30, 28, 28, 28, 24, 20],
        soil=0.04, tariff=2.95, scheme="PM-KUSUM-A (GERC Rs2.95)"),
    "pavagada": dict(name="Pavagada, KA", lat=14.1,
        ghi=[5.4, 6.2, 6.7, 6.6, 6.2, 5.0, 4.6, 4.8, 5.2, 5.0, 4.9, 5.0],
        tamb=[23, 26, 29, 31, 30, 27, 26, 26, 26, 25, 23, 22],
        soil=0.03, tariff=3.00, scheme="KUSUM-A (assumed Rs3.00)"),
    "solapur": dict(name="Solapur, MH", lat=17.7,
        ghi=[5.2, 6.0, 6.6, 6.8, 6.7, 5.3, 4.6, 4.7, 5.0, 5.2, 5.0, 4.9],
        tamb=[23, 26, 30, 33, 33, 29, 27, 27, 27, 27, 24, 22],
        soil=0.03, tariff=2.83, scheme="MSKVY 2.0 (avg Rs2.83)"),
    "rewa": dict(name="Rewa, MP", lat=24.5,
        ghi=[4.3, 5.2, 6.1, 6.8, 6.9, 5.6, 4.3, 4.2, 4.9, 5.0, 4.5, 4.1],
        tamb=[16, 19, 25, 31, 35, 33, 29, 28, 28, 25, 20, 16],
        soil=0.03, tariff=3.00, scheme="KUSUM-A (assumed Rs3.00)"),
}
DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

# ---------------------------------------------------------------- costs (Dec 2026, Rs)
# per Wp DC unless noted. Small (0.5-5 MW) plant, ALMM-I modules with ALMM-II cells (DCR).
COST = dict(
    module=24.0,          # DCR TOPCon bifacial 580-620 Wp; band Rs21-27/Wp after ALMM-II
    mount_fixed=2.8,
    mount_hsat=5.5,
    dc_bos=1.6,           # DC cable, MC4, string combiners, earthing, lightning arrestors
    civil=1.2,            # piling, fencing, roads, control room, SCADA, weather station
    inverter_ac=2.0,      # Rs/Wac, string inverters 250-350 kW
    ac_bos_ac=2.5,        # Rs/Wac, LT panels, 0.8/11 kV IDT, VCB/RMU, ABT meters
    line_per_km=12e5,     # 11 kV evacuation line, Rs/km
    preop_per_mwac=15e5,  # liaison, CEIG, connectivity, survey, construction insurance
    epc_margin=0.10,      # what an outsourced EPC adds; ~0 if self-EPC (but you pay staff)
)
OPEX = dict(om_per_mwp=4.0e5, om_esc=0.05, insurance=0.003,
            land_lease_per_acre=30000, land_esc=0.05)
FIN = dict(debt_frac=0.70, rate=0.10, tenor=10, years=25, discount=0.10)

# ---------------------------------------------------------------- physics
def sun(lat, doy, hour):
    """solar zenith cos, azimuth (rad, 0=south, +west), extraterrestrial normal W/m2"""
    B = 2 * np.pi * (doy - 81) / 364
    eot = 9.87 * np.sin(2 * B) - 7.53 * np.cos(B) - 1.5 * np.sin(B)  # min
    decl = np.radians(23.45) * np.sin(2 * np.pi * (284 + doy) / 365)
    ha = np.radians(15 * (hour + eot / 60 - 12))  # local solar time approx
    phi = np.radians(lat)
    cz = np.sin(phi) * np.sin(decl) + np.cos(phi) * np.cos(decl) * np.cos(ha)
    cz = np.clip(cz, -1, 1)
    sz = np.sqrt(1 - cz ** 2)
    with np.errstate(invalid="ignore", divide="ignore"):
        caz = (cz * np.sin(phi) - np.sin(decl)) / (sz * np.cos(phi))
    az = np.arccos(np.clip(np.nan_to_num(caz), -1, 1)) * np.sign(ha)
    e0 = 1367 * (1 + 0.033 * np.cos(2 * np.pi * doy / 365))
    return cz, az, e0


def erbs(kt):
    kd = np.where(kt <= 0.22, 1 - 0.09 * kt,
         np.where(kt <= 0.8, 0.9511 - 0.1604 * kt + 4.388 * kt**2
                  - 16.638 * kt**3 + 12.336 * kt**4, 0.165))
    return kd


def hourly_poa(site, mount, tilt=None, albedo=0.25):
    """returns arrays (poa W/m2, tamb degC, rear W/m2) for 8760 h"""
    lat = site["lat"]
    tilt = np.radians(tilt if tilt is not None else lat * 0.9)
    poa, temp, rear = [], [], []
    doy0 = 0
    for m in range(12):
        days = np.arange(doy0 + 1, doy0 + DAYS[m] + 1)
        doy0 += DAYS[m]
        hrs = np.arange(24) + 0.5
        D, H = np.meshgrid(days, hrs, indexing="ij")
        cz, az, e0 = sun(lat, D, H)
        cz_pos = np.clip(cz, 0, None)
        # clear-sky-shaped GHI, scaled to monthly mean daily total
        shape = cz_pos ** 1.15
        target = site["ghi"][m] * 1000  # Wh/m2/day
        ghi = shape / shape.sum(axis=1, keepdims=True) * target
        kt = np.where(cz_pos > 0.05, ghi / (e0 * np.maximum(cz_pos, 0.05)), 0)
        kt = np.clip(kt, 0, 1)
        dhi = ghi * erbs(kt)
        dni = np.where(cz_pos > 0.05, (ghi - dhi) / np.maximum(cz_pos, 0.05), 0)
        sz = np.sqrt(1 - cz_pos ** 2)
        if mount == "hsat":
            # N-S axis, rotate east-west to track, limit +-55 deg (no backtracking)
            sun_x = sz * np.sin(az)          # east-west component
            rot = np.arctan2(sun_x, np.maximum(cz_pos, 1e-3))
            rot = np.clip(rot, -np.radians(55), np.radians(55))
            beta = np.abs(rot)
            cos_inc = np.clip(cz_pos * np.cos(rot) + sun_x * np.sin(rot), 0, None)
        else:
            beta = tilt * np.ones_like(cz_pos)
            cos_inc = np.clip(cz_pos * np.cos(tilt) + sz * np.cos(az) * np.sin(tilt), 0, None)
        sky = dhi * (1 + np.cos(beta)) / 2
        gnd = ghi * albedo * (1 - np.cos(beta)) / 2
        p = dni * cos_inc + sky + gnd
        # crude rear-side irradiance for bifacial (ground reflected + diffuse view)
        r = (ghi * albedo * (1 + np.cos(beta)) / 2 + dhi * (1 - np.cos(beta)) / 2) * 0.35  # row view factor
        # diurnal ambient: mean +- 6 degC sinusoid peaking at 15h
        t = site["tamb"][m] + 6 * np.sin(2 * np.pi * (H - 9) / 24)
        poa.append(p.ravel()); temp.append(t.ravel()); rear.append(r.ravel())
    return np.concatenate(poa), np.concatenate(temp), np.concatenate(rear)


def simulate(site, kwp, kwac, mount="fixed", bifacial=True, years=25):
    poa, tamb, rear = hourly_poa(site, mount)
    bifi = 0.80 if bifacial else 0.0
    g_eff = poa + bifi * rear * 0.9          # 10% rear shading/mismatch
    tcell = tamb + (45 - 20) / 800 * poa      # NOCT 45 degC
    gamma = -0.0030                            # TOPCon Pmax temp coeff
    dc = kwp * g_eff / 1000 * (1 + gamma * (tcell - 25))
    loss_dc = ((1 - site["soil"]) * (1 - 0.015) * (1 - 0.01) * (1 - 0.01)  # soil, wiring, mismatch, LID
               * (1 - 0.03) * (1 - 0.02) * (1 - 0.01)  # IAM/reflection, row shading, low-irradiance
               * ((1 - 0.015) if mount == "hsat" else 1))  # backtracking/stow
    dc *= loss_dc
    ac = np.minimum(dc * 0.983, kwac)          # inverter eff + clipping
    clipped = (dc * 0.983 - ac).clip(0).sum()
    ac *= (1 - 0.01) * 0.99 * (1 - 0.005)     # transformer+line, availability, aux load
    yr1 = ac.sum()
    deg = np.array([(1 - 0.004) ** y for y in range(years)])
    return dict(kwh_y1=yr1, kwh=yr1 * deg, specific=yr1 / kwp,
                cuf_ac=yr1 / (kwac * 8760), clip_frac=clipped / (dc.sum() * 0.983),
                poa_kwh_m2=poa.sum() / 1000)


# ---------------------------------------------------------------- money
def capex(kwp, kwac, mount, line_km, epc=True):
    wp, wac = kwp * 1000, kwac * 1000
    c = {
        "modules": COST["module"] * wp,
        "mounting": (COST["mount_hsat"] if mount == "hsat" else COST["mount_fixed"]) * wp,
        "dc_bos": COST["dc_bos"] * wp,
        "inverters": COST["inverter_ac"] * wac,
        "ac_bos_transformer": COST["ac_bos_ac"] * wac,
        "civil_scada": COST["civil"] * wp,
        "evacuation_line": COST["line_per_km"] * line_km,
        "pre_operative": COST["preop_per_mwac"] * kwac / 1000,
    }
    sub = sum(c.values())
    c["epc_margin"] = sub * COST["epc_margin"] if epc else 0.0
    c["total"] = sub + c["epc_margin"]
    return c


def irr(cf):
    lo, hi = -0.99, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        npv = sum(v / (1 + mid) ** i for i, v in enumerate(cf))
        lo, hi = (mid, hi) if npv > 0 else (lo, mid)
    return mid


def finance(sim, cap, kwp, kwac, mount, tariff):
    acres = kwac / 1000 * (5.0 if mount == "hsat" else 4.0)
    debt = cap * FIN["debt_frac"]
    eq = cap - debt
    r, n = FIN["rate"], FIN["tenor"]
    emi = debt * r / (1 - (1 + r) ** -n)
    proj, equity, opex_pv, e_pv = [-cap], [-eq], 0, 0
    bal = debt
    for y in range(FIN["years"]):
        rev = sim["kwh"][y] * tariff
        opex = (OPEX["om_per_mwp"] * kwp / 1000 * (1 + OPEX["om_esc"]) ** y
                + OPEX["insurance"] * cap
                + OPEX["land_lease_per_acre"] * acres * (1 + OPEX["land_esc"]) ** (y // 3))
        proj.append(rev - opex)
        ds = emi if y < n else 0
        equity.append(rev - opex - ds)
        df = (1 + FIN["discount"]) ** -(y + 1)
        opex_pv += opex * df
        e_pv += sim["kwh"][y] * df
    lcoe = (cap + opex_pv) / e_pv
    cum, payback = -cap, None
    for y, v in enumerate(proj[1:], 1):
        cum += v
        if cum >= 0 and payback is None:
            payback = y
    return dict(project_irr=irr(proj), equity_irr=irr(equity), lcoe=lcoe,
                payback=payback, rev_y1=sim["kwh"][0] * tariff, acres=acres,
                equity=eq, debt=debt, emi=emi, min_dscr=min(
                    (proj[y + 1]) / emi for y in range(n)))


def size_for_budget(budget_cr, site, mount, dc_ac=1.35, line_km=3, epc=True):
    """largest AC size whose capex fits the budget"""
    lo, hi = 50.0, 200000.0
    for _ in range(60):
        kwac = (lo + hi) / 2
        c = capex(kwac * dc_ac, kwac, mount, line_km, epc)["total"]
        lo, hi = (kwac, hi) if c <= budget_cr * 1e7 else (lo, kwac)
    return lo * dc_ac, lo


def cr(x):
    return f"Rs {x/1e7:6.2f} cr"


def report(budget_cr, key, mount, epc=True, verbose=True):
    site = SITES[key]
    kwp, kwac = size_for_budget(budget_cr, site, mount, epc=epc)
    s = simulate(site, kwp, kwac, mount)
    c = capex(kwp, kwac, mount, 3, epc)
    f = finance(s, c["total"], kwp, kwac, mount, site["tariff"])
    if verbose:
        print(f"\n=== {site['name']} | budget {budget_cr} cr | {mount} | "
              f"{'EPC' if epc else 'self-EPC'} ===")
        print(f"size        {kwp/1000:.2f} MWp DC / {kwac/1000:.2f} MWac   land ~{f['acres']:.1f} acres")
        print(f"POA         {s['poa_kwh_m2']:.0f} kWh/m2/yr   specific yield {s['specific']:.0f} kWh/kWp")
        print(f"year-1      {s['kwh_y1']/1e6:.2f} GWh   CUF(AC) {s['cuf_ac']*100:.1f}%   clipping {s['clip_frac']*100:.1f}%")
        print(f"capex       {cr(c['total'])}  = Rs {c['total']/kwac/1e3:.2f} cr/MWac, Rs {c['total']/kwp/1e3:.1f}/Wp")
        for k, v in c.items():
            if k != "total":
                print(f"   {k:20s} {cr(v)}  {v/c['total']*100:4.1f}%")
        print(f"tariff      Rs {site['tariff']:.2f}/kWh [{site['scheme']}]  revenue y1 {cr(f['rev_y1'])}")
        print(f"LCOE        Rs {f['lcoe']:.2f}/kWh   project IRR {f['project_irr']*100:.1f}%   "
              f"equity IRR {f['equity_irr']*100:.1f}%   payback {f['payback']} yr")
        print(f"debt        {cr(f['debt'])} @ {FIN['rate']*100:.0f}% x {FIN['tenor']}y  EMI {cr(f['emi'])}/yr  "
              f"min DSCR {f['min_dscr']:.2f}")
    return kwp, kwac, s, c, f


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, nargs="*", default=[5, 10, 25],
                    help="budget in Rs crore")
    ap.add_argument("--site", default=None, choices=list(SITES))
    ap.add_argument("--mount", default=None, choices=["fixed", "hsat"])
    ap.add_argument("--self-epc", action="store_true")
    a = ap.parse_args()

    print("\n### site comparison: 1 MWac / 1.35 MWp, fixed tilt, EPC")
    print(f"{'site':22s} {'POA':>6s} {'kWh/kWp':>8s} {'GWh':>6s} {'CUF':>6s} {'tariff':>7s} {'LCOE':>6s} {'eqIRR':>6s}")
    for k, st in SITES.items():
        s = simulate(st, 1350, 1000, "fixed")
        c = capex(1350, 1000, "fixed", 3)
        f = finance(s, c["total"], 1350, 1000, "fixed", st["tariff"])
        print(f"{st['name']:22s} {s['poa_kwh_m2']:6.0f} {s['specific']:8.0f} {s['kwh_y1']/1e6:6.2f} "
              f"{s['cuf_ac']*100:5.1f}% {st['tariff']:7.2f} {f['lcoe']:6.2f} {f['equity_irr']*100:5.1f}%")

    sites = [a.site] if a.site else ["jodhpur"]
    mounts = [a.mount] if a.mount else ["fixed", "hsat"]
    for b in a.budget:
        for k in sites:
            for m in mounts:
                report(b, k, m, epc=not a.self_epc)

    print("\n### self-EPC vs outsourced EPC, Jodhpur 10 cr fixed")
    for epc in (True, False):
        kwp, kwac, s, c, f = report(10, "jodhpur", "fixed", epc=epc, verbose=False)
        print(f"{'EPC     ' if epc else 'self-EPC'}  {kwac/1000:.2f} MWac  {s['kwh_y1']/1e6:.2f} GWh  "
              f"equity IRR {f['equity_irr']*100:.1f}%")

    print("\n### module price sensitivity, 2 MWac / 2.7 MWp Jodhpur fixed")
    base = COST["module"]
    for p in (20, 22, 24, 26, 28):
        COST["module"] = p
        s = simulate(SITES["jodhpur"], 2700, 2000, "fixed")
        c = capex(2700, 2000, "fixed", 3)
        f = finance(s, c["total"], 2700, 2000, "fixed", 3.04)
        print(f"module Rs{p}/Wp  capex {cr(c['total'])}  LCOE Rs{f['lcoe']:.2f}  equity IRR {f['equity_irr']*100:.1f}%")
    COST["module"] = base
