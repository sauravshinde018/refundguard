"""Deterministic refund rules. The LLM never decides eligibility; this file does."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
AUTO_LIMIT = 5000
WINDOW = {"electronics": 7, "apparel": 30, "home": 15}
REASONS = ["damaged", "wrong_item", "changed_mind", "other"]

def load_orders():
    return json.loads((DATA / "orders.json").read_text())

def decide(order, sku, reason, claimed=()):
    item = next((i for i in order["items"] if i["sku"] == sku), None)

    def out(status, rule):
        return {"status": status, "rule": rule, "order_id": order["order_id"],
                "sku": sku, "amount": item["price"] if item else 0}

    if not item:
        return out("REJECTED", "Item is not on this order")
    if (order["order_id"], sku) in claimed:
        return out("REJECTED", "A return request already exists for this item")
    if item["category"] not in WINDOW:
        return out("REJECTED", "Final sale items cannot be returned")
    days, window = order["delivered_days_ago"], WINDOW[item["category"]]
    if days is None:
        return out("REJECTED", "Order is not delivered yet")
    if days > window:
        return out("REJECTED", f"Delivered {days} days ago; window is {window} days")
    if reason == "other" or reason not in REASONS:
        return out("NEEDS_HUMAN", "Reason needs human review")
    if item["category"] == "electronics" and reason == "changed_mind":
        return out("REJECTED", "Electronics are returnable only if damaged or wrong")
    if item["price"] > AUTO_LIMIT:
        return out("NEEDS_HUMAN", f"Amount is above the auto-approval limit of {AUTO_LIMIT}")
    return out("APPROVED", "Within policy")
