import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent.order_tool import OrderTool, OrderLookupError

ORDERS_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "orders.json")

FORBIDDEN_KEYS = ["internal", "risk_score", "warehouse_note", "support_tags", "email", "shipping_address"]


def test_valid_order_returns_safe_fields():
    tool = OrderTool(ORDERS_PATH)
    result = tool.lookup("ORD-1001")

    assert result["order_id"] == "ORD-1001"
    assert result["status"] == "pending"
    print("PASS: valid order returns expected fields")


def test_no_internal_or_pii_fields_leak():
    tool = OrderTool(ORDERS_PATH)
    result = tool.lookup("ORD-1001")

    result_str = str(result).lower()
    for key in FORBIDDEN_KEYS:
        assert key.lower() not in result_str, f"'{key}' leaked into safe order output!"
    print("PASS: no internal/PII fields present in output")


def test_unknown_order_id_raises_error():
    tool = OrderTool(ORDERS_PATH)
    try:
        tool.lookup("ORD-9999")
        assert False, "expected OrderLookupError, got no error"
    except OrderLookupError:
        print("PASS: unknown order ID raises OrderLookupError")


def test_order_id_lookup_is_case_and_space_insensitive():
    tool = OrderTool(ORDERS_PATH)
    result = tool.lookup("  ord-1001  ")
    assert result["order_id"] == "ORD-1001"
    print("PASS: lookup handles lowercase/whitespace input")


if __name__ == "__main__":
    test_valid_order_returns_safe_fields()
    test_no_internal_or_pii_fields_leak()
    test_unknown_order_id_raises_error()
    test_order_id_lookup_is_case_and_space_insensitive()
    print("\nStep 4 tests passed.")