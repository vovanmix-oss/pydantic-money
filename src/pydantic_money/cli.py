from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .bag import MoneyBag
from .currencies import CURRENCIES, UnknownCurrencyError, get_currency
from .money import CurrencyMismatchError, Money


def _emit_error(msg: str, json_mode: bool, exit_code: int = 2) -> int:
    if json_mode:
        sys.stdout.write(json.dumps({"error": msg, "exitCode": exit_code}, indent=2) + "\n")
    else:
        sys.stderr.write(f"pydantic-money error: {msg}\n")
    return exit_code


def run_cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pydantic-money",
        description="ISO-4217 Decimal Money & MoneyBag parser, lossless allocator, and FX converter CLI.",
    )
    parser.add_argument("--json", action="store_true", help="Emit deterministic JSON output on stdout")
    sub = parser.add_subparsers(dest="command")

    p_parse = sub.add_parser("parse", help="Parse and normalize a Money string (e.g. 'USD 19.99')")
    p_parse.add_argument("value", help="Money string such as 'USD 19.99' or '19.99 EUR'")
    p_parse.add_argument("--json", action="store_true", dest="sub_json")

    p_alloc = sub.add_parser("allocate", help="Losslessly allocate Money across ratios")
    p_alloc.add_argument("value", help="Money string such as 'USD 100.00'")
    p_alloc.add_argument("ratios", nargs="+", help="Non-negative Decimal/integer ratios")
    p_alloc.add_argument("--json", action="store_true", dest="sub_json")

    p_conv = sub.add_parser("convert", help="Convert Money to target currency at exact Decimal FX rate")
    p_conv.add_argument("value", help="Source Money string")
    p_conv.add_argument("target", help="Target ISO-4217 currency code")
    p_conv.add_argument("rate", help="Exact Decimal FX rate")
    p_conv.add_argument("--json", action="store_true", dest="sub_json")

    p_bag = sub.add_parser("bag", help="Accumulate multi-currency Money entries and optionally settle at FX rates")
    p_bag.add_argument("entries", nargs="+", help="Money strings such as 'USD 100.00' 'EUR 80.00' 'USD -25.50'")
    p_bag.add_argument("--settle", default=None, help="Optional target currency code to settle all balances into")
    p_bag.add_argument(
        "--rate",
        action="append",
        default=[],
        help="Repeatable CODE=RATE FX pair for --settle (e.g. --rate EUR=1.085)",
    )
    p_bag.add_argument("--json", action="store_true", dest="sub_json")

    p_cur = sub.add_parser("currency", help="Inspect an ISO-4217 currency specification")
    p_cur.add_argument("code", nargs="?", help="Optional currency code (lists count if omitted)")
    p_cur.add_argument("--json", action="store_true", dest="sub_json")

    args = parser.parse_args(argv)
    json_mode = bool(getattr(args, "json", False) or getattr(args, "sub_json", False))

    if not args.command:
        if json_mode:
            return _emit_error("no command specified", True, 2)
        parser.print_help(sys.stderr)
        return 2

    try:
        if args.command == "parse":
            m = Money.parse(args.value)
            payload: dict[str, Any] = {
                **m.to_dict(),
                "minorUnits": m.minor_units,
                "formatted": m.format(),
                "symbolFormatted": m.format_symbol(),
            }
            if json_mode:
                sys.stdout.write(json.dumps(payload, indent=2) + "\n")
            else:
                sys.stdout.write(f"{m.format()} ({m.minor_units} minor units)\n")
            return 0

        if args.command == "allocate":
            m = Money.parse(args.value)
            parts = m.allocate(args.ratios)
            payload = {
                "total": m.to_dict(),
                "parts": [p.to_dict() for p in parts],
                "minorUnitsSum": sum(p.minor_units for p in parts),
            }
            if json_mode:
                sys.stdout.write(json.dumps(payload, indent=2) + "\n")
            else:
                sys.stdout.write(", ".join(p.format() for p in parts) + "\n")
            return 0

        if args.command == "convert":
            m = Money.parse(args.value)
            out = m.convert_to(args.target, args.rate)
            payload = {"source": m.to_dict(), "rate": str(args.rate), "converted": out.to_dict()}
            if json_mode:
                sys.stdout.write(json.dumps(payload, indent=2) + "\n")
            else:
                sys.stdout.write(out.format() + "\n")
            return 0

        if args.command == "bag":
            bag = MoneyBag(args.entries)
            settled_dict: dict[str, str] | None = None
            settled_str: str | None = None
            if args.settle:
                rates_map: dict[str, str] = {}
                for pair in args.rate:
                    if "=" not in pair:
                        raise ValueError(f"Invalid --rate {pair!r} (expected CODE=DECIMAL_RATE)")
                    k, v = pair.split("=", 1)
                    rates_map[k.strip()] = v.strip()
                settled = bag.convert_all(args.settle, rates_map)
                settled_dict = settled.to_dict()
                settled_str = settled.format()
            payload = {
                "balances": bag.to_dict(),
                "entries": bag.to_list(),
                **({"settled": settled_dict} if settled_dict is not None else {}),
            }
            if json_mode:
                sys.stdout.write(json.dumps(payload, indent=2) + "\n")
            else:
                line = str(bag)
                if settled_str is not None:
                    line = f"{line} => {settled_str}"
                sys.stdout.write(line + "\n")
            return 0

        if args.command == "currency":
            if args.code:
                c = get_currency(args.code)
                payload = {"code": c.code, "numeric": c.numeric, "decimals": c.decimals, "name": c.name}
                if json_mode:
                    sys.stdout.write(json.dumps(payload, indent=2) + "\n")
                else:
                    sys.stdout.write(f"{c.code} ({c.numeric}) decimals={c.decimals} {c.name}\n")
            else:
                payload = {"count": len(CURRENCIES), "codes": sorted(CURRENCIES.keys())}
                if json_mode:
                    sys.stdout.write(json.dumps(payload, indent=2) + "\n")
                else:
                    sys.stdout.write(f"{len(CURRENCIES)} ISO-4217 currencies registered\n")
            return 0

        return _emit_error(f"unknown command {args.command!r}", json_mode, 2)
    except (ValueError, TypeError, KeyError, UnknownCurrencyError, CurrencyMismatchError) as exc:
        return _emit_error(str(exc), json_mode, 1)


def main() -> None:
    raise SystemExit(run_cli())


if __name__ == "__main__":
    main()
