"""Free-balloon flight model: ascent, float, day/night gas temperature, venting,
ballast, leakage, burst; drifting with real GFS winds (winds.WindField).

Two envelope types:
  * "zp"  zero-pressure-like (latex below burst size): volume follows the ideal
          gas law, so free lift is ~independent of height. It never floats on
          its own; the valve/ballast controller holds altitude. At night the gas
          cools below ambient and the balloon sinks unless ballast is dropped; by
          day it superheats and rises unless gas is vented. That daily cycle is
          what eats ballast and sets endurance (as in Stanford ValBal).
  * "sp"  superpressure (foil "pico" balloon): fixed maximum volume. It floats
          where air density x volume = system mass. Day heating raises internal
          pressure, not height (until burst); at night, if superpressure drops
          to zero the envelope goes slack and the balloon sinks.

Vertical motion is quasi-steady (terminal velocity from net force and drag),
horizontal motion is the interpolated wind. dt = 60 s.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from geo import INDIA, border_distance, geofence_violation, haversine, point_in_poly, sun_elevation

G = 9.80665
RU = 8.314462
M_AIR = 0.0289647
M_HE = 0.0040026
M_H2 = 0.0020159


@dataclass
class Config:
    name: str
    envelope: str              # "zp" latex | "sp" superpressure | "zpo" open-neck polyethylene
    m_envelope: float          # kg
    m_payload: float           # kg, everything except envelope, gas and ballast
    m_ballast: float           # kg at launch
    free_lift: float           # kg, net lift at launch
    v_max: float               # m^3, sp envelope volume or zp burst volume
    dp_burst: float = 0.0      # Pa, sp only
    dT_day: float = 6.0        # K gas superheat at high sun
    dT_night: float = -3.0     # K gas undercooling at night
    tau_T: float = 1200.0      # s, thermal lag
    leak_per_h: float = 0.005  # fraction of gas lost per hour (permeation)
    # controller (zp only)
    controlled: bool = False
    z_target: float = 16000.0
    band: float = 600.0
    vent_kg_s: float = 0.00002  # helium mass flow with valve open (~7.5 g lift/min)
    drop_kg_s: float = 0.0002  # ballast flow with release open (12 g/min)
    ballast_reserve: float = 0.03
    steer: bool = False
    steer_alts: tuple = (13000.0, 14500.0, 16000.0, 17500.0, 19000.0)
    steer_every_s: float = 6 * 3600.0
    cd: float = 0.5
    max_days: float = 6.0
    z_cover_min: float = 6000.0  # counts as a relay node above this height
    cost_inr: float = 0.0
    gas: str = "he"              # "he" | "h2"
    geofence: bool = True        # cut down near land borders / far out to sea
    perfect_forecast: bool = False  # steer on the analysis itself (optimistic)
    fleet_aware: bool = False    # steering also spreads the fleet out
    r_spread: float = 500e3      # m, fleet-aware repulsion radius (~2x coverage radius)
    w_spread: float = 0.25       # repulsion weight (score is in metres)
    spread_cap: float = 2.5e5    # repulsion can never outweigh land or geofence terms
    w_fence: float = 10.0        # geofence-buffer weight
    fence_buffer: float = 4e5    # m from a land border where the penalty starts


PICO = Config(
    name="pico-sp", envelope="sp", m_envelope=0.030, m_payload=0.027, m_ballast=0.0,
    free_lift=0.006, v_max=0.20, dp_burst=4000.0, dT_day=10.0, dT_night=-5.0,
    leak_per_h=0.0003, controlled=False, cost_inr=3080)

VALBAL = Config(
    name="valbal-zp", envelope="zp", m_envelope=0.350, m_payload=0.254, m_ballast=0.500,
    free_lift=0.17, v_max=36.0, dT_day=6.0, dT_night=-3.0, leak_per_h=0.005,
    controlled=True, z_target=16000.0, cost_inr=12980)

VALBAL_STEER = replace(VALBAL, name="valbal-zp-steer", steer=True)
VALBAL_STEER_PERFECT = replace(VALBAL_STEER, name="valbal-zp-steer-perfect", perfect_forecast=True)
VALBAL_FLEET = replace(VALBAL_STEER, name="valbal-zp-fleet", fleet_aware=True)

# Monsoon variant: steer inside the 4-8.5 km shear zone (westerly monsoon flow
# below, tropical easterly jet above). Not modelled: rain/ice loading, convection.
VALBAL_MONSOON = replace(VALBAL, name="valbal-zp-monsoon", steer=True, z_target=6000.0,
                         steer_alts=(4000.0, 5500.0, 7000.0, 8500.0), z_cover_min=3500.0,
                         fleet_aware=True, r_spread=200e3)

# Tier L: locally built. Tetroon (tetrahedron) of 20 um LLDPE agri film, 4 straight
# heat seals, edge 2.65 m -> 2.19 m^3, 230 g; open appendix at the bottom so it
# floats where the film is full (~12 km) with no gas valve. Hydrogen. Sand doser
# drops ballast when it sinks at night. Thermal: clear film, weaker superheat,
# stronger night cooling. H2 permeation through 20 um PE ~0.35 %/h (10 Barrer).
TIER_L = Config(
    name="tierL-pe-tetroon", envelope="zpo", m_envelope=0.230, m_payload=0.170, m_ballast=0.250,
    free_lift=0.071, v_max=2.19, dT_day=4.0, dT_night=-4.0, leak_per_h=0.0035,
    controlled=True, z_target=11200.0, band=500.0, vent_kg_s=0.0, drop_kg_s=0.0002,
    ballast_reserve=0.02, gas="h2", cost_inr=3600, z_cover_min=6000.0)

# Tier L+ (experimental): the same idea sized to be full at ~19 km. 13 m^3 tetroon, 4.8 m edge,
# ~770 g of 20 um film; adds a printed top vent valve (second DRV8837 on the board) so it can
# steer 14.5-19 km like Tier B. Main risk: agri LLDPE is not rated for the -75..-85 C tropical
# tropopause; cold-bend test the film in dry ice (-78 C) before flying it.
TIER_L_HIGH = replace(TIER_L, name="tierL-high-steer", m_envelope=0.770, m_payload=0.200, m_ballast=0.300,
                      free_lift=0.127, v_max=13.0, vent_kg_s=0.00001, steer=True, fleet_aware=True,
                      steer_alts=(14500.0, 16000.0, 17500.0, 18800.0), z_target=17500.0, r_spread=500e3,
                      cost_inr=4100)

# Tier H: where WindBorne flies. Steers only above FL510 (15.5 km), so it is above every airliner once it
# has climbed through. 15 um cold-rated metallocene LLDPE tetroon, edge 4.93 m (14.1 m^3), full at 20.5 km
# (sim/envelope_design.py, GFS-mean atmosphere); LoRa-only payload with the vent valve and a u-blox MAX-M10S
# (consumer GNSS chips cut out above 18 km). Our wind data stops at 50 hPa (20.7 km), hence the 20.5 km top.
TIER_H = replace(TIER_L_HIGH, name="tierH-strato", m_envelope=0.618, m_payload=0.230, m_ballast=0.300,
                 free_lift=0.126, v_max=14.1, steer_alts=(16000.0, 17500.0, 19000.0, 20500.0), z_target=19000.0,
                 cost_inr=5200)

CENTROID = (22.5, 79.0)


def gas_moles_for_launch(cfg: Config, p0=101325.0, T0=300.0):
    """Moles of helium so that net lift at launch equals cfg.free_lift."""
    m_sys = cfg.m_envelope + cfg.m_payload + cfg.m_ballast
    # gross lift per mole = (M_AIR - M_HE) kg/mol (same T and p inside/outside)
    return (m_sys + cfg.free_lift) / (M_AIR - gas_m(cfg))


def gas_m(cfg):
    return M_H2 if cfg.gas == "h2" else M_HE


def fly(cfg: Config, wind, t_launch, lat0, lon0, record_every_s=3600.0, forecast=None):
    """Simulate one flight on its own. Returns dict with hourly track and end reason."""
    g = fly_gen(cfg, wind, t_launch, lat0, lon0, record_every_s, forecast)
    try:
        while True:
            next(g)
    except StopIteration as e:
        return e.value


def fly_fleet(cfg: Config, wind, launches, lat0, lon0, forecast=None, record_every_s=3600.0):
    """Fly a whole fleet in lock-step so fleet-aware steering can see where the
    other balloons are. Launch times must be multiples of 60 s apart."""
    fleet = {}
    gens, out = {}, {}
    pending = sorted(enumerate(launches), key=lambda x: x[1])
    t = pending[0][1]
    while pending or gens:
        while pending and pending[0][1] <= t + 1:
            i, tl = pending.pop(0)
            gens[i] = fly_gen(cfg, wind, tl, lat0, lon0, record_every_s, forecast, fleet, i)
        for i in list(gens):
            try:
                next(gens[i])
            except StopIteration as e:
                out[i] = e.value
                del gens[i]
                fleet.pop(i, None)
        t += 60.0
    return [out[i] for i in range(len(launches))]


def fly_gen(cfg, wind, t_launch, lat0, lon0, record_every_s=3600.0, forecast=None,
            fleet=None, fid=None):
    """Generator: one 60 s step per next(); returns the flight dict at the end.
    `fleet` (shared dict id -> (lat, lon, u, v)) holds balloons at float."""
    dt = 60.0
    fc = wind if (forecast is None or cfg.perfect_forecast) else forecast
    n = gas_moles_for_launch(cfg)
    ballast = cfg.m_ballast
    lat, lon, z = lat0, lon0, 10.0
    t = t_launch
    dT = 0.0
    burst = False
    track = []
    next_rec = t
    reached_float = False
    z_tgt = cfg.z_target
    next_steer = t
    valve_s = 0.0
    drop_kg = 0.0
    last_act, t_act = "", -1e9
    reason = "max_days"
    t_stop = min(t_launch + cfg.max_days * 86400, wind.t_end - 3600)
    while t < t_stop:
        u, v, p, Ta = wind.at(t, lat, lon, z)
        el = sun_elevation(t, lat, lon)
        dT_eq = cfg.dT_day * min(1.0, max(0.0, math.sin(math.radians(el)) * 2.5)) if el > -1 else cfg.dT_night
        if z < 3000:  # inside the boundary layer the gas tracks ambient
            dT_eq = 0.0
        dT += (dT_eq - dT) * min(1.0, dt / cfg.tau_T)
        Tg = Ta + dT
        V_free = n * RU * Tg / p
        if cfg.envelope == "sp":
            V = min(V_free, cfg.v_max)
            if V_free > cfg.v_max and (n * RU * Tg / cfg.v_max - p) > cfg.dp_burst:
                burst, reason = True, "burst"
        elif cfg.envelope == "zpo":
            # open appendix: once the film is full, extra gas spills out the bottom duct
            if V_free > cfg.v_max:
                n = cfg.v_max * p / (RU * Tg)
            V = min(V_free, cfg.v_max)
        else:
            V = V_free
            if V > cfg.v_max:
                burst, reason = True, "burst"
        if burst:
            break
        rho = p * M_AIR / (RU * Ta)
        m_tot = cfg.m_envelope + cfg.m_payload + ballast + n * gas_m(cfg)
        F = rho * V * G - m_tot * G
        r = (3 * V / (4 * math.pi)) ** (1 / 3)
        A = math.pi * r * r
        w = math.copysign(math.sqrt(2 * abs(F) / (rho * cfg.cd * A)), F)

        # --- controller (valve / ballast), ValBal-style bang-bang with damping
        if cfg.controlled:
            if not reached_float and z > z_tgt - 4000:
                reached_float = True
            if reached_float:
                if cfg.steer and t >= next_steer:
                    others = [p for k, p in fleet.items() if k != fid] if (fleet is not None and cfg.fleet_aware) else []
                    z_tgt = choose_altitude(cfg, fc, t, lat, lon, others=others)
                    next_steer = t + cfg.steer_every_s
                err = z - z_tgt
                # velocity set-point: return to target at <= 1 m/s. Short pulses and a
                # 20 min lock-out between opposite actions stop vent/drop chatter.
                w_des = max(-1.0, min(1.0, -err / 1000.0))
                pulse = 15.0 if abs(err) < 2 * cfg.band and abs(w) < 2.0 else dt
                if cfg.vent_kg_s > 0 and w > w_des + 0.8 and (last_act != "drop" or t - t_act > 1200):
                    n -= min(cfg.vent_kg_s * pulse / gas_m(cfg), 0.5 * n)
                    valve_s += pulse
                    last_act, t_act = "vent", t
                elif w < w_des - 0.8 and (last_act != "vent" or t - t_act > 1200):
                    if ballast > cfg.ballast_reserve:
                        d = min(cfg.drop_kg_s * pulse, ballast - cfg.ballast_reserve)
                        ballast -= d
                        drop_kg += d
                        last_act, t_act = "drop", t
                    elif err < -3000:
                        reason = "ballast_out"
                        break
        n *= (1 - cfg.leak_per_h * dt / 3600.0) if z > 3000 else 1.0

        # --- integrate
        z += w * dt
        dlat = v * dt / 111195.0
        dlon = u * dt / (111195.0 * max(0.05, math.cos(math.radians(lat))))
        lat += dlat
        lon += dlon
        t += dt
        if t >= next_rec:
            track.append((t, lat, lon, z, ballast))
            next_rec += record_every_s
        if z < 500 and t - t_launch > 3 * 3600:
            reason = "landed"
            break
        if not wind.inside(lat, lon):
            reason = "left_domain"
            break
        if cfg.geofence and int(t) % 600 == 0:
            gv = geofence_violation(lat, lon)
            if gv:
                reason = gv
                break
        if fleet is not None:
            if z > cfg.z_cover_min:
                fleet[fid] = (lat, lon, u, v)
            else:
                fleet.pop(fid, None)
        yield
    return dict(cfg=cfg.name, t_launch=t_launch, t_end=t, reason=reason, track=track,
                valve_s=valve_s, ballast_dropped=drop_kg)


def choose_altitude(cfg, wind, t, lat, lon, horizon_s=6 * 3600.0, others=()):
    """Loon-style steering. `wind` is whatever the balloon believes (the
    analysis when perfect_forecast, else a ForecastField). Pick the altitude
    whose 6 h drift keeps the balloon over India and clear of the geofence;
    prefer drifting toward the centroid when outside a 700 km disc around it
    (1000 km when fleet-aware), otherwise the slowest layer. Fleet-aware: also
    penalise ending up within r_spread of where the other floating balloons
    will be (their position + current wind x horizon)."""
    best, best_score = cfg.z_target, 1e99
    disc = 1.0e6 if cfg.fleet_aware else 7e5
    opos = [(la + v * horizon_s / 111195.0,
             lo + u * horizon_s / (111195.0 * math.cos(math.radians(la)))) for la, lo, u, v in others]
    for za in cfg.steer_alts:
        u, v, _, _ = wind.at(t, lat, lon, za)
        la = lat + v * horizon_s / 111195.0
        lo = lon + u * horizon_s / (111195.0 * math.cos(math.radians(lat)))
        dc = float(haversine(la, lo, *CENTROID))
        on_land = point_in_poly(lo, la, INDIA)
        score = (0 if on_land else 5e5) + max(0.0, dc - disc) + 0.2 * math.hypot(u, v) * horizon_s
        if cfg.geofence:
            db, _ = border_distance(la, lo)
            score += cfg.w_fence * max(0.0, cfg.fence_buffer - db)  # stay well inside the cut-down line
        rep = sum(max(0.0, cfg.r_spread - float(haversine(la, lo, ola, olo))) for ola, olo in opos)
        score += min(cfg.w_spread * rep, cfg.spread_cap)
        if score < best_score:
            best, best_score = za, score
    return best
