import json
import os

SAFE_ORDER_FIELDS = [
    "order_id",
    "status",
    "items",
    "placed_at",
    "shipped_at",
    "delivered_at",
    "carrier",
    "tracking_number",
    "estimated_delivery",
    "customer_safe_message",
    "membership_tier",
]


class OrderLookupError(Exception):
    pass


class OrderTool:
    def __init__(self, orders_path: str):
        with open(orders_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.snapshot_at = data["snapshot_at"]
        self.orders_by_id = {o["order_id"]: o for o in data["orders"]}

    def lookup(self, order_id: str) -> dict:
        order_id = order_id.strip().upper()
        order = self.orders_by_id.get(order_id)

        if order is None:
            raise OrderLookupError(f"No order found with ID '{order_id}'")

        safe = {field: order.get(field) for field in SAFE_ORDER_FIELDS}
        safe["customer_name"] = order.get("customer", {}).get("name")
        return safe


if __name__ == "__main__":
    orders_path = os.path.join(os.path.dirname(__file__), "..", "data", "orders.json")
    tool = OrderTool(orders_path)

    result = tool.lookup("ORD-1001")
    print(json.dumps(result, indent=2))

    try:
        tool.lookup("ORD-9999")
    except OrderLookupError as e:
        print(f"\nExpected error: {e}")