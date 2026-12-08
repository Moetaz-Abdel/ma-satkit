"""Compare the legacy simple-rule model with the ITU-R model (ITU-Rpy) over a set of cases.

    python compare_modes.py          # needs ITU-Rpy installed (pip install -r requirements.txt)

The simple model has no dependence on availability and uses fixed rain parameters, so large
differences are expected, especially away from 20 GHz / 0.01 %. Differences above THRESHOLD_DB
are flagged 'REVIEW' - they are a prompt to investigate, not automatically an error.
"""
from __future__ import annotations
from dataclasses import replace
from itertools import product
from linkbudget import Inputs, analyse_at_elevation
from propagation import itu_propagation
from simple_model import simple_propagation

THRESHOLD_DB = 3.0
FREQS_GHZ = (12.0, 20.0)
ELEVATIONS = (20.0, 40.0, 60.0)
EXCEEDANCE = (1.0, 0.1, 0.01)


def compare(base: Inputs | None = None, itu_provider=itu_propagation, simple_provider=simple_propagation,
            freqs=FREQS_GHZ, elevations=ELEVATIONS, exceedances=EXCEEDANCE) -> list[dict]:
    base = base or Inputs()
    rows = []
    for f, el, p in product(freqs, elevations, exceedances):
        inp = replace(base, freq_ghz=f, exceedance_pct=p)
        rs, ri = (analyse_at_elevation(inp, el, pr) for pr in (simple_provider, itu_provider))
        bs, bi, cs, ci = rs["budget"], ri["budget"], rs["capacity"], ri["capacity"]
        cap = lambda c: c["design"]["capacity_mbps"] if c["design"] else 0.0
        d_es = ci["esn0_avail_db"] - cs["esn0_avail_db"]
        rows.append(dict(freq_ghz=f, elevation_deg=el, exceedance_pct=p,
                         simple_total_db=bs["total_atten_db"], itu_total_db=bi["total_atten_db"],
                         itu_rain_db=bi["rain_db"], itu_cloud_db=bi["cloud_db"], itu_gas_db=bi["gas_db"],
                         itu_scint_db=bi["scint_db"], delta_atten_db=bi["total_atten_db"] - bs["total_atten_db"],
                         simple_esn0_db=cs["esn0_avail_db"], itu_esn0_db=ci["esn0_avail_db"],
                         delta_esn0_db=d_es, simple_capacity_mbps=cap(cs), itu_capacity_mbps=cap(ci),
                         flag="REVIEW" if abs(d_es) > THRESHOLD_DB else "ok"))
    return rows


def format_table(rows: list[dict]) -> str:
    head = (f"{'f GHz':>6} {'el':>4} {'p %':>6} | {'simple A':>8} {'ITU A':>7} {'ITU rain':>8} "
            f"{'cloud':>6} {'gas':>5} {'scint':>5} | {'simple Es/N0':>12} {'ITU Es/N0':>9} {'dEs/N0':>7} "
            f"| {'cap simple':>10} {'cap ITU':>8}  flag")
    out = [head, "-" * len(head)]
    for r in rows:
        out.append(f"{r['freq_ghz']:6.1f} {r['elevation_deg']:4.0f} {r['exceedance_pct']:6.2f} | "
                   f"{r['simple_total_db']:8.2f} {r['itu_total_db']:7.2f} {r['itu_rain_db']:8.2f} "
                   f"{r['itu_cloud_db']:6.2f} {r['itu_gas_db']:5.2f} {r['itu_scint_db']:5.2f} | "
                   f"{r['simple_esn0_db']:12.2f} {r['itu_esn0_db']:9.2f} {r['delta_esn0_db']:7.2f} | "
                   f"{r['simple_capacity_mbps']:10.1f} {r['itu_capacity_mbps']:8.1f}  {r['flag']}")
    out.append("A = total atmospheric attenuation (dB); Es/N0 = available at the chosen availability (dB); "
               "capacity = Mbps of the best supported ModCod (0 = link does not close).")
    return "\n".join(out)


if __name__ == "__main__":
    print(format_table(compare()))
