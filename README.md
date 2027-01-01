# pydantic-money

Zero-runtime-dependency immutable **ISO-4217 `Decimal` & minor-unit `Money` value object** for Python 3.10+ with lossless **Largest-Remainder (Foemmel's Conundrum) penny allocation** and native **Pydantic v2 validation + OpenAPI JSON Schema** hooks.

## Why `pydantic-money`?

- **Complete 2026 ISO-4217 Currency Table:** Includes `XCG` (Caribbean Guilder, numeric `532`, 2 decimals), `ZWG` (Zimbabwe Gold, `924`), `SLE` (`925`), 0-decimal (`JPY`, `KRW`, `VND`, `CLP`, `ISK`), 2-decimal (`USD`, `EUR`, `GBP`, `CAD`, `CHF`, ...), 3-decimal (`KWD`, `BHD`, `OMR`, `JOD`, `TND`, `LYD`, `IQD`), and 4-decimal (`CLF`, `UYW`) currencies, plus `register_currency()` for custom assets (`USDC`, `BTC`).
- **Strict Anti-Float & Anti-Bool Safety:** Rejects binary `float`, `bool`, `NaN`, and `Infinity` across construction, arithmetic (`*`, `/`), `convert_to()`, and `allocate()` so binary floating-point drift and `isinstance(True, int)` bugs never corrupt ledger totals.
- **Exact Minor-Unit Allocation (`allocate`):** Uses exact rational `Fraction` arithmetic + deterministic first-to-last largest-remainder tie-breaking so `sum(parts) == total` to the exact minor unit across arbitrary split ratios.
- **Zero-Import-Cost Pydantic v2 Protocol:** Implements `__get_pydantic_core_schema__` and `__get_pydantic_json_schema__` lazily—zero hard dependency on `pydantic` when used standalone, and first-class validation/OpenAPI schema generation inside Pydantic v2 and FastAPI models.

## Quickstart

```python
from decimal import Decimal
from pydantic import BaseModel
from pydantic_money import Money

# 1. Exact Decimal & minor-unit construction (raw float/bool rejected with TypeError)
subtotal = Money("100.00", "USD")
from_cents = Money.from_minor_units(1999, "USD")  # USD 19.99

# 2. Lossless Largest-Remainder penny allocation (Foemmel's Conundrum)
installments = subtotal.allocate([1, 1, 1])
# [Money('33.34', 'USD'), Money('33.33', 'USD'), Money('33.33', 'USD')]
assert sum(p.minor_units for p in installments) == subtotal.minor_units

# 3. Exact FX conversion across 0-, 2-, 3-, and 4-decimal ISO-4217 currencies
in_jpy = subtotal.convert_to("JPY", Decimal("154.35"))  # Money('15435', 'JPY')
in_kwd = subtotal.convert_to("KWD", "0.3075")           # Money('30.750', 'KWD')

# 4. Native Pydantic v2 / FastAPI integration
class OrderPayment(BaseModel):
    order_id: str
    total: Money

payment = OrderPayment.model_validate({"order_id": "ORD-42", "total": "XCG 250.50"})
print(payment.model_dump())
# {'order_id': 'ORD-42', 'total': {'amount': '250.50', 'currency': 'XCG'}}
```

## License

MIT
