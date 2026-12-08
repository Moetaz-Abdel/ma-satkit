"""LEO satellite link budget engine (port of LEO_Toolkit.xlsx).

Geometry and link-budget arithmetic follow the workbook. Atmospheric attenuation comes from
ITU-R models through propagation.py (ITU-Rpy) instead of the workbook's simple rules.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Callable, Optional

import modcod
from propagation import Propagation, itu_propagation

MU = 398600.4418          # km^3/s^2
C_LIGHT = 299792458.0     # m/s
C_KMS = 299792.458        # km/s
K_DB = -228.6             # Boltzmann constant, dBW/K/Hz


@dataclass
class Inputs:
    # Ground station
    gs_lat: float = 60.33
    gs_lon: float = -1.69
    gs_height_m: float = 50.0
    earth_radius_km: float = 6378.137
    freq_ghz: float = 20.0
    # Satellite geometry
    sat_lat: float = 56.4
    sat_lon: float = -3.0
    sat_alt_km: float = 600.0
    # ITU-R propagation
    exceedance_pct: float = 0.01            # % of average year attenuation is exceeded
    polarisation_tilt_deg: float = 45.0     # 0 = horizontal, 90 = vertical, 45 = circular
    r001_override_mmh: Optional[float] = None  # None = use ITU-R P.837 map
    rain_medium_temp_k: float = 275.0       # for sky-noise increase
    # Link budget
    tx_power_dbw: float = 10.0
    tx_gain_dbi: float = 38.0
    other_loss_db: float = 2.0
    # Receiver
    dish_m: float = 0.8
    efficiency: float = 0.7
    pointing_error_deg: float = 0.1
    bandwidth_hz: float = 240e6           # allocated RF bandwidth (also the noise bandwidth)
    # System noise: Tsys = T_receiver + T_external
    nf_db: float = 1.5                    # receiver noise figure
    t_ext_k: float = 180.0                # T_sky + T_feed + T_ground (one combined input)
    # Capacity (DVB-S2 / DVB-S2X)
    rolloff: float = 0.2
    impl_loss_db: float = 1.0
    margin_target_db: float = 0.0
    modcod_table: str = "DVB-S2X"

    @property
    def availability_pct(self) -> float:
        return 100.0 - self.exceedance_pct

    @property
    def t_receiver_k(self) -> float:
        return receiver_temperature_k(self.nf_db)

    @property
    def tsys_k(self) -> float:
        return self.t_receiver_k + self.t_ext_k


def receiver_temperature_k(nf_db: float) -> float:
    """T_rec = 290 * (10^(NF/10) - 1)."""
    return 290.0 * (10 ** (nf_db / 10) - 1)


def _r(x): return math.radians(x)
def _d(x): return math.degrees(x)
def _db(x): return 10.0 * math.log10(x)


def geometry(i: Inputs) -> dict:
    Re, h = i.earth_radius_km, i.sat_alt_km
    orbit_r = Re + h
    speed = math.sqrt(MU / orbit_r)
    period_min = 2 * math.pi * math.sqrt(orbit_r ** 3 / MU) / 60
    cosv = (math.sin(_r(i.gs_lat)) * math.sin(_r(i.sat_lat))
            + math.cos(_r(i.gs_lat)) * math.cos(_r(i.sat_lat)) * math.cos(_r(i.sat_lon - i.gs_lon)))
    psi = _d(math.acos(max(-1.0, min(1.0, cosv))))
    el = _d(math.atan2(math.cos(_r(psi)) - Re / orbit_r, math.sin(_r(psi))))  # Excel ATAN2(x,y)
    dlon = i.sat_lon - i.gs_lon
    az = _d(math.atan2(math.sin(_r(dlon)),
                       math.cos(_r(i.gs_lat)) * math.tan(_r(i.sat_lat))
                       - math.sin(_r(i.gs_lat)) * math.cos(_r(dlon)))) % 360
    return dict(orbit_radius_km=orbit_r, orbital_speed_kms=speed, period_min=period_min,
                central_angle_deg=psi, elevation_deg=el, nadir_deg=90 - el - psi,
                earth_half_angle_deg=_d(math.asin(Re / orbit_r)), azimuth_deg=az,
                footprint_radius_km=Re * math.acos(Re / orbit_r),
                slant_range_km=math.sqrt(Re ** 2 + orbit_r ** 2 - 2 * Re * orbit_r * math.cos(_r(psi))))


def fspl_db(d_km, f_ghz): return 32.45 + 20 * math.log10(d_km) + 20 * math.log10(f_ghz * 1000)
def spreading_db(d_km): return _db(4 * math.pi * (d_km * 1000) ** 2)
def latency_ms(d_km): return d_km / 299792 * 1000 * 2


def rx_antenna(f_ghz, dish, eta, perr):
    gain = _db(eta * (math.pi * dish * f_ghz * 1e9 / C_LIGHT) ** 2)
    bw = 70 * (C_LIGHT / (f_ghz * 1e9)) / dish
    return gain, bw, -12 * (perr / bw) ** 2   # pointing loss is negative (workbook convention)


def link_budget(i: Inputs, slant_km: float, prop: Propagation) -> dict:
    """Downlink budget up to C/N and C/N0. `prop` carries the atmospheric attenuation."""
    f = i.freq_ghz
    gain, beamwidth, ploss = rx_antenna(f, i.dish_m, i.efficiency, i.pointing_error_deg)
    extra = prop.total_db - prop.clear_db                      # added in the faded case
    tsys = i.tsys_k
    t_rain = i.rain_medium_temp_k * (1 - 10 ** (-prop.noise_db / 10))
    tsys_rain = tsys + t_rain                                  # Tsys,rain = Tsys + T_rain
    n_clear = K_DB + _db(tsys * i.bandwidth_hz)
    n0 = K_DB + _db(tsys)
    add_noise = -_db(tsys_rain / tsys)                         # negative: noise rise in rain
    fs = fspl_db(slant_km, f)
    eirp = i.tx_power_dbw + i.tx_gain_dbi
    c_dbw = eirp - i.other_loss_db - fs - prop.clear_db + gain + ploss
    spread = spreading_db(slant_km)
    cn_clear = c_dbw - n_clear
    cn0_clear = c_dbw - n0
    return dict(
        fspl_db=fs, spreading_loss_db=spread, rtt_ms=latency_ms(slant_km), eirp_dbw=eirp,
        rx_peak_gain_dbi=gain, beamwidth_deg=beamwidth, pointing_loss_db=ploss,
        t_receiver_k=i.t_receiver_k, t_ext_k=i.t_ext_k, tsys_clear_k=tsys, t_rain_k=t_rain,
        tsys_rain_k=tsys_rain, noise_clear_dbw=n_clear, noise_density_dbw_hz=n0,
        additional_noise_rain_db=add_noise, g_over_t_db=gain - _db(tsys),
        g_over_t_rain_db=gain - _db(tsys_rain), c_rx_dbw=c_dbw, pfd_dbw_m2=eirp - spread,
        epfd_dbw_m2=eirp - spread + ploss, cn_clear_db=cn_clear,
        cn_rain_db=cn_clear - extra + add_noise, cn0_clear_dbhz=cn0_clear,
        cn0_rain_dbhz=cn0_clear - extra + add_noise,
        gas_db=prop.gas_db, cloud_db=prop.cloud_db, rain_db=prop.rain_db, scint_db=prop.scint_db,
        clear_atten_db=prop.clear_db, total_atten_db=prop.total_db, extra_atten_db=extra)


def capacity_summary(i: Inputs, b: dict) -> dict:
    """Best supported ModCod and capacity from the link quality (Eb/N0 -> ModCod -> eta -> capacity)."""
    rows = modcod.evaluate(b["cn0_clear_dbhz"], b["cn0_rain_dbhz"], i.bandwidth_hz, i.rolloff,
                           i.impl_loss_db, i.margin_target_db, i.modcod_table)
    rs = modcod.symbol_rate_hz(i.bandwidth_hz, i.rolloff)
    return dict(rows=rows, symbol_rate_hz=rs,
                esn0_clear_db=b["cn0_clear_dbhz"] - _db(rs),
                esn0_avail_db=b["cn0_rain_dbhz"] - _db(rs),
                design=modcod.select_best(rows, "closes_avail"),
                clear=modcod.select_best(rows, "closes_clear"))


def doppler_khz(i: Inputs, el_deg: float) -> float:
    Re, h = i.earth_radius_km, i.sat_alt_km
    return (math.sqrt(MU / (Re + h)) / C_KMS) * (Re / (Re + h)) * math.cos(_r(el_deg)) \
        * (i.freq_ghz * 1e9) / 1000


def elevation_status(el: float) -> str:
    if el < 25: return "EDGE OF COVERAGE due to low Elevation Angle"
    if el < 40: return "FAIR Elevation Angle"
    return "Elevation angle is in the accepted range"


def slant_from_elevation(i: Inputs, el_deg: float) -> float:
    Re, rs = i.earth_radius_km, i.earth_radius_km + i.sat_alt_km
    s = Re * math.sin(_r(el_deg))
    return -s + math.sqrt(s * s + rs * rs - Re * Re)


Provider = Callable[[Inputs, float], Propagation]


def analyse(i: Inputs, slant_km: float, prop: Propagation) -> dict:
    b = link_budget(i, slant_km, prop)
    return dict(budget=b, capacity=capacity_summary(i, b))


def analyse_at_elevation(i: Inputs, el_deg: float, provider: Provider = itu_propagation) -> dict:
    """Budget + capacity for a given elevation (slant range from spherical-Earth geometry)."""
    return analyse(i, slant_from_elevation(i, el_deg), provider(i, el_deg))


def leo_summary(i: Inputs, provider: Provider = itu_propagation) -> dict:
    g = geometry(i)
    el = g["elevation_deg"]
    out = analyse(i, g["slant_range_km"], provider(i, el))
    return dict(geometry=g, doppler_khz=doppler_khz(i, el), status=elevation_status(el), **out)


def elevation_sweep(i: Inputs, provider: Provider = itu_propagation, elevations=None):
    rows = []
    for el in elevations or [10, 15, 20, 25, 30, 40, 50, 60, 70, 90]:
        r = analyse_at_elevation(i, el, provider)
        b, c = r["budget"], r["capacity"]
        des, clr = c["design"], c["clear"]
        rows.append(dict(
            elevation_deg=el, slant_range_km=slant_from_elevation(i, el), fspl_db=b["fspl_db"],
            total_atten_db=b["total_atten_db"], esn0_avail_db=c["esn0_avail_db"],
            design_modcod=des["modcod"] if des else "none",
            design_capacity_mbps=des["capacity_mbps"] if des else 0.0,
            design_margin_db=des["margin_avail_db"] if des else float("nan"),
            clear_modcod=clr["modcod"] if clr else "none",
            clear_capacity_mbps=clr["capacity_mbps"] if clr else 0.0))
    return rows
