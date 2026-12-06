import contextlib
import io
import os
import unittest
from typing import Any, Dict, List, Tuple

from nfip_premium_check.checks import NOTE, evaluate
from nfip_premium_check.cli import main
from nfip_premium_check.model import COLUMNS, InputError, Row, parse_policies
from nfip_premium_check.rules import condo_fee, expected_fpf, expected_hfiaa, icc_milli, reserve_half_up

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE: Dict[str, str] = {
    "policy_id": "T-1", "occupancy": "single_family", "primary_residence": "yes", "gfip": "no", "icc_eligible": "yes",
    "total_units": "1", "probation": "no", "building_premium": "900", "contents_premium": "300", "icc_premium": "21",
    "mitigation_discount": "0", "crs_discount": "100", "full_risk_premium": "1121", "cap_discount": "21",
    "discounted_premium": "1100", "reserve_fund": "198", "hfiaa": "25", "fpf": "47", "probation_surcharge": "0",
    "total_payment": "1370",
}


def csv_bytes(rows: List[Dict[str, str]], header: Tuple[str, ...] = COLUMNS) -> bytes:
    lines = [",".join(header)] + [",".join(r[c] for c in header) for r in rows]
    return (chr(10).join(lines) + chr(10)).encode("utf-8")


def fixed(**changes: str) -> Dict[str, str]:
    """BASE with the changes applied; every sum line not named in the changes is recomputed so it stays consistent."""
    d = dict(BASE, **changes)
    if "full_risk_premium" not in changes:
        d["full_risk_premium"] = str(int(d["building_premium"]) + int(d["contents_premium"]) + int(d["icc_premium"]) - int(d["mitigation_discount"]) - int(d["crs_discount"]))
    if "discounted_premium" not in changes:
        d["discounted_premium"] = str(int(d["full_risk_premium"]) - int(d["cap_discount"]))
    if "reserve_fund" not in changes:
        d["reserve_fund"] = "0" if d["gfip"] == "yes" else str((18 * int(d["discounted_premium"]) + 50) // 100)
    if "total_payment" not in changes:
        d["total_payment"] = str(sum(int(d[k]) for k in ("discounted_premium", "reserve_fund", "hfiaa", "fpf", "probation_surcharge")))
    return d


def row(**changes: str) -> Row:
    return parse_policies(csv_bytes([fixed(**changes)]))[0]


def found(**changes: str) -> List[Tuple[str, str, str]]:
    return [(pid, field, sev) for pid, field, sev, _ in evaluate([row(**changes)])]


def texts(**changes: str) -> List[str]:
    return [text for _, _, _, text in evaluate([row(**changes)])]


def run(args: List[str]) -> List[object]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return [code, out.getvalue(), err.getvalue()]


def sample(name: str) -> str:
    return os.path.join(ROOT, "samples", name)


def input_error(data: bytes) -> str:
    try:
        parse_policies(data)
    except InputError as exc:
        return str(exc)
    return ""


class PremiumCheckTests(unittest.TestCase):
    def test_clean_rows_and_sample_exit_zero(self) -> None:
        self.assertEqual(found(), [])
        code, out, err = run([sample("clean.csv")])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, "no premium-line problems" + chr(10) + NOTE + chr(10))
        self.assertIn("not a quote", NOTE)

    def test_sum_lines(self) -> None:
        self.assertEqual(found(full_risk_premium="1122"), [("T-1", "full_risk_premium", "error")])
        self.assertEqual(texts(full_risk_premium="1122"), ["expected 1121, found 1122"])
        self.assertEqual(found(discounted_premium="1099"), [("T-1", "discounted_premium", "error")])
        self.assertEqual(texts(discounted_premium="1099"), ["expected 1100, found 1099"])
        self.assertEqual(found(total_payment="1371"), [("T-1", "total_payment", "error")])
        self.assertEqual(texts(total_payment="1371"), ["expected 1370, found 1371"])
        self.assertEqual(found(building_premium="901", icc_premium="21"), [])
        self.assertEqual(found(mitigation_discount="50", icc_premium="20"), [])
        self.assertEqual(texts(full_risk_premium="1122", discounted_premium="1100", reserve_fund="198", total_payment="1370"), ["expected 1121, found 1122", "expected 1101, found 1100"])

    def test_icc_cap_and_eligibility(self) -> None:
        self.assertEqual(found(icc_premium="80"), [("T-1", "icc_premium", "error")])
        self.assertEqual(texts(icc_premium="80"), ["above the cap of 75, found 80"])
        self.assertEqual(found(icc_premium="75", building_premium="9000"), [])
        self.assertEqual(found(icc_eligible="no", icc_premium="21"), [("T-1", "icc_premium", "error")])
        self.assertEqual(texts(icc_eligible="no", icc_premium="21"), ["expected 0, found 21"])
        self.assertEqual(found(icc_eligible="no", icc_premium="0"), [])
        self.assertEqual([f[1] for f in found(icc_eligible="no", icc_premium="90")], ["icc_premium", "icc_premium"])

    def test_icc_rule_warning(self) -> None:
        small = dict(building_premium="100", contents_premium="0", crs_discount="0", cap_discount="0", icc_premium="75")
        self.assertEqual(found(**small), [("T-1", "icc-rule", "warn")])
        self.assertIn("about 2;", texts(**small)[0])
        self.assertIn("unclear whether discounts come off", texts(**small)[0])
        self.assertEqual(icc_milli(1100), 20900)
        self.assertEqual(icc_milli(10000), 75000)
        self.assertEqual(icc_milli(-5), 0)
        for icc, expect in (("20", []), ("21", []), ("19", [("T-1", "icc-rule", "warn")]), ("22", [("T-1", "icc-rule", "warn")])):
            with self.subTest(icc=icc):
                self.assertEqual(found(icc_premium=icc), expect)
        self.assertEqual(found(building_premium="800", icc_premium="20"), [])
        self.assertEqual(found(building_premium="800", icc_premium="18"), [])
        self.assertEqual(found(building_premium="800", icc_premium="21"), [("T-1", "icc-rule", "warn")])
        code, out, err = run([sample("icc_warning.csv")])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("policy W-001: icc-rule: warning: icc_premium is 75", out)
        self.assertIn("problems: 0 errors, 1 warnings", out)

    def test_reserve_fund(self) -> None:
        self.assertEqual(reserve_half_up(1100), 198)
        self.assertEqual(reserve_half_up(1103), 199)
        self.assertEqual(reserve_half_up(1102), 198)
        for value in ("197", "198", "199"):
            with self.subTest(value=value):
                self.assertEqual(found(reserve_fund=value), [])
        self.assertEqual(found(reserve_fund="200"), [("T-1", "reserve_fund", "error")])
        self.assertEqual(found(reserve_fund="196"), [("T-1", "reserve_fund", "error")])
        self.assertEqual(texts(reserve_fund="0"), ["expected 198, found 0"])
        self.assertEqual(found(gfip="yes", reserve_fund="0"), [])
        self.assertEqual(texts(gfip="yes", reserve_fund="198"), ["expected 0, found 198"])

    def test_hfiaa_and_probation(self) -> None:
        for occ in ("single_family", "manufactured_residential", "residential_unit", "two_to_four"):
            self.assertEqual((expected_hfiaa(occ, True), expected_hfiaa(occ, False)), (25, 250))
        for occ in ("other_residential", "condo_building", "non_residential", "non_residential_manufactured", "non_residential_unit"):
            self.assertEqual((expected_hfiaa(occ, True), expected_hfiaa(occ, False)), (250, 250))
        self.assertEqual(texts(hfiaa="250"), ["expected 25, found 250"])
        self.assertEqual(found(primary_residence="no", hfiaa="250"), [])
        self.assertEqual(texts(primary_residence="no"), ["expected 250, found 25"])
        self.assertEqual(found(occupancy="other_residential", hfiaa="250"), [])
        self.assertEqual(found(probation="yes", probation_surcharge="50"), [])
        self.assertEqual(texts(probation="yes"), ["expected 50, found 0"])
        self.assertEqual(texts(probation_surcharge="50"), ["expected 0, found 50"])

    def test_federal_policy_fee_tiers(self) -> None:
        for units, fee in ((1, 47), (7, 329), (20, 940), (21, 960), (40, 1340), (41, 1350), (100, 1940), (101, 1942), (130, 2000)):
            with self.subTest(units=units):
                self.assertEqual(condo_fee(units), fee)
                self.assertEqual(expected_fpf("condo_building", units), fee)
        self.assertEqual(expected_fpf("single_family", 50), 47)
        self.assertEqual(expected_fpf("non_residential", 1), 47)
        condo = dict(occupancy="condo_building", total_units="7", fpf="329", hfiaa="250", primary_residence="no")
        self.assertEqual(found(**condo), [])
        self.assertEqual(texts(**dict(condo, fpf="47")), ["expected 329, found 47"])
        self.assertEqual(texts(fpf="940", total_units="20"), ["expected 47, found 940"])

    def test_input_errors_exit_two(self) -> None:
        cases = [
            (csv_bytes([BASE], tuple(c for c in COLUMNS if c != "fpf")), "missing column fpf"),
            ((",".join(COLUMNS[:-1]) + ",bogus" + chr(10) + ",".join(BASE[c] for c in COLUMNS) + chr(10)).encode("utf-8"), "header column 20 is not a known column name"),
            ((",".join(COLUMNS[:-1]) + ",policy_id" + chr(10)).encode("utf-8"), "header column 20 repeats an earlier column"),
            (csv_bytes([dict(BASE, building_premium="12.5")]), "row 1, column building_premium: must be a whole number"),
            (csv_bytes([BASE, dict(BASE, policy_id="T-2", fpf="-1")]), "row 2, column fpf: must be a whole number"),
            (csv_bytes([dict(BASE, total_payment="")]), "row 1, column total_payment: must be a whole number"),
            (csv_bytes([dict(BASE, total_payment="1000000000")]), "row 1, column total_payment: must be a whole number"),
            (csv_bytes([dict(BASE, occupancy="houseboat")]), "row 1, column occupancy: not a known occupancy"),
            (csv_bytes([dict(BASE, gfip="maybe")]), "row 1, column gfip: must be yes or no"),
            (csv_bytes([dict(BASE, policy_id="")]), "row 1, column policy_id: must be 1 to 32 letters, digits, - or _"),
            (csv_bytes([dict(BASE, policy_id="a b")]), "row 1, column policy_id: must be 1 to 32 letters, digits, - or _"),
            (csv_bytes([BASE, BASE]), "row 2, column policy_id: repeats an earlier row"),
            (csv_bytes([dict(BASE, occupancy="condo_building", total_units="0")]), "row 1, column total_units: must be at least 1 for a condo_building"),
            ((",".join(COLUMNS) + chr(10) + "A,B" + chr(10)).encode("utf-8"), "row 1: expected 20 fields, found 2"),
            ((",".join(COLUMNS) + chr(10)).encode("utf-8"), "the file has no data rows"),
            (b"", "the file is empty"),
            (bytes([255, 254, 65]), "the file is not UTF-8"),
            (b"x" * 1000001, "the file is larger than 1,000,000 bytes"),
        ]
        for data, message in cases:
            with self.subTest(message=message):
                self.assertTrue(input_error(data).startswith(message), input_error(data))
        code, out, err = run([sample("bad_amount.csv")])
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "error: " + sample("bad_amount.csv") + ": row 1, column building_premium: must be a whole number of 0 to 999999999 written in digits only" + chr(10))
        code, out, err = run([sample("bad_column.csv")])
        self.assertEqual((code, out, err), (2, "", "error: " + sample("bad_column.csv") + ": header column 12 is not a known column name" + chr(10)))
        self.assertEqual(run([os.path.join(ROOT, "samples", "missing.csv")])[:2], [2, ""])

    def test_problem_sample_and_usage(self) -> None:
        code, out, err = run([sample("problems.csv")])
        self.assertEqual((code, err), (1, ""))
        lines = out.split(chr(10))
        self.assertEqual(lines[0], "policy A-001: full_risk_premium: expected 1549, found 1554")
        self.assertIn("policy A-005: fpf: expected 329, found 47", lines)
        self.assertIn("policy A-004: reserve_fund: expected 651, found 0", lines)
        self.assertEqual(lines[-3], "problems: 16 errors, 0 warnings")
        self.assertEqual(lines[-2], NOTE)
        self.assertTrue(all(32 <= ord(ch) < 127 for ch in out.replace(chr(10), "")))
        for args in ([], ["a", "b"], [""], ["--bogus"]):
            with self.subTest(args=args):
                self.assertEqual(run(args), [2, "", "error: expected POLICIES_CSV" + chr(10)])
