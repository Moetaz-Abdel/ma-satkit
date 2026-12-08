"""LEGACY simple-rule atmospheric model from the original LEO_Toolkit.xlsx.

NOT used by the app. Kept only for regression tests and for comparing with the ITU-R model
(see compare_modes.py). The rules are crude: rain uses fixed k / alpha / R0.01 that do not
change with frequency or availability, and cloud / gas are straight-line formulas.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from propagation import Propagation


@dataclass
class SimpleRules:
    rain_height_km: float = 3.0
    rain_rate_mmh: float = 25.0
    rain_k: float = 0.075
    rain_alpha: float = 1.12
    cloud_lwc: float = 2.0
    cloud_coeff: float = 0.08
    cloud_path_km: float = 2.0
    oxygen_db_per_ghz: float = 0.05
    vapour_db_per_ghz: float = 0.02
    scint_coeff: float = 3.0


def simple_propagation(inp, el_deg: float, rules: SimpleRules = SimpleRules()) -> Propagation:
    gamma = rules.rain_k * rules.rain_rate_mmh ** rules.rain_alpha
    rain = gamma * (rules.rain_height_km - inp.gs_height_m / 1000) / math.sin(math.radians(el_deg))
    cloud = rules.cloud_coeff * rules.cloud_lwc * rules.cloud_path_km
    gas = (rules.oxygen_db_per_ghz + rules.vapour_db_per_ghz) * inp.freq_ghz
    scint = rules.scint_coeff / math.sqrt(el_deg)
    base = gas + cloud + scint                      # workbook keeps these in the clear-sky case
    return Propagation(gas_db=gas, cloud_db=cloud, rain_db=rain, scint_db=scint,
                       total_db=base + rain, clear_db=base, noise_db=rain)
