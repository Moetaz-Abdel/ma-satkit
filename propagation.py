"""ITU-R atmospheric propagation via ITU-Rpy (https://pypi.org/project/itur/).

Covers P.618 (rain, scintillation, combination), P.676 (gases), P.840 (clouds), P.838 / P.837 /
P.839 (rain parameters, used internally by ITU-Rpy). Values are for a given percentage of the
average year that the attenuation is exceeded (p).
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from functools import lru_cache


class PropagationError(RuntimeError):
    """Raised when ITU-Rpy is missing or fails for the requested inputs."""


@dataclass(frozen=True)
class Propagation:
    gas_db: float      # P.676
    cloud_db: float    # P.840
    rain_db: float     # P.618 (rain)
    scint_db: float    # P.618 (scintillation)
    total_db: float    # P.618 combination: gas + sqrt((rain + cloud)^2 + scint^2)
    clear_db: float    # attenuation applied in the "clear sky" case (gas only)
    noise_db: float    # attenuation that raises sky noise (rain + cloud)

    @staticmethod
    def from_components(gas, cloud, rain, scint, total=None) -> "Propagation":
        if total is None:
            total = gas + math.sqrt((rain + cloud) ** 2 + scint ** 2)
        return Propagation(gas, cloud, rain, scint, total, clear_db=gas, noise_db=rain + cloud)


def _scalar(x) -> float:
    import numpy as np
    x = getattr(x, "value", x)
    return float(np.asarray(x, dtype=float).reshape(-1)[0])


@lru_cache(maxsize=512)
def _itu_cached(lat, lon, f_ghz, el_deg, p_pct, dish_m, hs_km, tau_deg, eta, r001):
    try:
        import itur
    except ImportError as exc:  # pragma: no cover
        raise PropagationError("ITU-Rpy is not installed. Run: pip install itur") from exc
    kwargs = dict(hs=hs_km, tau=tau_deg, eta=eta, return_contributions=True)
    if r001 is not None:
        kwargs["R001"] = r001
    try:
        ag, ac, ar, as_, at = itur.atmospheric_attenuation_slant_path(
            lat, lon, f_ghz * itur.u.GHz, el_deg, p_pct, dish_m * itur.u.m, **kwargs)
    except Exception as exc:
        raise PropagationError(f"ITU-Rpy failed: {exc}") from exc
    ag, ac, ar, as_, at = (_scalar(v) for v in (ag, ac, ar, as_, at))
    return ag, ac, ar, as_, at


def itu_propagation(inp, el_deg: float) -> Propagation:
    """Attenuation components for the ground station in `inp` at elevation `el_deg`."""
    ag, ac, ar, as_, at = _itu_cached(
        round(inp.gs_lat, 4), round(inp.gs_lon, 4), round(inp.freq_ghz, 4), round(el_deg, 3),
        round(inp.exceedance_pct, 4), round(inp.dish_m, 3), round(inp.gs_height_m / 1000, 4),
        round(inp.polarisation_tilt_deg, 2), round(inp.efficiency, 3), inp.r001_override_mmh)
    return Propagation(gas_db=ag, cloud_db=ac, rain_db=ar, scint_db=as_, total_db=at,
                       clear_db=ag, noise_db=ar + ac)
