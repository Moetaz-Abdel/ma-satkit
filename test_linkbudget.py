"""Offline tests (no ITU-Rpy needed): geometry, link-budget arithmetic vs LEO_Toolkit.xlsx,
noise-temperature build-up, ModCod tables and capacity selection."""
import math
import random
from linkbudget import (Inputs, leo_summary, receiver_temperature_k, link_budget, capacity_summary)
from propagation import Propagation
from simple_model import simple_propagation
import modcod as mc

# Workbook equivalent: Tsys = 300 K  ->  T_rec = 120 K (NF = 10log10(1 + 120/290)) + T_ext = 180 K
WB = Inputs(nf_db=10 * math.log10(1 + 120 / 290), t_ext_k=180.0)

GEOM = {"elevation_deg": 50.21918180239014, "central_angle_deg": 3.989404314008012,
        "slant_range_km": 758.7419551758904, "azimuth_deg": 190.47742816785978,
        "nadir_deg": 35.79141388360185, "earth_half_angle_deg": 66.06653484004894,
        "footprint_radius_km": 2664.2611545243058, "orbital_speed_kms": 7.557865206532812,
        "period_min": 96.68719643210862}
BUDGET = {"tsys_rain_k": 550.9983432818747, "rx_peak_gain_dbi": 42.93996344858519,
          "beamwidth_deg": 1.31159200375, "pointing_loss_db": -0.06975634637136156,
          "noise_clear_dbw": -120.0266750356873, "noise_density_dbw_hz": -203.82878745280337,
          "additional_noise_rain_db": -2.6402903831611155, "g_over_t_db": 18.168750901388563,
          "fspl_db": 176.0724819002839, "spreading_loss_db": 128.59398062722522,
          "rtt_ms": 5.061789208357064, "eirp_dbw": 48, "c_rx_dbw": -89.34561200331264,
          "pfd_dbw_m2": -80.59398062722522, "epfd_dbw_m2": -80.66373697359658,
          "cn_clear_db": 30.681063032374666, "cn_rain_db": 17.44985791082174,
          "cn0_clear_dbhz": 114.48317544949073, "cn0_rain_dbhz": 101.25197032793781}


def test_matches_workbook():
    s = leo_summary(WB, provider=simple_propagation)
    bad = [k for k, v in GEOM.items() if not math.isclose(s["geometry"][k], v, rel_tol=1e-9)]
    bad += [k for k, v in BUDGET.items()
            if not math.isclose(s["budget"][k], v, rel_tol=1e-9, abs_tol=1e-9)]
    assert not bad, bad
    assert math.isclose(s["doppler_khz"], 294.8781723848581, rel_tol=1e-9)
    rb = 10 * math.log10(150e6)   # workbook Eb/N0 at its fixed 150 Mbps
    assert math.isclose(s["budget"]["cn0_clear_dbhz"] - rb, 32.72226285893392, rel_tol=1e-9)
    assert math.isclose(s["budget"]["cn0_rain_dbhz"] - rb, 19.49105773738099, rel_tol=1e-9)


def test_noise_temperature():
    assert math.isclose(receiver_temperature_k(0.0), 0.0, abs_tol=1e-12)
    assert math.isclose(receiver_temperature_k(3.0103), 290.0, rel_tol=1e-4)   # NF 3 dB -> 290 K
    i = Inputs(nf_db=1.5, t_ext_k=150.0)
    assert math.isclose(i.t_receiver_k, 290 * (10 ** 0.15 - 1))
    assert math.isclose(i.tsys_k, i.t_receiver_k + 150.0)
    p = Propagation.from_components(gas=0.5, cloud=0.5, rain=5.0, scint=0.3)
    b = link_budget(i, 800.0, p)
    t_rain = i.rain_medium_temp_k * (1 - 10 ** (-(p.rain_db + p.cloud_db) / 10))
    assert math.isclose(b["tsys_rain_k"], i.tsys_k + t_rain)       # Tsys,rain = Tsys + T_rain
    assert math.isclose(b["t_rain_k"], t_rain)


def test_combination_formula():
    p = Propagation.from_components(gas=1.0, cloud=0.5, rain=3.0, scint=0.4)
    assert math.isclose(p.total_db, 1.0 + math.sqrt(3.5 ** 2 + 0.4 ** 2))


def test_modcod_tables():
    assert len(mc.modcod_table("DVB-S2")) == 28
    assert len(mc.modcod_table("DVB-S2X")) == 28 + len(mc.S2X_EXTRA)
    bps = {"QPSK": 2, "8PSK": 3, "8APSK": 3, "16APSK": 4, "32APSK": 5, "64APSK": 6,
           "128APSK": 7, "256APSK": 8}
    for std, mod, rate, eta, es in mc.modcod_table("DVB-S2X"):
        num, den = rate.split("-")[0].split("/")
        nominal = bps[mod] * int(num) / int(den)
        assert 0.95 <= eta / nominal <= 1.0, (mod, rate, eta, nominal)   # catches transcription typos
    assert math.isclose(mc.required_ebn0_db(4.03, 1.487473), 2.3048, abs_tol=1e-3)


def test_capacity_formula_and_selection():
    rows = mc.evaluate(120.0, 110.0, 240e6, rolloff=0.2, impl_loss_db=1.0, target_margin_db=0.0)
    r = next(x for x in rows if x["modcod"] == "QPSK 3/4")
    assert math.isclose(r["capacity_mbps"], 240 / 1.2 * 1.487473, rel_tol=1e-9)   # B/(1+a) x eta
    assert math.isclose(r["symbol_rate_msps"], 200.0)
    assert math.isclose(r["ebn0_avail_db"], 110.0 - 10 * math.log10(r["capacity_mbps"] * 1e6))
    best = mc.select_best(rows, "closes_avail")
    assert best["closes_avail"]
    assert all(x["spectral_eff"] <= best["spectral_eff"] for x in rows if x["closes_avail"])


def test_selection_equals_esn0_criterion():
    """Eb/N0-per-capacity criterion must be identical to the simple Es/N0 test (self-consistency)."""
    random.seed(1)
    for _ in range(50):
        cn0 = random.uniform(85, 125)
        bw, ro, imp, tgt = 240e6, 0.2, 1.0, random.choice([0.0, 1.0, 2.0])
        rows = mc.evaluate(cn0, cn0, bw, ro, imp, tgt, "DVB-S2X")
        esn0 = cn0 - 10 * math.log10(bw / (1 + ro))
        for r in rows:
            assert r["closes_avail"] == (esn0 - r["esn0_ideal_db"] - imp >= tgt - 1e-9)


def test_capacity_grows_with_link_quality():
    caps = []
    for cn0 in range(90, 125, 3):
        c = mc.select_best(mc.evaluate(cn0, cn0, 240e6), "closes_avail")
        caps.append(c["capacity_mbps"] if c else 0.0)
    assert caps == sorted(caps) and caps[-1] > caps[0]
    assert mc.select_best(mc.evaluate(40, 40, 240e6), "closes_avail") is None   # hopeless link


def test_capacity_summary_end_to_end():
    s = leo_summary(Inputs(), provider=simple_propagation)
    c = s["capacity"]
    assert c["design"] is not None and c["clear"] is not None
    assert c["clear"]["capacity_mbps"] >= c["design"]["capacity_mbps"]   # clear sky >= faded


def test_hand_example():
    """Worked example from the chat: C/N0 = 100 dB-Hz, B = 240 MHz, alpha = 0.2, loss 1 dB, margin 0."""
    c = mc.capacity_chain(100.0, 240e6, 0.2, 1.0, 0.0, "DVB-S2X")
    assert math.isclose(c["symbol_rate_hz"], 200e6)
    assert math.isclose(c["esn0_avail_db"], 16.9897, abs_tol=1e-4)
    assert c["best"]["modcod"] == "64APSK 4/5"
    assert math.isclose(c["best"]["spectral_eff"], 4.735354)
    assert math.isclose(c["rb_bps"] / 1e6, 947.0708, abs_tol=1e-3)
    assert math.isclose(c["ebn0_avail_db"], 10.2362, abs_tol=1e-4)
    assert math.isclose(c["ebn0_avail_db"], c["ebn0_cross_check_db"], abs_tol=1e-9)
    assert math.isclose(c["ebn0_req_db"], 10.1165, abs_tol=1e-4)
    assert math.isclose(c["margin_db"], 0.1197, abs_tol=1e-4)
    nxt = next(r for r in mc.evaluate(100, 100, 240e6, 0.2, 1.0, 0.0) if r["modcod"] == "64APSK 5/6")
    assert nxt["margin_avail_db"] < 0          # next ModCod up fails by 0.56 dB


def test_default_geometry_example():
    """ITU-independent values to compare with the app at default inputs."""
    s = leo_summary(Inputs(), provider=simple_propagation)
    g, b = s["geometry"], s["budget"]
    assert round(g["elevation_deg"], 2) == 50.22 and round(g["slant_range_km"], 2) == 758.74
    assert round(b["fspl_db"], 2) == 176.07 and round(b["rx_peak_gain_dbi"], 2) == 42.94
    assert round(b["eirp_dbw"], 2) == 48.0 and round(Inputs().tsys_k, 1) == 299.6


def test_excel_export_single_sheet():
    import io
    from openpyxl import load_workbook
    import report
    from linkbudget import elevation_sweep
    inp = Inputs()
    res = leo_summary(inp, provider=simple_propagation)
    secs = report.sections(inp, res, elevation_sweep(inp, simple_propagation))
    wb = load_workbook(io.BytesIO(report.build_excel(secs)))
    assert wb.sheetnames == ["Results"]                      # everything on ONE sheet
    cells = [str(c.value) for row in wb["Results"].iter_rows() for c in row if c.value is not None]
    for title in secs:
        assert title in cells
    # outputs must not repeat inputs (the Inputs section is the only place they appear)
    for name in ("Link budget", "System noise", "Capacity"):
        labels = [r[0] for r in secs[name][1]]
        for banned in ("Other loss", "Noise figure", "External noise T_ext", "Allocated bandwidth", "Roll-off"):
            assert banned not in labels, (name, banned)
    assert not any("=" in lab for s in secs.values() for lab in [r[0] for r in s[1]] if isinstance(lab, str))


def test_labels_and_notes():
    import report
    from notes import NOTES_MD
    from linkbudget import elevation_sweep
    inp = Inputs()
    res = leo_summary(inp, provider=simple_propagation)
    secs = report.sections(inp, res, elevation_sweep(inp, simple_propagation))
    labels = [r[0] for s in secs.values() for r in s[1] if isinstance(r[0], str)]
    for want in ("C/N (at rain)", "C/N₀ (at rain)", "Es/N₀ (clear sky)", "Es/N₀ (at rain)", "Eb/N₀ (at rain)"):
        assert want in labels, want
    for gone in ("C/N (at availability)", "C/N₀ (at availability)", "Es/N₀ available (clear sky)",
                 "Es/N₀ available (at availability)", "Eb/N₀ available"):
        assert gone not in labels, gone
    for h in ("Standards", "Propagation and Link Budget", "Capacity and Throughput", "Availability",
              "Geometry and Network Performance", "Regulatory and Operational Use"):
        assert f"#### {h}" in NOTES_MD, h


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("OK - offline tests passed")
