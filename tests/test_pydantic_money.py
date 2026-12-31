from __future__ import annotations

from decimal import Decimal
import pytest
from pydantic import BaseModel

from pydantic_money import (
    CurrencyMismatchError,
    Money,
    UnknownCurrencyError,
    register_currency,
)


class InvoiceModel(BaseModel):
    id: str
    total: Money


def test_iso4217_2026_currencies_minor_units_and_float_rejection() -> None:
    # Rejects binary float trap directly
    with pytest.raises(TypeError, match="float"):
        Money(19.99, "USD")  # type: ignore[arg-type]

    # 2025/2026 XCG Caribbean Guilder (fixes py-moneyed#195) & ZWG
    xcg = Money("125.50", "XCG")
    assert xcg.currency.numeric == "532"
    assert xcg.minor_units == 12550

    # 0-decimal JPY & 3-decimal KWD
    jpy = Money.from_minor_units(5400, "JPY")
    assert str(jpy) == "JPY 5400"
    kwd = Money("12.345", "KWD")
    assert kwd.minor_units == 12345

    with pytest.raises(CurrencyMismatchError):
        _ = xcg + kwd

    with pytest.raises(UnknownCurrencyError):
        Money("10", "NOTACURRENCY")

    register_currency("USDC", decimals=6)
    usdc = Money.from_minor_units(1_500_000, "USDC")
    assert usdc.format() == "USDC 1.500000"


def test_foemmels_conundrum_lossless_allocation() -> None:
    pot = Money("10.00", "USD")
    parts = pot.allocate([1, 1, 1])
    assert [p.format() for p in parts] == ["USD 3.34", "USD 3.33", "USD 3.33"]
    assert sum((p.amount for p in parts), Decimal(0)) == Decimal("10.00")

    neg_pot = Money("-0.05", "USD")
    neg_parts = neg_pot.allocate([3, 7])
    assert [p.minor_units for p in neg_parts] == [-2, -3]


def test_pydantic_v2_validation_serialization_and_json_schema() -> None:
    inv1 = InvoiceModel.model_validate({"id": "inv-1", "total": {"amount": "49.90", "currency": "eur"}})
    assert inv1.total == Money("49.90", "EUR")
    assert inv1.model_dump() == {"id": "inv-1", "total": {"amount": "49.90", "currency": "EUR"}}

    inv2 = InvoiceModel.model_validate({"id": "inv-2", "total": "USD 1200.05"})
    assert inv2.total.minor_units == 120005

    schema = InvoiceModel.model_json_schema()
    # Verify OpenAPI JSON Schema includes strict amount + currency properties
    schema_str = str(schema)
    assert "ISO-4217" in schema_str
    assert "additionalProperties" in schema_str


def test_sum_division_exact_huge_allocation_and_symbol_formatting() -> None:
    items = [Money("10.25", "USD"), Money("20.75", "USD"), Money("5.00", "USD")]
    total = sum(items)
    assert total == Money("36.00", "USD")
    assert (total / 3) == Money("12.00", "USD")
    assert total / Money("18.00", "USD") == Decimal("2")
    assert Money("1234.5", "USD").format_symbol() == "$1,234.50"
    assert Money("-1234.5", "EUR").format_symbol(thousands_sep=".", decimal_sep=",") == "-€1.234,50"

    # Huge repeating-ratio allocation invariant (previously vulnerable to Decimal context precision)
    huge = Money("999999999999999999999999.99", "USD")
    parts = huge.allocate([1, 1, 1, 1, 1, 1, 1])
    assert sum(parts) == huge
