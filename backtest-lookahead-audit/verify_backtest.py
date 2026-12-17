"""Synthetic audit. Python 3.9+, no files, clock, market feed or dependencies.
python verify_backtest.py [--test | --json | --ledger]
All money in whole yen. Bars are half-open; the close event precedes
the next open, even when both timestamps have the same minute label.
"""
import json
import sys
import unittest

BASE, QTY = 1000000, 100


def market():
    seed, price, out = 17, 3200, []

    def draw(n):
        nonlocal seed
        seed = seed * 16807 % 2147483647
        return seed % n

    for day in range(6):
        for k in range(12):
            op = price + draw(7) - 3
            price = op + draw(61) - 30
            out.append([op, max(op, price) + draw(12), min(op, price) - draw(12),
                        price, 1000 + draw(8000)])
    return out


def sign(bar):
    return 1 if bar[3] >= bar[0] else -1


def audit(bars, hl=False, future=False, fee=50, slip=1, cap=5000):
    """The invalid variants cherry-pick the same candidate trades.
    Slip is a separate cash impact, not a fabricated print beyond the range.
    Marks: post-entry, immediately before settlement, post-exit. No intrabar path.
    """
    equity = peak = BASE
    dd = total = count = 0
    marks, rows, stops = [BASE], [], []
    for i, (op, hi, lo, close, _) in enumerate(bars):
        k = i % 12
        if k == 0:
            high = equity
            locked = False
        cost = fee + QTY * slip
        gross = paid = side = 0
        exit_price = None
        if k in (0, 11):
            state = "edge"
        elif locked:
            state = "blocked"
        elif hl and sign(bars[i-1]) * (hi + lo - 2 * op) <= 0:
            state = "hl"
        elif future and sign(bars[i-1]) * (bars[i+1][0] - op) <= 0:
            state = "next"
        else:
            side = sign(bars[i-1])
            count += 1
        entry_mark = equity - (cost if side else 0)
        if side:
            immediate = cap > 0 and high - entry_mark >= cap
            exit_price = op if immediate else close
            gross = side * QTY * (exit_price - op)
            paid = 2 * cost
            total += paid
            equity += gross - paid
            locked = cap > 0 and max(high, entry_mark + gross) - equity >= cap
            state = "entryStop" if immediate else "closeStop" if locked else "fill"
            if locked:
                stops.append(i)
        for mark in (entry_mark, entry_mark + gross, equity):
            marks.append(mark)
            peak, high = max(peak, mark), max(high, mark)
            dd = max(dd, peak - mark)
        rows.append([i, state, side, op if side else None, exit_price, gross, paid,
                     gross - paid, equity, high - equity])
    return dict(net=equity-BASE, dd=dd, cost=total, count=count,
                stops=stops, rows=rows, marks=marks)


def compare():
    data = market()
    return [data, audit(data, True, True, 0, 0, 0), audit(data)]


class Tests(unittest.TestCase):
    def test_ohlcv(self):
        self.assertEqual(market(), market())
        self.assertEqual(len(market()), 72)
        for o, h, l, c, v in market():
            self.assertTrue(0 < l <= min(o, c) <= max(o, c) <= h and v > 0)

    def test_selection(self):
        b = [[200, 206, 199, 205, 50] for _ in range(12)]
        b[1] = [200, 201, 188, 190, 60]
        b[2] = [195, 210, 190, 200, 70]
        self.assertEqual(audit(b, hl=True)["rows"][1][1], "hl")
        self.assertEqual(audit(b, future=True)["rows"][1][1], "next")
        self.assertEqual(audit(b)["rows"][1][2:8], [1, 200, 190, -1000, 300, -1300])
        self.assertEqual(audit(b)["rows"][2][5], -500)

    def test_reset_and_stop(self):
        b = [[200, 210, 190, 200, 10] for _ in range(24)]
        a = audit(b, cap=300)
        self.assertEqual(a["stops"], [1, 13])
        self.assertEqual(a["rows"][2][1], "blocked")
        self.assertEqual(a["dd"], 600)
        self.assertEqual(audit(b, cap=150)["rows"][1][1], "entryStop")
        self.assertEqual(audit(b, cap=0)["count"], 20)

    def test_equity(self):
        for a in compare()[1:]:
            self.assertEqual(a["net"], sum(r[7] for r in a["rows"]))
            m = a["marks"]
            self.assertEqual(a["dd"], max(max(m[:i+1])-x for i, x in enumerate(m)))
            self.assertTrue(all(r[2] == 0 for r in a["rows"] if r[0] % 12 in (0,11)))


if __name__ == "__main__":
    if "--test" in sys.argv:
        unittest.main(argv=sys.argv[:1], verbosity=2)
    elif "--json" in sys.argv:
        print(json.dumps(compare()))
    else:
        data, a, b = compare()
        for label, run in [("A / biased", a), ("B / confirmed", b)]:
            print(label, {k: run[k] for k in ("net", "dd", "cost", "count", "stops")})
            if "--ledger" in sys.argv:
                print("day open_time exit_time i status side entry exit gross cost net equity daily_dd")
                for row in run["rows"]:
                    i = row[0]
                    minute = 540 + i % 12 * 30
                    end = minute + (0 if row[1] == "entryStop" else 30)
                    print(i//12+1, "%02d:%02d" % divmod(minute, 60),
                          "%02d:%02d" % divmod(end, 60) if row[2] else "-", *row)
        print("B - A", {k: b[k]-a[k] for k in ("net", "dd", "cost", "count")})
