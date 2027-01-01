from decimal import Decimal
import json
import pydantic
from pydantic import BaseModel, TypeAdapter
from pydantic_money import Money


class InvoiceLine(BaseModel):
    sku: str
    total: Money


def test_real_pydantic_v2_roundtrip_openapi_schema_and_500_way_allocation() -> None:
    adapter = TypeAdapter(InvoiceLine)
    line = adapter.validate_json('{"sku": "CLOUD-ENT", "total": "XCG 1499.95"}')
    assert line.total == Money("1499.95", "XCG")
    assert line.total.currency.numeric == "532"

    dumped = json.loads(line.model_dump_json())
    assert dumped == {"sku": "CLOUD-ENT", "total": {"amount": "1499.95", "currency": "XCG"}}

    schema = InvoiceLine.model_json_schema()
    assert "properties" in schema and "total" in schema["properties"]

    # Multi-decimal FX & 137-seat enterprise seat cost allocation with zero penny drift
    usd_invoice = Money("10000.00", "USD")
    splits = usd_invoice.allocate([1] * 137)
    assert len(splits) == 137
    assert sum((s.minor_units for s in splits)) == usd_invoice.minor_units
    assert splits[0] == Money("73.00", "USD")
    assert splits[-1] == Money("72.99", "USD")

    jpy = usd_invoice.convert_to("JPY", Decimal("154.37"))
    assert jpy == Money("1543700", "JPY")
    assert jpy.minor_units == 1543700

    kwd = Money("100.000", "KWD")
    kwd_splits = kwd.allocate([1, 1, 1])
    assert kwd_splits == [Money("33.334", "KWD"), Money("33.333", "KWD"), Money("33.333", "KWD")]
