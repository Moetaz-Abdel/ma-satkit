"""LEO Toolkit - Streamlit app (port of LEO_Toolkit.xlsx; ITU-R propagation via ITU-Rpy)."""
import pandas as pd
import streamlit as st
import modcod as mc
from linkbudget import Inputs, leo_summary, elevation_sweep
from propagation import PropagationError
import report
from notes import NOTES_MD

st.set_page_config(page_title="LEO Link Budget Toolkit", page_icon="🛰️", layout="wide")
st.title("🛰️ LEO Link Budget Toolkit")
st.caption("ITU-R propagation (P.618, P.676, P.840, P.837-839) via ITU-Rpy · system noise from "
           "noise figure · capacity from Eb/N₀, DVB-S2/S2X ModCod and roll-off.")

d = Inputs()


def num(label, value, step=None, fmt=None, minv=None, key=None, help=None):
    return st.number_input(label, value=float(value), step=step, format=fmt, min_value=minv,
                           key=key, help=help)


AVAIL = {"99% (p = 1%)": 1.0, "99.5% (p = 0.5%)": 0.5, "99.9% (p = 0.1%)": 0.1,
         "99.95% (p = 0.05%)": 0.05, "99.99% (p = 0.01%)": 0.01, "Custom": None}

with st.sidebar:
    st.header("Inputs")
    with st.expander("Ground station & frequency", expanded=True):
        gs_lat = num("Ground station latitude (°)", d.gs_lat, 0.01, "%.4f")
        gs_lon = num("Ground station longitude (°)", d.gs_lon, 0.01, "%.4f")
        gs_h = num("Ground station height (m)", d.gs_height_m, 1.0, "%.1f", 0.0)
        re_km = num("Earth radius (km)", d.earth_radius_km, 0.001, "%.3f", 1.0)
        f_ghz = num("Frequency (GHz)", d.freq_ghz, 0.1, "%.3f", 1.0)
    with st.expander("Satellite geometry", expanded=True):
        s_lat = num("Satellite latitude (°)", d.sat_lat, 0.01, "%.4f")
        s_lon = num("Satellite longitude (°)", d.sat_lon, 0.01, "%.4f")
        s_alt = num("Satellite altitude (km)", d.sat_alt_km, 10.0, "%.1f", 1.0)
    with st.expander("ITU-R propagation", expanded=True):
        avail_label = st.selectbox("Link availability target", list(AVAIL), index=4)
        if AVAIL[avail_label] is None:
            p_pct = min(num("Exceedance p (% of year, 0.001 - 5)", 0.01, 0.001, "%.3f", 0.001), 5.0)
        else:
            p_pct = AVAIL[avail_label]
        tilt = num("Polarisation tilt angle (°)", d.polarisation_tilt_deg, 1.0, "%.0f", 0.0,
                   help="Tilt of the signal's polarisation relative to horizontal: 0 = horizontal, "
                        "90 = vertical, 45 = circular. Rain attenuation depends slightly on it.")
        use_r = st.checkbox("Override rain rate R0.01 (otherwise ITU-R P.837 map)", value=False)
        r001 = num("R0.01 (mm/h)", 25.0, 1.0, "%.1f", 0.0) if use_r else None
        tm = num("Rain/cloud medium temperature (K)", d.rain_medium_temp_k, 1.0, "%.1f", 1.0)
    with st.expander("Transmitter", expanded=True):
        ptx = num("Tx power (dBW)", d.tx_power_dbw, 0.5, "%.2f")
        gtx = num("Tx gain (dBi)", d.tx_gain_dbi, 0.5, "%.2f")
        oth = num("Other loss (dB)", d.other_loss_db, 0.1, "%.2f", 0.0)
    with st.expander("Receiver & system noise", expanded=True):
        dish = num("Dish diameter (m)", d.dish_m, 0.1, "%.2f", 0.05)
        eta = num("Aperture efficiency (0-1)", d.efficiency, 0.01, "%.2f", 0.01)
        perr = num("Antenna pointing error (°)", d.pointing_error_deg, 0.01, "%.3f", 0.0)
        bw = num("Allocated RF bandwidth B (Hz)", d.bandwidth_hz, 1e6, "%.0f", 1.0)
        nf = num("Receiver noise figure NF (dB)", d.nf_db, 0.1, "%.2f", 0.0)
        t_ext = num("External noise T_ext (K)", d.t_ext_k, 5.0, "%.1f", 0.0,
                    help="Sum of T_sky (atmospheric/cosmic noise seen by the antenna), T_feed "
                         "(feedhorn, cable and passive components) and T_ground (ground spillover).")
    with st.expander("Capacity (ModCod & roll-off)", expanded=True):
        table = st.radio("ModCod table", list(mc.TABLES), index=1, horizontal=True)
        rolloff = num("Roll-off α", d.rolloff, 0.05, "%.2f", 0.0)
        impl = num("Implementation loss (dB)", d.impl_loss_db, 0.1, "%.2f", 0.0)
        target = num("Required margin (dB)", d.margin_target_db, 0.5, "%.1f", 0.0,
                     help="0 = pick the highest ModCod whose required Eb/N₀ is below the available "
                          "Eb/N₀. Use 1-2 dB for a practical design margin.")

inp = Inputs(gs_lat=gs_lat, gs_lon=gs_lon, gs_height_m=gs_h, earth_radius_km=re_km, freq_ghz=f_ghz,
             sat_lat=s_lat, sat_lon=s_lon, sat_alt_km=s_alt, exceedance_pct=p_pct,
             polarisation_tilt_deg=tilt, r001_override_mmh=r001, rain_medium_temp_k=tm,
             tx_power_dbw=ptx, tx_gain_dbi=gtx, other_loss_db=oth, dish_m=dish, efficiency=eta,
             pointing_error_deg=perr, bandwidth_hz=bw, nf_db=nf, t_ext_k=t_ext, rolloff=rolloff,
             impl_loss_db=impl, margin_target_db=target, modcod_table=table)

try:
    with st.spinner("Computing ITU-R propagation (first run can take a few seconds)..."):
        res = leo_summary(inp)
except PropagationError as exc:
    st.error(str(exc)); st.stop()
except (ValueError, ZeroDivisionError) as exc:
    st.error(f"Cannot compute: {exc}"); st.stop()

g, b, cap = res["geometry"], res["budget"], res["capacity"]
des, clr = cap["design"], cap["clear"]
if g["elevation_deg"] <= 0:
    st.error(f"The satellite is below the horizon (elevation {g['elevation_deg']:.1f}°). "
             "Move the satellite closer to the ground station.")
    st.stop()

st.subheader("Summary")
c = st.columns(4)
c[0].metric("Elevation", f"{g['elevation_deg']:.1f}°")
c[1].metric("Slant range", f"{g['slant_range_km']:,.0f} km")
c[2].metric("Tsys clear / rain", f"{b['tsys_clear_k']:.0f} / {b['tsys_rain_k']:.0f} K")
c[3].metric("Total ITU-R attenuation", f"{b['total_atten_db']:.2f} dB")
c = st.columns(4)
c[0].metric(f"Design ModCod ({inp.availability_pct:g}% avail.)", des["modcod"] if des else "none")
c[1].metric("Capacity (design)", f"{des['capacity_mbps']:,.1f} Mbps" if des else "0 Mbps")
c[2].metric("Best ModCod, clear sky (ACM)", clr["modcod"] if clr else "none")
c[3].metric("Capacity (clear sky)", f"{clr['capacity_mbps']:,.1f} Mbps" if clr else "0 Mbps")
if des:
    st.success(f"At {inp.availability_pct:g}% availability the link supports **{des['modcod']}** "
               f"({des['spectral_eff']:.2f} bit/symbol): capacity **{des['capacity_mbps']:,.1f} Mbps** "
               f"in {inp.bandwidth_hz/1e6:g} MHz (α = {inp.rolloff:g}). Eb/N₀ (at rain) "
               f"{des['ebn0_avail_db']:.2f} dB vs required {des['ebn0_req_db']:.2f} dB "
               f"→ margin {des['margin_avail_db']:.2f} dB.")
else:
    st.error("No ModCod closes at this availability with the required margin. Increase EIRP, G/T or "
             "lower the availability / margin target.")
(st.info if "accepted" in res["status"] else st.warning)(res["status"])


try:
    with st.spinner("Running ITU-R model at each elevation..."):
        sweep_rows = elevation_sweep(inp)
except PropagationError as exc:
    st.error(str(exc)); st.stop()

secs = report.sections(inp, res, sweep_rows)


def show(name):
    cols, rows, dec = secs[name]
    df = pd.DataFrame(rows, columns=cols)
    if cols == report.PARAM_COLS:
        df["Value"] = df["Value"].map(lambda v: f"{v:,.{dec}f}" if isinstance(v, (int, float)) else v)
    else:
        df = df.round(dec)
    st.dataframe(df, hide_index=True, use_container_width=True)


st.download_button("⬇️ Export all results to Excel", report.build_excel(secs), "LEO_results.xlsx",
                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

t1, t2, t3, t4, t5, t6 = st.tabs(["Link budget", "Noise & capacity", "Geometry", "ITU-R propagation",
                                  "Elevation sweep", "Notes & assumptions"])
with t1:
    show("Link budget")
with t2:
    st.markdown("**System noise temperature**")
    show("System noise")
    st.markdown("**Capacity**")
    show("Capacity")
with t3:
    show("Geometry")
with t4:
    st.caption(f"Attenuation exceeded for {inp.exceedance_pct:g}% of an average year "
               f"({inp.availability_pct:g}% availability), at elevation {g['elevation_deg']:.1f}°.")
    show("ITU-R propagation")
with t5:
    cols, rows, dec = secs["Elevation sweep"]
    sweep = pd.DataFrame(rows, columns=cols)
    st.line_chart(sweep.set_index("Elevation (°)")[["Design capacity (Mbps)", "Clear-sky capacity (Mbps)"]])
    st.dataframe(sweep.round(dec), hide_index=True, use_container_width=True)

with t6:
    st.markdown(NOTES_MD)
