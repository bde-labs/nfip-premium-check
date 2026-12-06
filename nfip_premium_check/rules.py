from typing import Tuple

ICC_CAP = 75
RESERVE_PERCENT = 18
ICC_PERMILLE_OF_BASE = 19
PROBATION_FEE = 50
HFIAA_PRIMARY_FEE = 25
HFIAA_OTHER_FEE = 250
FPF_STANDARD = 47
HFIAA_PRIMARY_OCCUPANCIES = ("single_family", "manufactured_residential", "residential_unit", "two_to_four")
CONDO_TIERS: Tuple[Tuple[int, int], ...] = ((20, 47), (40, 20), (100, 10))
CONDO_TOP_FEE = 2


def condo_fee(units: int) -> int:
    """Federal Policy Fee for a condominium building: 47 per unit up to 20, 20 up to 40, 10 up to 100, 2 above."""
    total = 0
    low = 0
    for high, fee in CONDO_TIERS:
        total += max(0, min(units, high) - low) * fee
        low = high
    return total + max(0, units - low) * CONDO_TOP_FEE


def expected_fpf(occupancy: str, units: int) -> int:
    if occupancy == "condo_building":
        return condo_fee(units)
    return FPF_STANDARD


def expected_hfiaa(occupancy: str, primary: bool) -> int:
    if primary and occupancy in HFIAA_PRIMARY_OCCUPANCIES:
        return HFIAA_PRIMARY_FEE
    return HFIAA_OTHER_FEE


def reserve_half_up(discounted: int) -> int:
    """18 percent of the discounted premium in whole dollars, halves rounded up."""
    return (RESERVE_PERCENT * discounted + 50) // 100


def icc_milli(base: int) -> int:
    """The ICC rule in thousandths of a dollar: the smaller of 75 dollars and 1.9 percent of the base, never below 0."""
    return max(0, min(ICC_CAP * 1000, ICC_PERMILLE_OF_BASE * base))
