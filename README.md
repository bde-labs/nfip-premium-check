# nfip-premium-check

Check flood insurance premium arithmetic in synthetic declarations.

[![Checks](https://github.com/bde-labs/nfip-premium-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/nfip-premium-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![License MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

Run these commands from a checkout containing `samples/clean.csv`:

```sh
uvx --from git+https://github.com/bde-labs/nfip-premium-check nfip-premium-check samples/clean.csv
pipx install git+https://github.com/bde-labs/nfip-premium-check
nfip-premium-check samples/clean.csv
python3 -B -m nfip_premium_check samples/clean.csv
```

Example result:

```text
no premium-line problems
```

## Contributing

Report problems in [issues](https://github.com/bde-labs/nfip-premium-check/issues). Discuss ideas in [discussions](https://github.com/bde-labs/nfip-premium-check/discussions).

This is an offline checker for a spreadsheet of made-up NFIP (National Flood Insurance Program) declarations-page breakdowns, one row per policy. It checks the arithmetic that comes after the full-risk premium: the totals, the ICC (Increased Cost of Compliance) premium, the 18 percent Reserve Fund Assessment, the HFIAA surcharge, the Federal Policy Fee (including the condominium per-unit tiers) and the probation surcharge. It does NOT compute a premium, because there are no public rate tables for that. The amounts and rules are the ones printed in FEMA's October 2025 NFIP Flood Insurance Manual (and repeated on FloodSmart's Premium Costs page); they change by edition, so check the edition in force. The sample rows are invented: no real policyholder, address, policy number, insurer or lender. The manual's own sample declarations pages are not used, because they do not obey its ICC rule.

## Use

    python3 -B -m nfip_premium_check POLICIES_CSV
    bash check

The CSV has a header row with exactly these 20 columns in any order: `policy_id`, `occupancy`, `primary_residence`, `gfip`, `icc_eligible`, `total_units`, `probation`, `building_premium`, `contents_premium`, `icc_premium`, `mitigation_discount`, `crs_discount`, `full_risk_premium`, `cap_discount`, `discounted_premium`, `reserve_fund`, `hfiaa`, `fpf`, `probation_surcharge`, `total_payment`. Amounts and `total_units` are whole numbers written in digits only (0 to 999999999); discounts are entered as positive numbers. `occupancy` is one of `single_family`, `manufactured_residential`, `residential_unit`, `two_to_four`, `other_residential`, `condo_building`, `non_residential`, `non_residential_manufactured`, `non_residential_unit`. `primary_residence`, `gfip`, `icc_eligible` and `probation` are `yes` or `no`. `policy_id` is 1 to 32 letters, digits, - or _ and appears once.

Output is one line per problem, such as `policy P-003: fpf: expected 329, found 47`, then `problems: E errors, W warnings` (or `no premium-line problems` when there is nothing to report) and a fixed note line. Exit 0 when there is no error (a warning alone does not change it), 1 when there is at least one error, 2 for a usage problem or an input problem. An input problem (an unreadable file, a file over 1,000,000 bytes or not UTF-8, a missing, unknown or repeated column, a row with the wrong number of fields, a repeated policy_id, an amount that is not a whole number, an unknown occupancy, a yes or no field with another value) prints one line to stderr, `error: <file>: row N, column NAME: reason`, and nothing to stdout. Rows are counted from 1 after the header. The message never repeats text from the file.

## Rules

- Sum lines: `full_risk_premium` = `building_premium` + `contents_premium` + `icc_premium` - `mitigation_discount` - `crs_discount`; `discounted_premium` = `full_risk_premium` - `cap_discount`; `total_payment` = `discounted_premium` + `reserve_fund` + `hfiaa` + `fpf` + `probation_surcharge`. Each line is checked from the numbers stated in the row, in whole dollars, with an exact match.
- ICC: an error when `icc_premium` is above 75, or is not 0 when `icc_eligible` is `no`. When the row is eligible and has no ICC error, a warning `icc-rule` (it never changes the exit code) when `icc_premium` is more than 1 dollar away from the smaller of 75 and 1.9 percent of (`building_premium` + `contents_premium` - `mitigation_discount` - `crs_discount`), never below 0. The manual is unclear about whether discounts come off first, which is why this is only a warning.
- Reserve fund: 0 when `gfip` is `yes`; otherwise within 1 dollar of 18 percent of `discounted_premium` (the message shows the half-up rounded figure; the manual states no rounding rule).
- HFIAA: 25 when `primary_residence` is `yes` and the occupancy is `single_family`, `manufactured_residential`, `residential_unit` or `two_to_four`, otherwise 250.
- Federal Policy Fee: 47 for every occupancy except `condo_building`, where it is 47 per unit for units 1 to 20, 20 per unit for units 21 to 40, 10 per unit for units 41 to 100 and 2 per unit above 100 (7 units = 329, 20 = 940, 40 = 1340, 100 = 1940, 130 = 2000). A `condo_building` needs `total_units` of at least 1; the column is ignored for other occupancies.
- Probation surcharge: 50 when `probation` is `yes`, otherwise 0.

## Open facts and the choices made here

The Reserve Fund rounding rule is not stated in the manual, so a 1 dollar tolerance is used. Whether the 75 dollar ICC cap applies the same way to condominium buildings is not known (the manual's endorsement sample shows a larger figure), so the cap is applied to every row. Loss and expense constants are not in the manual and are not checked. Out of scope: computing the full-risk premium, CRS percentages, the annual increase cap and cap discount, coverage limits and deductibles, provisional rating, endorsements and refunds, reading PDFs and any flood zone lookup.
