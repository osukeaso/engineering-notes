"""An offline, two-county worked example. Run with --test or --demo."""
import argparse
import csv
import hashlib
import io
import json
import re
import sys
import unittest
from pathlib import Path

HEADER = "payment_id,mail_zip,municipal_code,county_fips,project,usd"
# Extracted from the two Census TIGERweb ACS26 tables linked in article.md.
COUNTIES = {"01001": "Autauga County, AL", "12001": "Alachua County, FL"}
SAMPLE = (HEADER + """
P01,02108,0042,01001,"Roof, east",100.10
P02,02108,0042,01001,Windows,200.20
P03,07030,0091,12001,Doors,50.29
""").encode()
LIMIT = 8 * 1024 * 1024


def require(ok, record, field):
    if not ok:
        raise ValueError(f"record {record}: check {field}")


def check(raw, encoding="utf-8-sig"):
    if len(raw) > LIMIT:
        raise ValueError("input exceeds 8 MiB")
    if encoding not in ("utf-8-sig", "cp932"):
        raise ValueError("unsupported encoding")
    text = raw.decode(encoding, errors="strict")
    rows = csv.reader(io.StringIO(text, newline=""), strict=True)
    require(next(rows, None) == HEADER.split(","), 1, "header")
    payments = {}
    by_county = {}
    for n, row in enumerate(rows, 2):
        require(len(row) == 6, n, "column count")
        key, postal, town, county, project, amount = row
        require(re.fullmatch(r"P[0-9]{2,10}", key), n, "payment_id")
        require(key not in payments, n, "duplicate payment_id")
        require(re.fullmatch(r"[0-9]{5}", postal), n, "mail_zip")
        require(re.fullmatch(r"[0-9]{4}", town), n, "municipal_code")
        require(re.fullmatch(r"[0-9]{5}", county), n, "county_fips")
        require(county in COUNTIES, n, "county lookup")
        require(project.strip() and project.isprintable() and
                len(project) <= 200 and "�" not in project, n, "project")
        require(re.fullmatch(r"(0|[1-9][0-9]{0,9}).[0-9]{2}", amount), n, "usd")
        dollars, cents = amount.split(".")
        value = int(dollars) * 100 + int(cents)
        payments[key] = (postal, town, county, project, value)
        by_county[county] = by_county.get(county, 0) + value
    if not payments:
        raise ValueError("no payments")
    total = sum(p[-1] for p in payments.values())
    if total != sum(by_county.values()):
        raise ValueError("county totals do not reconcile")
    return {"sha256": hashlib.sha256(raw).hexdigest(), "encoding": encoding,
            "payments": len(payments), "total_cents": total,
            "county_cents": by_county}, payments


class Checks(unittest.TestCase):
    def test_join(self):
        report, rows = check(SAMPLE)
        self.assertEqual(rows["P01"], ("02108", "0042", "01001", "Roof, east", 10010))
        self.assertEqual(report["county_cents"], {"01001": 30030, "12001": 5029})
        self.assertEqual(report["total_cents"], 35059)
        self.assertEqual(report["payments"], 3)
        self.assertEqual(check(b"\xef\xbb\xbf" + SAMPLE)[1], rows)

    def test_encoding(self):
        raw = SAMPLE.replace(b"Doors", "入口".encode("cp932"))
        with self.assertRaises(UnicodeDecodeError):
            check(raw)
        self.assertEqual(check(raw, "cp932")[1]["P03"][3], "入口")

    def test_amounts(self):
        for bad in (b"", b"0.001", b"1e2", b"NaN", b"-3.00", b"1.0", b"+1.00",
                    b" 1.00", b"00.10", b"10000000000.00", b'"1,000.00"'):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "record 4: check usd"):
                check(SAMPLE.replace(b"50.29", bad))
        self.assertEqual(check(SAMPLE.replace(b"50.29", b"0.29"))[0]["total_cents"], 30059)

    def test_damage(self):
        for old, new in [(b"07030", b"7030"), (b"0091", b"91"), (b"01001", b"1001"),
                         (b"12001", b"99999"), (b"P03", b"P01"), (b"usd", b"USD"),
                         (b"Doors", b"One,Two"), (b"Doors", b'"Open'),
                         (b"Doors", "\ufffd".encode())]:
            with self.subTest(old=old), self.assertRaises((ValueError, csv.Error)):
                check(SAMPLE.replace(old, new))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path)
    parser.add_argument("--encoding", choices=["utf-8-sig", "cp932"], default="utf-8-sig")
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    if sum([bool(args.path), args.demo, args.test]) != 1:
        parser.error("choose a file, --demo or --test")
    if args.test:
        unittest.main(argv=[sys.argv[0]])
    try:
        raw = SAMPLE
        if args.path:
            with args.path.open("rb") as source:
                raw = source.read(LIMIT + 1)
        report, rows = check(raw, args.encoding)
        if args.demo:
            report["simulated_lossy_join_cents"] = sum(
                p[-1] for p in rows.values() if str(int(p[2])) in COUNTIES)
        print(json.dumps(report, indent=2, sort_keys=True))
    except UnicodeDecodeError as exc:
        parser.exit(1, f"check encoding near byte offset {exc.start}\n")
    except (ValueError, csv.Error) as exc:
        parser.exit(1, f"{exc}\n")
    except OSError:
        parser.exit(1, "file access or output error\n")


if __name__ == "__main__":
    main()
