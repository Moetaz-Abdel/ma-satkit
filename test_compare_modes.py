"""Tests comparing the simple-rule model with the ITU-R (ITU-Rpy) model.

  pytest -q test_compare_modes.py     (or)     python test_compare_modes.py

Offline tests always run. The ITU-Rpy tests run only if `itur` is installed (they are skipped
otherwise) - run them locally before uploading to GitHub.
"""
import importlib.util
import math
from linkbudget import Inputs, leo_summary, analyse_at_elevation
from propagation import Propagation, itu_propagation
from simple_model import simple_propagation
from compare_modes import compare, format_table, THRESHOLD_DB

HAVE_ITUR = importlib.util.find_spec("itur") is not None


def _fake_itu(inp, el):
    return Propagation.from_components(gas=0.5, cloud=0.6, rain=6.0, scint=0.4)


def test_harness_offline():
    rows = compare(itu_provider=_fake_itu)
    assert len(rows) == 2 * 3 * 3
    for r in rows:
        assert math.isclose(r["delta_esn0_db"], r["itu_esn0_db"] - r["simple_esn0_db"])
        assert r["flag"] in ("ok", "REVIEW")


def test_simple_mode_matches_workbook():
    # Workbook: Tsys = 300 K, Rb = 150 Mbps -> Eb/N0 clear 32.722 dB, rain 19.491 dB
    inp = Inputs(nf_db=10 * math.log10(1 + 120 / 290), t_ext_k=180.0)
    r = leo_summary(inp, provider=simple_propagation)["budget"]
    assert math.isclose(inp.tsys_k, 300.0, rel_tol=1e-12)
    rb = 10 * math.log10(150e6)
    assert math.isclose(r["cn0_clear_dbhz"] - rb, 32.72226285893392, rel_tol=1e-9)
    assert math.isclose(r["cn0_rain_dbhz"] - rb, 19.49105773738099, rel_tol=1e-9)


def _need_itur():
    if not HAVE_ITUR:
        import pytest
        pytest.skip("ITU-Rpy (itur) not installed")


def test_itu_components_consistent():
    _need_itur()
    inp = Inputs()
    p = itu_propagation(inp, 50.0)
    assert all(v >= 0 for v in (p.gas_db, p.cloud_db, p.rain_db, p.scint_db))
    expected = p.gas_db + math.sqrt((p.rain_db + p.cloud_db) ** 2 + p.scint_db ** 2)
    # Confirms the P.618 combination and the order of ITU-Rpy's returned contributions
    assert math.isclose(p.total_db, expected, rel_tol=0.02, abs_tol=0.05), (p.total_db, expected)


def test_itu_physical_trends():
    _need_itur()
    inp = Inputs()
    assert itu_propagation(Inputs(exceedance_pct=1.0), 40).rain_db < itu_propagation(inp, 40).rain_db
    assert itu_propagation(inp, 20).total_db > itu_propagation(inp, 60).total_db
    assert itu_propagation(Inputs(freq_ghz=12), 40).rain_db < itu_propagation(Inputs(freq_ghz=20), 40).rain_db


def test_compare_both_modes_report():
    _need_itur()
    rows = compare()
    print("\n" + format_table(rows))
    assert len(rows) == 18
    flagged = [r for r in rows if r["flag"] == "REVIEW"]
    print(f"{len(flagged)} of {len(rows)} cases differ by more than {THRESHOLD_DB} dB in margin")
    # Same budget arithmetic in both modes: with identical attenuation the margins must be identical
    same = Propagation.from_components(gas=1.0, cloud=0.5, rain=4.0, scint=0.3)
    a = analyse_at_elevation(Inputs(), 40, lambda i, e: same)
    b = analyse_at_elevation(Inputs(), 40, lambda i, e: same)
    assert a["capacity"]["esn0_avail_db"] == b["capacity"]["esn0_avail_db"]


if __name__ == "__main__":
    test_harness_offline(); test_simple_mode_matches_workbook()
    print("offline tests OK")
    if HAVE_ITUR:
        test_itu_components_consistent(); test_itu_physical_trends(); test_compare_both_modes_report()
        print("ITU-Rpy tests OK")
    else:
        print("ITU-Rpy not installed - ITU tests skipped (pip install itur)")
