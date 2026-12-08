"""DVB-S2 / DVB-S2X ModCod tables and capacity selection.

Sources (Es/N0 = ideal demodulator, AWGN, normal FECFRAME 64,800, 50 LDPC iterations, no pilots):
  * DVB-S2  : ETSI EN 302 307-1 V1.4.1, Table 13 (quasi-error-free, PER = 1e-7)
  * DVB-S2X : ETSI EN 302 307-2 V1.4.1, Table 20a (new ModCods only; quasi-error-free FER = 1e-5,
              AWGN linear channel). The DVB-S2X table = the DVB-S2 rows + these rows.
Note the two criteria differ (PER 1e-7 vs FER 1e-5) - a small difference. Add the modem's
implementation loss on top. DVB-S2X ModCods not listed (very-low-SNR, wideband) are omitted.
The S2X rows were transcribed from the standard; verify against your copy before a formal design.
"""
from __future__ import annotations
import math

# (modulation, code rate, spectral efficiency [information bit/symbol], ideal Es/N0 [dB])
S2 = [
    ("QPSK", "1/4", 0.490243, -2.35), ("QPSK", "1/3", 0.656448, -1.24),
    ("QPSK", "2/5", 0.789412, -0.30), ("QPSK", "1/2", 0.988858, 1.00),
    ("QPSK", "3/5", 1.188304, 2.23), ("QPSK", "2/3", 1.322253, 3.10),
    ("QPSK", "3/4", 1.487473, 4.03), ("QPSK", "4/5", 1.587196, 4.68),
    ("QPSK", "5/6", 1.654663, 5.18), ("QPSK", "8/9", 1.766451, 6.20),
    ("QPSK", "9/10", 1.788612, 6.42),
    ("8PSK", "3/5", 1.779991, 5.50), ("8PSK", "2/3", 1.980636, 6.62),
    ("8PSK", "3/4", 2.228124, 7.91), ("8PSK", "5/6", 2.478562, 9.35),
    ("8PSK", "8/9", 2.646012, 10.69), ("8PSK", "9/10", 2.679207, 10.98),
    ("16APSK", "2/3", 2.637201, 8.97), ("16APSK", "3/4", 2.966728, 10.21),
    ("16APSK", "4/5", 3.165623, 11.03), ("16APSK", "5/6", 3.300184, 11.61),
    ("16APSK", "8/9", 3.523143, 12.89), ("16APSK", "9/10", 3.567342, 13.13),
    ("32APSK", "3/4", 3.703295, 12.73), ("32APSK", "4/5", 3.951571, 13.64),
    ("32APSK", "5/6", 4.119540, 14.28), ("32APSK", "8/9", 4.397854, 15.69),
    ("32APSK", "9/10", 4.453027, 16.05),
]
S2X_EXTRA = [
    ("QPSK", "2/9", 0.434841, -2.85), ("QPSK", "13/45", 0.567805, -2.03),
    ("QPSK", "9/20", 0.889135, 0.22), ("QPSK", "11/20", 1.088581, 1.45),
    ("8APSK", "5/9-L", 1.647211, 4.73), ("8APSK", "26/45-L", 1.713601, 5.13),
    ("8PSK", "23/36", 1.896173, 6.12), ("8PSK", "25/36", 2.062148, 7.02),
    ("8PSK", "13/18", 2.145136, 7.49),
    ("16APSK", "1/2-L", 1.972253, 5.97), ("16APSK", "8/15-L", 2.104850, 6.55),
    ("16APSK", "5/9-L", 2.193247, 6.84), ("16APSK", "26/45", 2.281645, 7.51),
    ("16APSK", "3/5", 2.370043, 7.80), ("16APSK", "3/5-L", 2.370043, 7.41),
    ("16APSK", "28/45", 2.458441, 8.10), ("16APSK", "23/36", 2.524739, 8.38),
    ("16APSK", "2/3-L", 2.635236, 8.43), ("16APSK", "25/36", 2.745734, 9.27),
    ("16APSK", "13/18", 2.856231, 9.71), ("16APSK", "7/9", 3.077225, 10.65),
    ("16APSK", "77/90", 3.386618, 11.99),
    ("32APSK", "2/3-L", 3.291954, 11.10), ("32APSK", "32/45", 3.510192, 11.75),
    ("32APSK", "11/15", 3.620536, 12.17), ("32APSK", "7/9", 3.841226, 13.05),
    ("64APSK", "32/45-L", 4.206428, 13.98), ("64APSK", "11/15", 4.338659, 14.81),
    ("64APSK", "7/9", 4.603122, 15.47), ("64APSK", "4/5", 4.735354, 15.87),
    ("64APSK", "5/6", 4.936639, 16.55),
    ("128APSK", "3/4", 5.163248, 17.73), ("128APSK", "7/9", 5.355556, 18.53),
    ("256APSK", "29/45-L", 5.065690, 16.98), ("256APSK", "2/3-L", 5.241514, 17.24),
    ("256APSK", "31/45-L", 5.417338, 18.10), ("256APSK", "32/45", 5.593162, 18.59),
    ("256APSK", "11/15-L", 5.768987, 18.84), ("256APSK", "3/4", 5.900855, 19.57),
]
TABLES = ("DVB-S2", "DVB-S2X")


def modcod_table(name: str = "DVB-S2X") -> list[tuple]:
    """List of (standard, modulation, rate, spectral_eff, esn0_ideal) sorted by efficiency."""
    if name not in TABLES:
        raise ValueError(f"Unknown table {name!r}; choose from {TABLES}")
    rows = [("DVB-S2", *r) for r in S2]
    if name == "DVB-S2X":
        rows += [("DVB-S2X", *r) for r in S2X_EXTRA]
    return sorted(rows, key=lambda r: (r[3], r[4]))


def label(mod: str, rate: str) -> str:
    return f"{mod} {rate}"


def required_ebn0_db(esn0_db: float, spectral_eff: float, impl_loss_db: float = 0.0) -> float:
    """Eb/N0 = Es/N0 - 10log10(information bits per symbol) + implementation loss."""
    return esn0_db - 10 * math.log10(spectral_eff) + impl_loss_db


def symbol_rate_hz(bandwidth_hz: float, rolloff: float) -> float:
    """Usable symbol rate: B / (1 + alpha)."""
    return bandwidth_hz / (1 + rolloff)


def evaluate(cn0_clear_dbhz: float, cn0_avail_dbhz: float, bandwidth_hz: float,
             rolloff: float = 0.2, impl_loss_db: float = 1.0, target_margin_db: float = 0.0,
             table: str = "DVB-S2X") -> list[dict]:
    """Evaluate every ModCod using the capacity it would deliver in the allocated bandwidth.

    capacity = B/(1+alpha) x eta. Because Eb/N0 depends on the bit rate, each ModCod is judged at
    its own capacity: Eb/N0 available = C/N0 - 10log10(capacity); required = Es/N0 - 10log10(eta)
    + implementation loss. (Equivalent to comparing Es/N0, so the result is self-consistent.)
    """
    rs = symbol_rate_hz(bandwidth_hz, rolloff)
    rows = []
    for std, mod, rate, eta, es in modcod_table(table):
        cap = rs * eta
        req = required_ebn0_db(es, eta, impl_loss_db)
        eb_clear = cn0_clear_dbhz - 10 * math.log10(cap)
        eb_av = cn0_avail_dbhz - 10 * math.log10(cap)
        m_clear, m_av = eb_clear - req, eb_av - req
        rows.append(dict(standard=std, modcod=label(mod, rate), modulation=mod, code_rate=rate,
                         spectral_eff=eta, esn0_ideal_db=es, ebn0_req_db=req,
                         symbol_rate_msps=rs / 1e6, capacity_mbps=cap / 1e6,
                         ebn0_clear_db=eb_clear, margin_clear_db=m_clear,
                         ebn0_avail_db=eb_av, margin_avail_db=m_av,
                         closes_clear=m_clear >= target_margin_db,
                         closes_avail=m_av >= target_margin_db))
    return rows


def select_best(rows: list[dict], key: str = "closes_avail"):
    """Highest spectral efficiency among ModCods whose margin meets the target (None if none)."""
    ok = [r for r in rows if r[key]]
    return max(ok, key=lambda r: (r["spectral_eff"], -r["ebn0_req_db"])) if ok else None


def capacity_chain(cn0_dbhz: float, bandwidth_hz: float, rolloff: float = 0.2,
                   impl_loss_db: float = 1.0, target_margin_db: float = 0.0,
                   table: str = "DVB-S2X") -> dict:
    """Step-by-step capacity calculation from a given C/N0 (for hand checking).

    1. Rs = B/(1+alpha)   2. Es/N0 = C/N0 - 10log10(Rs)   3. pick ModCod (highest eta that meets
    Es/N0_req + loss + margin)   4. Rb = eta x Rs   5. Eb/N0 = C/N0 - 10log10(Rb)
    6. required Eb/N0 = Es/N0_req - 10log10(eta) + loss   7. margin = 5 - 6.
    """
    rs = symbol_rate_hz(bandwidth_hz, rolloff)
    esn0 = cn0_dbhz - 10 * math.log10(rs)
    rows = evaluate(cn0_dbhz, cn0_dbhz, bandwidth_hz, rolloff, impl_loss_db, target_margin_db, table)
    best = select_best(rows, "closes_avail")
    out = dict(symbol_rate_hz=rs, ten_log_rs_db=10 * math.log10(rs), esn0_avail_db=esn0,
               esn0_limit_db=esn0 - impl_loss_db - target_margin_db, best=best)
    if best:
        rb = best["spectral_eff"] * rs
        out.update(rb_bps=rb, ten_log_rb_db=10 * math.log10(rb),
                   ebn0_avail_db=cn0_dbhz - 10 * math.log10(rb),
                   ebn0_cross_check_db=esn0 - 10 * math.log10(best["spectral_eff"]),
                   ebn0_req_db=best["ebn0_req_db"], margin_db=best["margin_avail_db"])
    return out
