from __future__ import annotations

import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from pydantic_money import CurrencyMismatchError, Money, UnknownCurrencyError, register_currency, run_cli


def test_parse_rejects_extra_keys_and_register_currency_guards() -> None:
    with pytest.raises(ValueError, match="Unexpected extra fields"):
        Money.parse({"amount": "10.00", "currency": "USD", "sneaky": "1"})
    with pytest.raises(ValueError, match="requires 'amount' and 'currency'"):
        Money.parse({"amount": "10.00"})
    with pytest.raises(ValueError, match="Cannot parse"):
        Money.parse("garbage")
    assert Money.parse(Money("5.00", "USD")) == Money("5.00", "USD")

    with pytest.raises(TypeError, match="not bool"):
        register_currency("TESTA", decimals=True)
    with pytest.raises(ValueError, match="Invalid currency"):
        register_currency("12BAD", decimals=2)
    with pytest.raises(ValueError, match="Invalid currency"):
        register_currency("TESTB", decimals=2, numeric="abc")

    # Non-Money rich comparisons delegate via NotImplemented -> TypeError
    m = Money("10.00", "USD")
    with pytest.raises(TypeError):
        _ = m < "10.00"  # type: ignore[operator]
    with pytest.raises(TypeError):
        _ = m <= 10  # type: ignore[operator]
    with pytest.raises(TypeError):
        _ = m > None  # type: ignore[operator]
    with pytest.raises(TypeError):
        _ = m >= {}  # type: ignore[operator]
    with pytest.raises(CurrencyMismatchError):
        _ = m < Money("10.00", "EUR")


def test_cli_subcommands_and_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(["--json"]) == 2
    assert json.loads(capsys.readouterr().out)["exitCode"] == 2

    assert run_cli(["parse", "KWD 12.345", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["minorUnits"] == 12345

    assert run_cli(["allocate", "USD 10.00", "1", "1", "1", "--json"]) == 0
    alloc_out = json.loads(capsys.readouterr().out)
    assert alloc_out["minorUnitsSum"] == 1000

    assert run_cli(["convert", "USD 100.00", "JPY", "150.25", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["converted"]["amount"] == "15025"

    assert run_cli(["currency", "XCG", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["numeric"] == "532"

    assert run_cli(["currency", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["count"] >= 135

    assert run_cli(["currency", "NOPE", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["exitCode"] == 1

    # Non-JSON plain output paths
    assert run_cli(["parse", "EUR 9.99"]) == 0
    assert run_cli(["allocate", "EUR 9.99", "1", "2"]) == 0
    assert run_cli(["convert", "EUR 10.00", "USD", "1.10"]) == 0
    assert run_cli(["currency", "JPY"]) == 0
    assert run_cli(["currency"]) == 0
    capsys.readouterr()

    cp = subprocess.run(
        [sys.executable, "-m", "pydantic_money.cli", "parse", "USD 1.25", "--json"],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")},
    )
    assert cp.returncode == 0
    assert json.loads(cp.stdout)["minorUnits"] == 125


@settings(max_examples=150, deadline=None)
@given(
    minor=st.integers(min_value=-10_000_000, max_value=10_000_000),
    code=st.sampled_from(["USD", "EUR", "JPY", "KWD", "CLF", "XCG"]),
    weights=st.lists(st.integers(min_value=0, max_value=1000), min_size=1, max_size=12).filter(lambda ws: sum(ws) > 0),
)
def test_hypothesis_foemmel_allocation_penny_conservation(minor: int, code: str, weights: list[int]) -> None:
    m = Money.from_minor_units(minor, code)
    parts = m.allocate(weights)
    assert len(parts) == len(weights)
    assert sum(p.minor_units for p in parts) == minor
    assert sum(parts, Money.from_minor_units(0, code)) == m
    for p, w in zip(parts, weights):
        if w == 0:
            assert p.minor_units == 0
        elif minor >= 0:
            assert p.minor_units >= 0
        else:
            assert p.minor_units <= 0
    assert Money.parse(m.format()) == m
    assert Money.parse(m.to_dict()) == m
    with pytest.raises(UnknownCurrencyError):
        Money("1", "INVALIDCODE")


def test_money_arithmetic_and_constructor_guard_branches() -> None:
    with pytest.raises(TypeError):
        Money(True, "USD")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Invalid monetary"):
        Money("not-decimal", "USD")
    with pytest.raises(ValueError, match="finite"):
        Money("NaN", "USD")
    with pytest.raises(TypeError):
        Money.from_float("1.0", "USD")  # type: ignore[arg-type]
    assert Money.from_float(12.345, "USD").format() == "USD 12.34"
    with pytest.raises(TypeError):
        Money.from_minor_units(True, "USD")
    assert Money("10.00", "USD").currency_code == "USD"
    assert str(Money("10.00", "USD")) == "USD 10.00"
    assert -Money("10.00", "USD") == Money("-10.00", "USD")
    assert abs(Money("-10.00", "USD")) == Money("10.00", "USD")
    with pytest.raises(TypeError):
        _ = "bad" + Money("10.00", "USD")  # type: ignore[operator]
    with pytest.raises(ZeroDivisionError):
        _ = Money("10.00", "USD") / Money("0.00", "USD")
    with pytest.raises(ZeroDivisionError):
        _ = Money("10.00", "USD") / 0
    with pytest.raises(ValueError, match="Invalid divisor"):
        _ = Money("10.00", "USD") / "bad"
    with pytest.raises(ValueError, match="Invalid FX"):
        Money("10.00", "USD").convert_to("EUR", "bad")
    with pytest.raises(ValueError, match="cannot be empty"):
        Money("10.00", "USD").allocate([])
    with pytest.raises(ValueError, match="non-negative"):
        Money("10.00", "USD").allocate([-1, 2])
    with pytest.raises(ValueError, match="> 0"):
        Money("10.00", "USD").allocate([0, 0])
