"""Builds the result tables once; used by both the on-screen tabs and the Excel export."""
from __future__ import annotations
from datetime import datetime
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

SWEEP_COLS = ["Elevation (°)", "Slant range (km)", "FSPL (dB)", "Total atten. (dB)", "Es/N₀ (at rain) (dB)",
              "Design ModCod", "Design capacity (Mbps)", "Design margin (dB)", "Clear-sky ModCod",
              "Clear-sky capacity (Mbps)"]
PARAM_COLS = ["Parameter", "Value", "Unit"]
NAN = float("nan")


def sections(inp, res, sweep_rows) -> dict:
    """Ordered {name: (columns, rows, decimals)} for everything the app shows.

    Output sections do not repeat input values (those are listed once in 'Inputs')."""
    g, b, cap = res["geometry"], res["budget"], res["capacity"]
    des, clr = cap["design"], cap["clear"]
    out = {}
    out["Inputs"] = (PARAM_COLS, [
        ("Ground station latitude", inp.gs_lat, "°"), ("Ground station longitude", inp.gs_lon, "°"),
        ("Ground station height", inp.gs_height_m, "m"), ("Earth radius", inp.earth_radius_km, "km"),
        ("Frequency", inp.freq_ghz, "GHz"), ("Satellite latitude", inp.sat_lat, "°"),
        ("Satellite longitude", inp.sat_lon, "°"), ("Satellite altitude", inp.sat_alt_km, "km"),
        ("Link availability", inp.availability_pct, "%"), ("Exceedance p", inp.exceedance_pct, "%"),
        ("Polarisation tilt angle", inp.polarisation_tilt_deg, "°"),
        ("Rain rate R0.01", inp.r001_override_mmh if inp.r001_override_mmh is not None
         else "ITU-R P.837 map", "mm/h"),
        ("Rain/cloud medium temperature", inp.rain_medium_temp_k, "K"),
        ("Tx power", inp.tx_power_dbw, "dBW"), ("Tx gain", inp.tx_gain_dbi, "dBi"),
        ("Other loss", inp.other_loss_db, "dB"), ("Dish diameter", inp.dish_m, "m"),
        ("Aperture efficiency", inp.efficiency, ""), ("Antenna pointing error", inp.pointing_error_deg, "°"),
        ("Allocated RF bandwidth", inp.bandwidth_hz / 1e6, "MHz"), ("Receiver noise figure", inp.nf_db, "dB"),
        ("External noise T_ext", inp.t_ext_k, "K"), ("ModCod table", inp.modcod_table, ""),
        ("Roll-off", inp.rolloff, ""), ("Implementation loss", inp.impl_loss_db, "dB"),
        ("Required margin", inp.margin_target_db, "dB")], 3)
    out["Summary"] = (PARAM_COLS, [
        ("Elevation", g["elevation_deg"], "°"), ("Slant range", g["slant_range_km"], "km"),
        ("Tsys (clear sky)", b["tsys_clear_k"], "K"), ("Tsys (rain)", b["tsys_rain_k"], "K"),
        ("Total ITU-R attenuation", b["total_atten_db"], "dB"),
        (f"Design ModCod ({inp.availability_pct:g}% availability)", des["modcod"] if des else "none", ""),
        ("Capacity (design)", des["capacity_mbps"] if des else 0.0, "Mbps"),
        ("Best ModCod, clear sky", clr["modcod"] if clr else "none", ""),
        ("Capacity (clear sky)", clr["capacity_mbps"] if clr else 0.0, "Mbps"),
        ("Margin (design)", des["margin_avail_db"] if des else NAN, "dB"),
        ("Elevation status", res["status"], "")], 2)
    out["Link budget"] = (PARAM_COLS, [
        ("EIRP", b["eirp_dbw"], "dBW"), ("Free-space path loss", b["fspl_db"], "dB"),
        ("Spreading loss", b["spreading_loss_db"], "dB"),
        ("Clear-sky atmospheric loss (gas only)", b["clear_atten_db"], "dB"),
        ("Rx peak gain", b["rx_peak_gain_dbi"], "dBi"), ("3 dB beamwidth", b["beamwidth_deg"], "°"),
        ("Pointing loss", b["pointing_loss_db"], "dB"), ("G/T (clear sky)", b["g_over_t_db"], "dB/K"),
        ("G/T (rain)", b["g_over_t_rain_db"], "dB/K"), ("C (Rx power, clear sky)", b["c_rx_dbw"], "dBW"),
        ("PFD", b["pfd_dbw_m2"], "dBW/m²"), ("EPFD", b["epfd_dbw_m2"], "dBW/m²"),
        ("C/N (clear sky)", b["cn_clear_db"], "dB"), ("C/N (at rain)", b["cn_rain_db"], "dB"),
        ("C/N₀ (clear sky)", b["cn0_clear_dbhz"], "dB-Hz"),
        ("C/N₀ (at rain)", b["cn0_rain_dbhz"], "dB-Hz"),
        ("Es/N₀ (clear sky)", cap["esn0_clear_db"], "dB"),
        ("Es/N₀ (at rain)", cap["esn0_avail_db"], "dB")], 2)
    out["System noise"] = (PARAM_COLS, [
        ("Receiver temperature T_rec", b["t_receiver_k"], "K"),
        ("System noise temperature Tsys", b["tsys_clear_k"], "K"),
        ("Rain noise T_rain", b["t_rain_k"], "K"),
        ("System noise temperature in rain Tsys,rain", b["tsys_rain_k"], "K"),
        ("Noise rise in rain", -b["additional_noise_rain_db"], "dB")], 2)
    out["Capacity"] = (PARAM_COLS, [
        ("Usable symbol rate", cap["symbol_rate_hz"] / 1e6, "Msym/s"),
        ("Design ModCod", des["modcod"] if des else "none", ""),
        ("Spectral efficiency", des["spectral_eff"] if des else 0.0, "bit/symbol"),
        ("Capacity", des["capacity_mbps"] if des else 0.0, "Mbps"),
        ("Eb/N₀ (at rain)", des["ebn0_avail_db"] if des else NAN, "dB"),
        ("Eb/N₀ required (incl. implementation loss)", des["ebn0_req_db"] if des else NAN, "dB"),
        ("Margin", des["margin_avail_db"] if des else NAN, "dB")], 2)
    out["Geometry"] = (PARAM_COLS, [
        ("Orbit radius", g["orbit_radius_km"], "km"), ("Orbital speed", g["orbital_speed_kms"], "km/s"),
        ("Orbital period", g["period_min"], "min"), ("Central angle ψ", g["central_angle_deg"], "°"),
        ("Elevation ε", g["elevation_deg"], "°"), ("Nadir angle φ", g["nadir_deg"], "°"),
        ("Earth-disk half angle α", g["earth_half_angle_deg"], "°"), ("Azimuth", g["azimuth_deg"], "°"),
        ("Footprint radius", g["footprint_radius_km"], "km"), ("Slant range", g["slant_range_km"], "km"),
        ("RTT propagation delay", b["rtt_ms"], "ms"), ("Doppler shift", res["doppler_khz"], "kHz"),
        ("Wavelength", 299792458 / (inp.freq_ghz * 1e6), "mm")], 3)
    out["ITU-R propagation"] = (PARAM_COLS, [
        ("Gaseous (oxygen + water vapour), P.676", b["gas_db"], "dB"),
        ("Cloud / fog, P.840", b["cloud_db"], "dB"),
        ("Rain, P.618 (with P.837/P.838/P.839)", b["rain_db"], "dB"),
        ("Scintillation, P.618", b["scint_db"], "dB"),
        ("Total attenuation", b["total_atten_db"], "dB"),
        ("Extra loss vs clear sky", b["extra_atten_db"], "dB")], 3)
    keys = ["elevation_deg", "slant_range_km", "fspl_db", "total_atten_db", "esn0_avail_db", "design_modcod",
            "design_capacity_mbps", "design_margin_db", "clear_modcod", "clear_capacity_mbps"]
    out["Elevation sweep"] = (SWEEP_COLS, [tuple(r[k] for k in keys) for r in sweep_rows], 2)
    return out


def build_excel(secs: dict, title: str = "LEO Link Budget Toolkit - results") -> bytes:
    """All sections stacked on ONE worksheet; returns the .xlsx file as bytes."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Results"
    F = "Arial"
    ws["A1"] = title
    ws["A1"].font = Font(name=F, size=14, bold=True)
    ws["A2"] = f"Generated {datetime.now():%Y-%m-%d %H:%M}"
    ws["A2"].font = Font(name=F, italic=True, size=9)
    r = 4
    for name, (cols, rows, dec) in secs.items():
        ws.cell(r, 1, name).font = Font(name=F, size=11, bold=True, color="FFFFFF")
        for c in range(1, max(len(cols), 3) + 1):
            ws.cell(r, c).fill = PatternFill("solid", fgColor="1F3864")
        r += 1
        for c, h in enumerate(cols, 1):
            x = ws.cell(r, c, h)
            x.font = Font(name=F, bold=True)
            x.fill = PatternFill("solid", fgColor="D9E1F2")
            x.alignment = Alignment(wrap_text=True, vertical="center")
        r += 1
        for row in rows:
            for c, v in enumerate(row, 1):
                if isinstance(v, float) and v != v:       # NaN -> blank
                    v = None
                x = ws.cell(r, c, v)
                x.font = Font(name=F)
                if isinstance(v, (int, float)):
                    x.number_format = "0." + "0" * dec if dec else "0"
                    x.alignment = Alignment(horizontal="right")
            r += 1
        r += 1
    ws.column_dimensions["A"].width = 50
    for col in "BCDEFGHIJ":
        ws.column_dimensions[col].width = 17
    ws.freeze_panes = "A4"
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
