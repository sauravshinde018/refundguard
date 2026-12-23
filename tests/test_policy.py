from agent import core, policy

ORDERS = {o["order_id"]: o for o in policy.load_orders()}

def status(order, sku, reason="damaged", claimed=()):
    return policy.decide(ORDERS[order], sku, reason, claimed)["status"]

def test_rules():
    assert status("ORD-1001", "EAR") == "APPROVED"
    assert status("ORD-1002", "WAT") == "NEEDS_HUMAN"
    assert status("ORD-1003", "MIX") == "REJECTED"
    assert status("ORD-1004", "JKT") == "REJECTED"
    assert status("ORD-1001", "EAR", claimed={("ORD-1001", "EAR")}) == "REJECTED"

def test_guard():
    assert core.verify("Your ₹9999 refund is approved.", [])
    assert not core.verify("It cannot be approved.", [])

def test_other_customers_order_is_hidden():
    agent = core.Agent("ravi@example.com", core.new_store(), client=object())
    args = {"order_id": "ORD-1001", "sku": "EAR", "reason": "damaged"}
    assert "error" in agent.run_tool("submit_return", args)
