# Bar-Close Backtest & Lookahead Bias Audit

Deterministic reference verifier comparing intrabar/future-bar lookahead contamination against confirmed bar-close execution, round-trip fee/slippage deduction, and daily drawdown circuit-breaker rules.

```bash
python verify_backtest.py --test
python verify_backtest.py --ledger
```
