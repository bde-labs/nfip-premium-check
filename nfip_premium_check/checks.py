from typing import List, Tuple

from .model import Row
from .rules import ICC_CAP, PROBATION_FEE, expected_fpf, expected_hfiaa, icc_milli, reserve_half_up

NOTE = "note: arithmetic against the October 2025 NFIP manual's published amounts only; amounts change by edition; not a quote, a flood zone determination or advice"
Finding = Tuple[str, str, str, str]


def mismatch(pid: str, field: str, expected: int, found: int) -> Finding:
    return (pid, field, "error", "expected %d, found %d" % (expected, found))


def evaluate_row(row: Row) -> List[Finding]:
    pid = row["policy_id"]
    out: List[Finding] = []
    base = row["building_premium"] + row["contents_premium"] - row["mitigation_discount"] - row["crs_discount"]
    full = base + row["icc_premium"]
    if row["full_risk_premium"] != full:
        out.append(mismatch(pid, "full_risk_premium", full, row["full_risk_premium"]))
    discounted = row["full_risk_premium"] - row["cap_discount"]
    if row["discounted_premium"] != discounted:
        out.append(mismatch(pid, "discounted_premium", discounted, row["discounted_premium"]))
    total = row["discounted_premium"] + row["reserve_fund"] + row["hfiaa"] + row["fpf"] + row["probation_surcharge"]
    if row["total_payment"] != total:
        out.append(mismatch(pid, "total_payment", total, row["total_payment"]))
    icc = row["icc_premium"]
    icc_error = False
    if icc > ICC_CAP:
        out.append((pid, "icc_premium", "error", "above the cap of %d, found %d" % (ICC_CAP, icc)))
        icc_error = True
    if not row["icc_eligible"] and icc != 0:
        out.append(mismatch(pid, "icc_premium", 0, icc))
        icc_error = True
    if row["icc_eligible"] and not icc_error:
        wanted = icc_milli(base)
        if abs(1000 * icc - wanted) > 1000:
            out.append((pid, "icc-rule", "warn", "warning: icc_premium is %d but the smaller of 75 and 1.9 percent of the base is about %d; the manual is unclear whether discounts come off the base first" % (icc, (wanted + 500) // 1000)))
    if row["gfip"]:
        if row["reserve_fund"] != 0:
            out.append(mismatch(pid, "reserve_fund", 0, row["reserve_fund"]))
    elif abs(100 * row["reserve_fund"] - 18 * row["discounted_premium"]) > 100:
        out.append(mismatch(pid, "reserve_fund", reserve_half_up(row["discounted_premium"]), row["reserve_fund"]))
    wanted_hfiaa = expected_hfiaa(row["occupancy"], row["primary_residence"])
    if row["hfiaa"] != wanted_hfiaa:
        out.append(mismatch(pid, "hfiaa", wanted_hfiaa, row["hfiaa"]))
    wanted_fpf = expected_fpf(row["occupancy"], row["total_units"])
    if row["fpf"] != wanted_fpf:
        out.append(mismatch(pid, "fpf", wanted_fpf, row["fpf"]))
    wanted_probation = PROBATION_FEE if row["probation"] else 0
    if row["probation_surcharge"] != wanted_probation:
        out.append(mismatch(pid, "probation_surcharge", wanted_probation, row["probation_surcharge"]))
    return out


def evaluate(rows: List[Row]) -> List[Finding]:
    out: List[Finding] = []
    for row in rows:
        out.extend(evaluate_row(row))
    return out
