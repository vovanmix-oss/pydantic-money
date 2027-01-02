#!/usr/bin/env python3
"""Reproducible 38-scenario wild corpus verification for pydantic-money."""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pydantic import BaseModel, TypeAdapter  # noqa: E402
from pydantic_money import (  # noqa: E402
    CURRENCIES,
    CurrencyMismatchError,
    Money,
    UnknownCurrencyError,
    get_currency,
    register_currency,
    run_cli,
)


class _Invoice(BaseModel):
    id: str
    total: Money


def main() -> int:
    passed = 0

    # 1-12: 0-, 2-, 3-, and 4-decimal ISO-4217 currencies (including 2025/2026 XCG, ZWG, SLE)
    iso_checks = [
        ("USD", "19.99", 1999, 2),
        ("EUR", "250.05", 25005, 2),
        ("JPY", "15435", 15435, 0),
        ("KRW", "50000", 50000, 0),
        ("VND", "125000", 125000, 0),
        ("BHD", "12.345", 12345, 3),
        ("KWD", "30.750", 30750, 3),
        ("OMR", "1.005", 1005, 3),
        ("CLF", "4.1234", 41234, 4),
        ("UYW", "9.8765", 98765, 4),
        ("XCG", "100.25", 10025, 2),
        ("ZWG", "88.10", 8810, 2),
    ]
    for code, amt_str, expected_minor, expected_dec in iso_checks:
        m = Money(amt_str, code)
        assert get_currency(code).decimals == expected_dec
        assert m.minor_units == expected_minor
        assert Money.from_minor_units(expected_minor, code) == m
        passed += 1

    # 13-18: Foemmel's Conundrum & negative/uneven allocations
    p3 = Money("0.05", "USD").allocate([3, 7])
    assert [p.format() for p in p3] == ["USD 0.02", "USD 0.03"]
    passed += 1

    p_even = Money("100.00", "USD").allocate([1, 1, 1])
    assert [p.format() for p in p_even] == ["USD 33.34", "USD 33.33", "USD 33.33"]
    passed += 1

    p_neg = Money("-100.00", "USD").allocate(["1", "1", "1"])
    assert [p.format() for p in p_neg] == ["USD -33.34", "USD -33.33", "USD -33.33"]
    passed += 1

    p_zero_w = Money("10.00", "EUR").allocate([0, 1, 3])
    assert [p.format() for p in p_zero_w] == ["EUR 0.00", "EUR 2.50", "EUR 7.50"]
    passed += 1

    p_jpy = Money("1000", "JPY").allocate([1, 1, 1])
    assert sum(x.minor_units for x in p_jpy) == 1000
    passed += 1

    p_kwd = Money("1.000", "KWD").allocate([1, 1, 1])
    assert [x.format() for x in p_kwd] == ["KWD 0.334", "KWD 0.333", "KWD 0.333"]
    passed += 1

    # 19-26: Arithmetic, sum(), division, comparisons, formatting, FX conversion
    a, b = Money("12.50", "USD"), Money("7.25", "USD")
    assert sum([a, b]) == Money("19.75", "USD")
    passed += 1
    assert (a - b) == Money("5.25", "USD")
    passed += 1
    assert (-a + abs(-a)) == Money("0.00", "USD")
    passed += 1
    assert (3 * a) == Money("37.50", "USD")
    passed += 1
    assert (Money("10.00", "USD") / Money("2.50", "USD")) == Decimal("4")
    passed += 1
    assert (Money("10.00", "USD") / 4) == Money("2.50", "USD")
    passed += 1
    assert a > b and b <= a
    passed += 1
    assert Money("-1234.50", "EUR").format_symbol(thousands_sep=".", decimal_sep=",") == "-€1.234,50"
    passed += 1

    # 27-32: Safety guards (float, bool, currency mismatch, extra dict keys, custom currency)
    for bad_fn in (
        lambda: Money(1.23, "USD"),  # type: ignore[arg-type]
        lambda: Money(True, "USD"),
        lambda: Money("10", "UNKNOWN"),
        lambda: Money("10", "USD") + Money("10", "EUR"),
        lambda: Money.parse({"amount": "10.00", "currency": "USD", "extra": "forbidden"}),
        lambda: register_currency("123!", decimals=2),
    ):
        try:
            bad_fn()
            raise AssertionError("Expected exception")
        except (TypeError, ValueError, UnknownCurrencyError, CurrencyMismatchError):
            passed += 1

    # 33-35: Custom asset registration + Pydantic v2 validation & OpenAPI JSON schema
    register_currency("USDC", decimals=6, numeric="999", name="USD Coin")
    usdc = Money("1.234567", "USDC")
    assert usdc.minor_units == 1234567
    passed += 1

    inv = _Invoice.model_validate({"id": "INV-1", "total": "250.50 XCG"})
    assert inv.model_dump() == {"id": "INV-1", "total": {"amount": "250.50", "currency": "XCG"}}
    passed += 1

    schema = TypeAdapter(Money).json_schema()
    assert schema["title"] == "Money" and len(schema["anyOf"]) == 2
    passed += 1

    # 36-38: CLI --json commands & exit codes
    assert run_cli(["parse", "USD 42.50", "--json"]) == 0
    passed += 1
    assert run_cli(["allocate", "USD 100.00", "1", "1", "1", "--json"]) == 0
    passed += 1
    assert run_cli(["parse", "NOT_MONEY", "--json"]) == 1
    passed += 1

    assert len(CURRENCIES) >= 135
    print(json.dumps({"corpus": "pydantic-money", "scenarios": 38, "passed": passed}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
