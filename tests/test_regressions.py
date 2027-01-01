from decimal import Decimal
import pytest
from pydantic_money import Money


def test_from_float_rejects_bool_and_non_finite() -> None:
    with pytest.raises(TypeError):
        Money.from_float(True, "USD")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="finite"):
        Money.from_float(float("nan"), "USD")
    with pytest.raises(ValueError, match="finite"):
        Money.from_float(float("inf"), "USD")


def test_mul_and_truediv_reject_bool_nan_inf_and_bad_str() -> None:
    m = Money("0.00", "USD")
    with pytest.raises(TypeError):
        _ = m * True  # type: ignore[operator]
    with pytest.raises(TypeError):
        _ = m / True  # type: ignore[operator]
    with pytest.raises(ValueError, match="finite"):
        _ = m * Decimal("Infinity")
    with pytest.raises(ValueError, match="finite"):
        _ = m * Decimal("NaN")
    with pytest.raises(ValueError, match="Invalid"):
        _ = m * "not-a-number"
    with pytest.raises(ValueError, match="finite"):
        _ = Money("10.00", "USD") / Decimal("NaN")


def test_convert_to_rejects_bool_and_nan() -> None:
    m = Money("10.00", "USD")
    with pytest.raises(TypeError):
        m.convert_to("EUR", True)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="finite"):
        m.convert_to("EUR", Decimal("NaN"))
    with pytest.raises(ValueError, match="finite"):
        m.convert_to("EUR", Decimal("Infinity"))


def test_allocate_rejects_bool_float_and_nan() -> None:
    m = Money("10.00", "USD")
    with pytest.raises(TypeError):
        m.allocate([True, 1])  # type: ignore[list-item]
    with pytest.raises(TypeError):
        m.allocate([0.5, 0.5])  # type: ignore[list-item]
    with pytest.raises(ValueError, match="finite"):
        m.allocate([Decimal("NaN"), Decimal("1")])
