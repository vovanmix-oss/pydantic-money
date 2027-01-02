# pydantic-money

Zero-runtime-dependency Python 3.10+ **ISO-4217 exact `Decimal` & minor-unit `Money` value type**, **immutable multi-currency `MoneyBag` ledger accumulator**, **Largest-Remainder (Foemmel's Conundrum) penny-conserving allocator**, **lazy zero-import-cost Pydantic v2 & OpenAPI JSON Schema hooks**, and **`--json` CLI**.

## Why `pydantic-money`?

- **Closes the `pydantic-extra-types` Gap:** `pydantic-extra-types` validates ISO-4217 currency *code strings* only—not an immutable `Decimal` monetary value object or multi-currency ledger—while legacy `py-moneyed` lacks native Pydantic v2 / OpenAPI 3.1 hooks.
- **Zero Float/Bool Precision Bugs:** Passing binary `float` or `bool` to `Money()`, arithmetic, allocation, or FX conversion raises `TypeError` immediately (explicit `Money.from_float()` and `Money.from_minor_units()` are provided).
- **Multi-Currency `MoneyBag` Ledger Without Premature FX Rounding:** Accumulate heterogeneous currencies (`Money("100.00", "USD") + MoneyBag(["EUR 80.00", "JPY 12500"])`) with exact abelian-group arithmetic, serialize natively in Pydantic v2 models, and flatten once at settlement via `bag.convert_all("USD", {"EUR": "1.085", "JPY": "0.0067"})`.
- **Exact Foemmel Penny Conservation:** `Money("100.00", "USD").allocate([1, 1, 1])` uses exact `Fraction` remainders so allocated slices always sum to the exact minor unit (`USD 33.34`, `USD 33.33`, `USD 33.33`).

## Quick Start

```python
from pydantic import BaseModel
from pydantic_money import Money, MoneyBag

class InvoiceLedger(BaseModel):
    total: Money
    multi_currency_balance: MoneyBag

ledger = InvoiceLedger(
    total="USD 100.00",
    multi_currency_balance=["USD 100.00", "EUR 80.00", "USD -25.50"],
)
assert ledger.total.allocate([1, 1, 1])[0] == Money("33.34", "USD")
settled = ledger.multi_currency_balance.convert_all("USD", {"EUR": "1.0850"})
assert settled == Money("161.30", "USD")
```

```bash
pydantic-money allocate "USD 100.00" 1 1 1 --json
pydantic-money bag "USD 100.00" "EUR 80.00" "USD -25.50" --settle USD --rate EUR=1.085 --json
```

## License

MIT
