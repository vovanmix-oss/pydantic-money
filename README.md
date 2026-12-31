# pydantic-money

Zero-runtime-dependency immutable **ISO-4217 `Decimal` & minor-unit `Money` engine** with lossless **Largest-Remainder (Foemmel's Conundrum) penny allocation** and automatic **Pydantic v2 `__get_pydantic_core_schema__` + OpenAPI JSON Schema** hooks — replacing unmaintained `py-moneyed` (2022) and `py-money` (2020).

## Highlights

- **Up-to-Date 2026 ISO-4217 Table**: Includes `XCG` (Caribbean Guilder, numeric `532`, fixes [`py-moneyed#195`](https://github.com/py-moneyed/py-moneyed/issues/195)), `ZWG` (Zimbabwe Gold, `924`), `SLE` (`925`), 0-decimal (`JPY`, `KRW`, `VND`, `CLP`, `ISK`), 2-decimal (`USD`, `EUR`, `GBP`, ...), 3-decimal (`KWD`, `BHD`, `OMR`, `JOD`, `TND`, `LYD`, `IQD`), and 4-decimal (`CLF`, `UYW`) currencies, plus `register_currency()` for custom assets (`USDC`, `BTC`).
- **Rejects Binary Float Traps & Penny Drift**: Rejects raw `float` arguments unless `Money.from_float()` is called explicitly, supports exact `Money.from_minor_units(1999, "USD")`, and guarantees `sum(m.allocate([1, 1, 1])) == m` to the exact minor unit.
- **Native Pydantic v2 Support (Zero Hard Dependency)**: Works out-of-the-box as a Pydantic `BaseModel` field type (`Money`), accepting `Money` instances, `{"amount": "19.99", "currency": "USD"}` objects, or `"USD 19.99"` strings and generating strict OpenAPI JSON Schemas.

## License

MIT
