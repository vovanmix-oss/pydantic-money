from __future__ import annotations

import re
from dataclasses import dataclass
import math
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from fractions import Fraction
from typing import TYPE_CHECKING, Any, Sequence, overload

if TYPE_CHECKING:
    from .bag import MoneyBag

from .currencies import Currency, get_currency


class CurrencyMismatchError(TypeError):
    pass


_STR_MONEY_A = re.compile(r"^([A-Za-z]{3,10})\s+([+-]?\d+(?:\.\d+)?)$")
_STR_MONEY_B = re.compile(r"^([+-]?\d+(?:\.\d+)?)\s+([A-Za-z]{3,10})$")


@dataclass(frozen=True, slots=True)
class Money:
    amount: Decimal
    currency: Currency

    def __init__(
        self,
        amount: Decimal | int | str,
        currency: str | Currency,
        *,
        round_to_currency: bool = False,
        rounding: str = ROUND_HALF_EVEN,
    ) -> None:
        if isinstance(amount, bool):
            raise TypeError("Passing bool to Money() is forbidden.")
        if isinstance(amount, float):
            raise TypeError(
                "Passing binary float directly to Money() is forbidden to prevent precision loss; "
                "pass a string/Decimal or call Money.from_float(value, currency)."
            )
        cur = get_currency(currency)
        try:
            dec = amount if isinstance(amount, Decimal) else Decimal(str(amount))
        except InvalidOperation as exc:
            raise ValueError(f"Invalid monetary amount {amount!r}") from exc
        if not dec.is_finite():
            raise ValueError("Monetary amount must be finite (no NaN/Infinity).")
        if round_to_currency:
            dec = dec.quantize(cur.quantum, rounding=rounding)
        object.__setattr__(self, "amount", dec)
        object.__setattr__(self, "currency", cur)

    @classmethod
    def from_float(cls, value: float, currency: str | Currency, *, rounding: str = ROUND_HALF_EVEN) -> Money:
        if isinstance(value, bool):
            raise TypeError("Boolean values cannot be converted to Money via from_float().")
        if not isinstance(value, (int, float)):
            raise TypeError(f"from_float() expects int or float, got {type(value).__name__}.")
        if not math.isfinite(float(value)):
            raise ValueError("Monetary amount must be finite.")
        cur = get_currency(currency)
        return cls(Decimal(str(value)).quantize(cur.quantum, rounding=rounding), cur)

    @classmethod
    def from_minor_units(cls, minor_units: int, currency: str | Currency) -> Money:
        if not isinstance(minor_units, int) or isinstance(minor_units, bool):
            raise TypeError("minor_units must be an integer.")
        cur = get_currency(currency)
        amt = (Decimal(minor_units) * cur.quantum).quantize(cur.quantum)
        return cls(amt, cur)

    @classmethod
    def parse(cls, raw: str | dict[str, Any] | Money) -> Money:
        if isinstance(raw, Money):
            return raw
        if isinstance(raw, dict):
            if "amount" not in raw or "currency" not in raw:
                raise ValueError("Money object requires 'amount' and 'currency' fields.")
            extra_keys = set(raw.keys()) - {"amount", "currency"}
            if extra_keys:
                raise ValueError(f"Unexpected extra fields in Money object: {sorted(extra_keys)}")
            return cls(raw["amount"], raw["currency"])
        if isinstance(raw, str):
            s = raw.strip()
            m1 = _STR_MONEY_A.match(s)
            if m1:
                return cls(m1.group(2), m1.group(1))
            m2 = _STR_MONEY_B.match(s)
            if m2:
                return cls(m2.group(1), m2.group(2))
        raise ValueError(f"Cannot parse Money from {raw!r}")

    @property
    def currency_code(self) -> str:
        return self.currency.code

    @property
    def minor_units(self) -> int:
        quantized = self.quantize()
        scaled = quantized.amount / self.currency.quantum
        return int(scaled.to_integral_value())

    def quantize(self, rounding: str = ROUND_HALF_EVEN) -> Money:
        return Money(self.amount.quantize(self.currency.quantum, rounding=rounding), self.currency)

    def to_dict(self) -> dict[str, str]:
        q = self.quantize()
        return {"amount": format(q.amount, f".{self.currency.decimals}f"), "currency": self.currency.code}

    def format(self) -> str:
        q = self.quantize()
        return f"{self.currency.code} {format(q.amount, f'.{self.currency.decimals}f')}"

    def format_symbol(self, *, thousands_sep: str = ",", decimal_sep: str = ".") -> str:
        symbols = {"USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥", "CAD": "CA$", "AUD": "A$", "CHF": "CHF "}
        q = self.quantize()
        sign = "-" if q.amount < 0 else ""
        raw = format(abs(q.amount), f",.{self.currency.decimals}f")
        if thousands_sep != "," or decimal_sep != ".":
            parts = raw.split(".")
            int_part = parts[0].replace(",", thousands_sep)
            raw = int_part if len(parts) == 1 else f"{int_part}{decimal_sep}{parts[1]}"
        sym = symbols.get(self.currency.code, f"{self.currency.code} ")
        return f"{sign}{sym}{raw}"

    def __str__(self) -> str:
        return self.format()

    def _assert_same_currency(self, other: object) -> Money:
        if not isinstance(other, Money):
            raise TypeError(f"Expected Money, got {type(other).__name__}")
        if self.currency != other.currency:
            raise CurrencyMismatchError(
                f"Cannot combine {self.currency.code} and {other.currency.code} without explicit FX conversion."
            )
        return other

    @overload
    def __add__(self, other: Money) -> Money: ...

    @overload
    def __add__(self, other: MoneyBag) -> MoneyBag: ...

    def __add__(self, other: Any) -> Any:
        if type(other).__name__ == "MoneyBag":
            return NotImplemented
        o = self._assert_same_currency(other)
        return Money(self.amount + o.amount, self.currency)

    def __radd__(self, other: object) -> Money:
        if other == 0 and not isinstance(other, bool):
            return self
        o = self._assert_same_currency(other)
        return Money(self.amount + o.amount, self.currency)

    @overload
    def __sub__(self, other: Money) -> Money: ...

    @overload
    def __sub__(self, other: MoneyBag) -> MoneyBag: ...

    def __sub__(self, other: Any) -> Any:
        if type(other).__name__ == "MoneyBag":
            return NotImplemented
        o = self._assert_same_currency(other)
        return Money(self.amount - o.amount, self.currency)

    def __neg__(self) -> Money:
        return Money(-self.amount, self.currency)

    def __abs__(self) -> Money:
        return Money(abs(self.amount), self.currency)

    def __mul__(self, factor: int | Decimal | str) -> Money:
        if isinstance(factor, (float, bool)):
            raise TypeError("Multiply Money by Decimal or int, not float or bool.")
        try:
            dec = factor if isinstance(factor, Decimal) else Decimal(str(factor))
        except InvalidOperation as exc:
            raise ValueError(f"Invalid multiplication factor: {factor!r}") from exc
        if not dec.is_finite():
            raise ValueError("Multiplication factor must be finite.")
        return Money(self.amount * dec, self.currency)

    def __rmul__(self, factor: int | Decimal | str) -> Money:
        return self.__mul__(factor)

    def __truediv__(self, divisor: int | Decimal | str | Money) -> Money | Decimal:
        if isinstance(divisor, Money):
            o = self._assert_same_currency(divisor)
            if o.amount == 0:
                raise ZeroDivisionError("Cannot divide Money by zero Money.")
            return self.amount / o.amount
        if isinstance(divisor, (float, bool)):
            raise TypeError("Divide Money by Decimal, int, str, or same-currency Money, not float or bool.")
        try:
            d = divisor if isinstance(divisor, Decimal) else Decimal(str(divisor))
        except InvalidOperation as exc:
            raise ValueError(f"Invalid divisor: {divisor!r}") from exc
        if not d.is_finite():
            raise ValueError("Divisor must be finite.")
        if d == 0:
            raise ZeroDivisionError("Cannot divide Money by zero.")
        return Money(self.amount / d, self.currency)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        return self.amount < self._assert_same_currency(other).amount

    def __le__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        return self.amount <= self._assert_same_currency(other).amount

    def __gt__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        return self.amount > self._assert_same_currency(other).amount

    def __ge__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        return self.amount >= self._assert_same_currency(other).amount

    def convert_to(
        self,
        target_currency: str | Currency,
        rate: Decimal | str | int,
        *,
        round_result: bool = True,
        rounding: str = ROUND_HALF_EVEN,
    ) -> Money:
        if isinstance(rate, (float, bool)):
            raise TypeError("FX rate must be Decimal, str, or int, not binary float or bool.")
        try:
            r = rate if isinstance(rate, Decimal) else Decimal(str(rate))
        except InvalidOperation as exc:
            raise ValueError(f"Invalid FX conversion rate: {rate!r}") from exc
        if not r.is_finite() or r <= 0:
            raise ValueError("FX conversion rate must be finite and > 0.")
        target = get_currency(target_currency)
        return Money(self.amount * r, target, round_to_currency=round_result, rounding=rounding)

    def allocate(self, ratios: Sequence[int | Decimal | str]) -> list[Money]:
        """Lossless Largest-Remainder (Foemmel's Conundrum) minor-unit allocation.
        Guarantees `sum(parts) == self.quantize()` to the exact minor unit with zero lost pennies.
        """
        if not ratios:
            raise ValueError("Allocation ratios cannot be empty.")
        dec_ratios: list[Decimal] = []
        for raw in ratios:
            if isinstance(raw, (float, bool)):
                raise TypeError("Allocation ratios must be int, Decimal, or str, not float or bool.")
            try:
                dr = raw if isinstance(raw, Decimal) else Decimal(str(raw))
            except InvalidOperation as exc:
                raise ValueError(f"Invalid allocation ratio: {raw!r}") from exc
            if not dr.is_finite():
                raise ValueError("Allocation ratios must be finite.")
            if dr < 0:
                raise ValueError("Allocation ratios must be non-negative.")
            dec_ratios.append(dr)
        total_weight = sum(dec_ratios, Decimal(0))
        if total_weight <= 0:
            raise ValueError("Sum of allocation ratios must be > 0.")

        total_minor = self.minor_units
        sign = -1 if total_minor < 0 else 1
        abs_minor = abs(total_minor)

        frac_weights = [Fraction(w) for w in dec_ratios]
        frac_total = sum(frac_weights, Fraction(0))
        floors: list[int] = []
        remainders: list[tuple[Fraction, int]] = []
        for idx, fw in enumerate(frac_weights):
            exact_q = (Fraction(abs_minor) * fw) / frac_total
            fl = exact_q.numerator // exact_q.denominator
            floors.append(fl)
            remainders.append((exact_q - fl, -idx))  # -idx breaks ties first-to-last deterministically

        leftover = abs_minor - sum(floors)
        remainders.sort(reverse=True)
        for i in range(leftover):
            winner_idx = -remainders[i][1]
            floors[winner_idx] += 1

        return [Money.from_minor_units(sign * m, self.currency) for m in floors]

    # --- Native Pydantic v2 Protocol Hooks (zero hard import required at module load!) ---
    @classmethod
    def __get_pydantic_core_schema__(cls, _source_type: Any, _handler: Any) -> Any:
        from pydantic_core import core_schema  # type: ignore[import-not-found]

        return core_schema.no_info_plain_validator_function(
            cls.parse,
            serialization=core_schema.plain_serializer_function_ser_schema(
                lambda instance: instance.to_dict(),
                return_schema=core_schema.dict_schema(
                    core_schema.str_schema(),
                    core_schema.str_schema(),
                ),
            ),
        )

    @classmethod
    def __get_pydantic_json_schema__(cls, _core_schema: Any, _handler: Any) -> dict[str, Any]:
        return {
            "title": "Money",
            "anyOf": [
                {
                    "type": "object",
                    "required": ["amount", "currency"],
                    "additionalProperties": False,
                    "properties": {
                        "amount": {
                            "type": "string",
                            "pattern": r"^[+-]?\d+(\.\d+)?$",
                            "description": "Exact base-10 decimal monetary amount formatted to currency minor units.",
                        },
                        "currency": {
                            "type": "string",
                            "pattern": r"^[A-Z]{3,10}$",
                            "description": "ISO-4217 currency code (e.g. USD, EUR, JPY, KWD, XCG).",
                        },
                    },
                },
                {
                    "type": "string",
                    "pattern": r"^([A-Za-z]{3,10}\s+[+-]?\d+(\.\d+)?|[+-]?\d+(\.\d+)?\s+[A-Za-z]{3,10})$",
                    "description": "Compact string representation such as 'USD 125.50' or '125.50 EUR'.",
                },
            ],
        }
