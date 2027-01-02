from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from typing import Any

from .currencies import Currency, get_currency
from .money import Money


class MoneyBag:
    """Immutable, hashable multi-currency ledger accumulator with Pydantic v2 & exact FX settlement."""

    __slots__ = ("_balances",)

    def __init__(
        self,
        items: Iterable[Money | str | dict[str, Any]] | Mapping[str, Decimal | int | str | Money] | Money | None = None,
    ) -> None:
        acc: dict[str, tuple[Currency, Decimal]] = {}

        def _add_money(m: Money) -> None:
            prev = acc.get(m.currency.code)
            new_amt = (prev[1] + m.amount) if prev is not None else m.amount
            acc[m.currency.code] = (m.currency, new_amt)

        if items is None:
            pass
        elif isinstance(items, Money):
            _add_money(items)
        elif isinstance(items, MoneyBag):
            for m in items:
                _add_money(m)
        elif isinstance(items, Mapping):
            for k, v in items.items():
                if isinstance(v, Money):
                    cur = get_currency(k)
                    if v.currency != cur:
                        raise ValueError(f"Key currency {cur.code} does not match Money currency {v.currency.code}.")
                    _add_money(v)
                else:
                    _add_money(Money(v, k))
        elif isinstance(items, str):
            s = items.strip()
            if s:
                for chunk in s.split(","):
                    part = chunk.strip()
                    if not part:
                        raise ValueError(f"Empty segment in MoneyBag string {items!r}")
                    _add_money(Money.parse(part))
        elif isinstance(items, Iterable):
            for elem in items:
                if isinstance(elem, Money):
                    _add_money(elem)
                elif isinstance(elem, (str, dict)):
                    _add_money(Money.parse(elem))
                else:
                    raise TypeError(f"Unsupported MoneyBag element type {type(elem).__name__}")
        else:
            raise TypeError(f"Cannot construct MoneyBag from {type(items).__name__}")

        cleaned: dict[str, Money] = {}
        for code in sorted(acc.keys()):
            cur, amt = acc[code]
            if amt != 0:
                cleaned[code] = Money(amt, cur)
        object.__setattr__(self, "_balances", cleaned)

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"MoneyBag is immutable (cannot set {name!r}).")

    @classmethod
    def parse(cls, raw: Any) -> MoneyBag:
        if isinstance(raw, MoneyBag):
            return raw
        if isinstance(raw, (Money, str, list, tuple)):
            return cls(raw)
        if isinstance(raw, dict):
            if set(raw.keys()) == {"amount", "currency"}:
                return cls(Money.parse(raw))
            return cls(raw)
        raise ValueError(f"Cannot parse MoneyBag from {raw!r}")

    def currencies(self) -> list[str]:
        balances: dict[str, Money] = object.__getattribute__(self, "_balances")
        return list(balances.keys())

    def get(self, currency: str | Currency) -> Money:
        cur = get_currency(currency)
        balances: dict[str, Money] = object.__getattribute__(self, "_balances")
        return balances.get(cur.code, Money(Decimal(0), cur))

    def __getitem__(self, currency: str | Currency) -> Money:
        return self.get(currency)

    def __contains__(self, currency: object) -> bool:
        if not isinstance(currency, (str, Currency)):
            return False
        try:
            cur = get_currency(currency)
        except Exception:
            return False
        balances: dict[str, Money] = object.__getattribute__(self, "_balances")
        return cur.code in balances

    def __len__(self) -> int:
        balances: dict[str, Money] = object.__getattribute__(self, "_balances")
        return len(balances)

    def __bool__(self) -> bool:
        balances: dict[str, Money] = object.__getattribute__(self, "_balances")
        return bool(balances)

    def __iter__(self) -> Iterator[Money]:
        balances: dict[str, Money] = object.__getattribute__(self, "_balances")
        return iter(list(balances.values()))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, MoneyBag):
            return False
        b1: dict[str, Money] = object.__getattribute__(self, "_balances")
        b2: dict[str, Money] = object.__getattribute__(other, "_balances")
        return b1 == b2

    def __hash__(self) -> int:
        balances: dict[str, Money] = object.__getattribute__(self, "_balances")
        return hash(tuple(balances.items()))

    def __repr__(self) -> str:
        items = ", ".join(m.format() for m in self)
        return f"MoneyBag([{items}])" if items else "MoneyBag()"

    def __str__(self) -> str:
        items = ", ".join(m.format() for m in self)
        return items if items else "0"

    def to_dict(self) -> dict[str, str]:
        balances: dict[str, Money] = object.__getattribute__(self, "_balances")
        return {code: m.to_dict()["amount"] for code, m in balances.items()}

    def to_list(self) -> list[dict[str, str]]:
        return [m.to_dict() for m in self]

    def quantize_all(self, rounding: str = ROUND_HALF_EVEN) -> MoneyBag:
        return MoneyBag([m.quantize(rounding=rounding) for m in self])

    def __neg__(self) -> MoneyBag:
        return MoneyBag([-m for m in self])

    def __add__(self, other: MoneyBag | Money | int) -> MoneyBag:
        if other == 0 and not isinstance(other, bool):
            return self
        if isinstance(other, Money):
            return MoneyBag([*self, other])
        if isinstance(other, MoneyBag):
            return MoneyBag([*self, *other])
        return NotImplemented

    def __radd__(self, other: Money | int) -> MoneyBag:
        if other == 0 and not isinstance(other, bool):
            return self
        if isinstance(other, Money):
            return MoneyBag([other, *self])
        return NotImplemented

    def __sub__(self, other: MoneyBag | Money) -> MoneyBag:
        if isinstance(other, Money):
            return MoneyBag([*self, -other])
        if isinstance(other, MoneyBag):
            return MoneyBag([*self, *(-other)])
        return NotImplemented

    def __rsub__(self, other: Money) -> MoneyBag:
        if isinstance(other, Money):
            return MoneyBag([other, *(-self)])
        return NotImplemented

    def __mul__(self, factor: int | Decimal | str) -> MoneyBag:
        return MoneyBag([m * factor for m in self])

    def __rmul__(self, factor: int | Decimal | str) -> MoneyBag:
        return self.__mul__(factor)

    def convert_all(
        self,
        target_currency: str | Currency,
        rates: Mapping[str, Decimal | int | str],
        *,
        round_each: bool = False,
        round_result: bool = True,
        rounding: str = ROUND_HALF_EVEN,
    ) -> Money:
        """Flattens all currency balances into `target_currency` using exact Decimal FX `rates`.
        By default (`round_each=False`), accumulates exact unrounded products and quantizes once at settlement.
        """
        target = get_currency(target_currency)
        norm_rates: dict[str, Decimal] = {}
        for k, raw_rate in rates.items():
            if isinstance(raw_rate, (float, bool)):
                raise TypeError(f"FX rate for {k!r} must be Decimal, int, or str, not float or bool.")
            cur_k = get_currency(k)
            try:
                dec_r = raw_rate if isinstance(raw_rate, Decimal) else Decimal(str(raw_rate))
            except InvalidOperation as exc:
                raise ValueError(f"Invalid FX rate for {cur_k.code}: {raw_rate!r}") from exc
            if not dec_r.is_finite() or dec_r <= 0:
                raise ValueError(f"FX rate for {cur_k.code} must be finite and > 0.")
            norm_rates[cur_k.code] = dec_r

        total = Decimal(0)
        for m in self:
            if m.currency == target:
                leg = m.amount
            else:
                if m.currency.code not in norm_rates:
                    raise KeyError(f"Missing FX conversion rate for '{m.currency.code}' -> '{target.code}'.")
                leg = m.amount * norm_rates[m.currency.code]
            if round_each:
                leg = leg.quantize(target.quantum, rounding=rounding)
            total += leg

        return Money(total, target, round_to_currency=round_result, rounding=rounding)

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
            "title": "MoneyBag",
            "anyOf": [
                {
                    "type": "object",
                    "additionalProperties": {
                        "type": "string",
                        "pattern": r"^[+-]?\d+(\.\d+)?$",
                    },
                    "description": "Mapping of ISO-4217 currency codes to exact base-10 decimal amounts.",
                },
                {
                    "type": "array",
                    "items": Money.__get_pydantic_json_schema__(None, None),
                    "description": "List of Money entries accumulated by currency.",
                },
            ],
        }
