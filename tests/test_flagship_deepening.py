from __future__ import annotations

from decimal import Decimal
import json

import pytest
from hypothesis import given, settings, strategies as st
from pydantic import BaseModel

from pydantic_money import Money, MoneyBag, run_cli


class _BagModel(BaseModel):
    bag: MoneyBag


def test_money_bag_construction_algebra_pydantic_and_settlement() -> None:
    empty = MoneyBag()
    assert len(empty) == 0
    assert bool(empty) is False
    assert repr(empty) == "MoneyBag()"
    assert str(empty) == "0"
    assert empty.currencies() == []
    assert empty["USD"] == Money("0", "USD")
    assert ("USD" in empty) is False
    assert (123 in empty) is False
    assert ("INVALID_CODE_XYZ" in empty) is False

    with pytest.raises(AttributeError):
        empty.foo = 1  # type: ignore[attr-defined]

    b1 = MoneyBag(["USD 100.00", {"amount": "80.00", "currency": "EUR"}, Money("-25.50", "USD"), Money("0", "JPY")])
    assert len(b1) == 2
    assert bool(b1) is True
    assert b1.currencies() == ["EUR", "USD"]
    assert "EUR" in b1
    assert b1["USD"] == Money("74.50", "USD")
    assert b1.to_dict() == {"EUR": "80.00", "USD": "74.50"}
    assert len(b1.to_list()) == 2
    assert hash(b1) == hash(MoneyBag(b1))
    assert (b1 == "not-a-bag") is False
    assert "EUR 80.00" in repr(b1)

    # Bidirectional Money + MoneyBag and Money - MoneyBag
    b2 = Money("10.50", "USD") + b1
    assert b2["USD"] == Money("85.00", "USD")
    b3 = Money("100.00", "USD") - b1
    assert b3["USD"] == Money("25.50", "USD")
    assert b3["EUR"] == Money("-80.00", "EUR")
    assert (b1 + 0) == b1
    assert sum([b1, MoneyBag("GBP 20.00")], MoneyBag())["GBP"] == Money("20.00", "GBP")
    assert (2 * b1)["EUR"] == Money("160.00", "EUR")
    assert (b1 - Money("80.00", "EUR")).currencies() == ["USD"]
    assert (b1 - b1) == MoneyBag()
    assert b1.quantize_all() == b1

    # String, mapping, Money, and Pydantic v2 BaseModel round-trip + OpenAPI schema
    assert MoneyBag.parse("USD 10.00, EUR 5.00") == MoneyBag({"USD": "10.00", "EUR": Money("5.00", "EUR")})
    assert MoneyBag.parse({"amount": "12.00", "currency": "USD"}) == MoneyBag(Money("12.00", "USD"))
    m = _BagModel.model_validate({"bag": {"USD": "74.50", "EUR": "80.00"}})
    assert m.bag == b1
    assert m.model_dump() == {"bag": {"EUR": "80.00", "USD": "74.50"}}
    schema = _BagModel.model_json_schema()
    assert "MoneyBag" in json.dumps(schema)

    # Exact multi-currency settlement (unrounded intermediate vs per-leg rounded)
    bag_fx = MoneyBag([Money("1", "EUR"), Money("1", "GBP")])
    # 1 * 1.004 + 1 * 1.004 = 2.008 -> rounds once to 2.01; if rounded each leg -> 1.00 + 1.00 = 2.00
    assert bag_fx.convert_all("USD", {"EUR": "1.004", "GBP": "1.004"}, round_each=False) == Money("2.01", "USD")
    assert bag_fx.convert_all("USD", {"EUR": "1.004", "GBP": "1.004"}, round_each=True) == Money("2.00", "USD")
    assert b1.convert_all("USD", {"EUR": "1.085"}) == Money("161.30", "USD")

    # Error guards
    with pytest.raises(ValueError, match="does not match"):
        MoneyBag({"USD": Money("10", "EUR")})
    with pytest.raises(ValueError, match="Empty segment"):
        MoneyBag("USD 10, ")
    with pytest.raises(TypeError):
        MoneyBag([123])  # type: ignore[list-item]
    with pytest.raises(TypeError):
        MoneyBag(123)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        MoneyBag.parse(123)
    with pytest.raises(TypeError, match="float or bool"):
        b1.convert_all("USD", {"EUR": 1.085})  # type: ignore[dict-item]
    with pytest.raises(ValueError, match="Invalid FX rate"):
        b1.convert_all("USD", {"EUR": "bad"})
    with pytest.raises(ValueError, match="finite and > 0"):
        b1.convert_all("USD", {"EUR": "-1"})
    with pytest.raises(KeyError, match="EUR"):
        b1.convert_all("USD", {})


@settings(max_examples=80, deadline=None)
@given(
    entries_a=st.lists(
        st.tuples(st.sampled_from(["USD", "EUR", "JPY", "KWD"]), st.integers(-50_000, 50_000)),
        max_size=8,
    ),
    entries_b=st.lists(
        st.tuples(st.sampled_from(["USD", "EUR", "JPY", "KWD"]), st.integers(-50_000, 50_000)),
        max_size=8,
    ),
)
def test_hypothesis_money_bag_abelian_group_laws(
    entries_a: list[tuple[str, int]], entries_b: list[tuple[str, int]]
) -> None:
    a = MoneyBag([Money.from_minor_units(v, c) for c, v in entries_a])
    b = MoneyBag([Money.from_minor_units(v, c) for c, v in entries_b])
    assert (a + b) == (b + a)
    assert ((a + b) - b) == a
    assert (a - a) == MoneyBag()


def test_cli_bag_subcommand(capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        run_cli(["bag", "USD 100.00", "EUR 80.00", "USD -25.50", "--settle", "USD", "--rate", "EUR=1.085", "--json"])
        == 0
    )
    out = json.loads(capsys.readouterr().out)
    assert out["balances"] == {"EUR": "80.00", "USD": "74.50"}
    assert out["settled"] == {"amount": "161.30", "currency": "USD"}

    assert run_cli(["bag", "USD 10.00", "EUR 5.00", "--settle", "USD", "--rate", "EUR=1.10"]) == 0
    assert "USD 15.50" in capsys.readouterr().out

    assert run_cli(["bag", "USD 10.00", "EUR 5.00", "--settle", "USD", "--rate", "BADPAIR", "--json"]) == 1
    capsys.readouterr()
