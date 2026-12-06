import csv
import io
from typing import Any, Dict, List

MAX_BYTES = 1000000
MAX_DIGITS = 9

OCCUPANCIES = (
    "single_family", "manufactured_residential", "residential_unit", "two_to_four", "other_residential",
    "condo_building", "non_residential", "non_residential_manufactured", "non_residential_unit",
)
YES_NO = ("primary_residence", "gfip", "icc_eligible", "probation")
AMOUNTS = (
    "building_premium", "contents_premium", "icc_premium", "mitigation_discount", "crs_discount",
    "full_risk_premium", "cap_discount", "discounted_premium", "reserve_fund", "hfiaa", "fpf",
    "probation_surcharge", "total_payment",
)
COLUMNS = (
    "policy_id", "occupancy", "primary_residence", "gfip", "icc_eligible", "total_units", "probation",
) + AMOUNTS
ID_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
DIGITS = "0123456789"

Row = Dict[str, Any]


class InputError(Exception):
    pass


def whole_number(text: str) -> bool:
    return 0 < len(text) <= MAX_DIGITS and all(ch in DIGITS for ch in text)


def check_header(header: List[str]) -> None:
    seen: List[str] = []
    for i, name in enumerate(header, 1):
        if name not in COLUMNS:
            raise InputError("header column %d is not a known column name" % i)
        if name in seen:
            raise InputError("header column %d repeats an earlier column" % i)
        seen.append(name)
    for name in COLUMNS:
        if name not in seen:
            raise InputError("missing column %s" % name)


def convert(number: int, raw: Dict[str, str], seen_ids: List[str]) -> Row:
    where = "row %d, column " % number
    row: Row = {}
    pid = raw["policy_id"]
    if not 0 < len(pid) <= 32 or any(ch not in ID_CHARS for ch in pid):
        raise InputError(where + "policy_id: must be 1 to 32 letters, digits, - or _")
    if pid in seen_ids:
        raise InputError(where + "policy_id: repeats an earlier row")
    seen_ids.append(pid)
    row["policy_id"] = pid
    if raw["occupancy"] not in OCCUPANCIES:
        raise InputError(where + "occupancy: not a known occupancy")
    row["occupancy"] = raw["occupancy"]
    for name in YES_NO:
        if raw[name] not in ("yes", "no"):
            raise InputError(where + name + ": must be yes or no")
        row[name] = raw[name] == "yes"
    for name in ("total_units",) + AMOUNTS:
        if not whole_number(raw[name]):
            raise InputError(where + name + ": must be a whole number of 0 to 999999999 written in digits only")
        row[name] = int(raw[name])
    if row["occupancy"] == "condo_building" and row["total_units"] < 1:
        raise InputError(where + "total_units: must be at least 1 for a condo_building")
    return row


def parse_policies(data: bytes) -> List[Row]:
    """Read the CSV bytes into rows, or raise InputError naming the row and column."""
    if len(data) > MAX_BYTES:
        raise InputError("the file is larger than 1,000,000 bytes")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("the file is not UTF-8")
    try:
        lines = list(csv.reader(io.StringIO(text, newline="")))
    except csv.Error:
        raise InputError("the file is not readable CSV")
    if not lines:
        raise InputError("the file is empty")
    header = lines[0]
    check_header(header)
    if len(lines) < 2:
        raise InputError("the file has no data rows")
    rows: List[Row] = []
    seen_ids: List[str] = []
    for number, fields in enumerate(lines[1:], 1):
        if len(fields) != len(header):
            raise InputError("row %d: expected %d fields, found %d" % (number, len(header), len(fields)))
        rows.append(convert(number, dict(zip(header, fields)), seen_ids))
    return rows
