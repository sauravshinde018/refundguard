import json
import os
import re

from openai import OpenAI

from . import policy
from .tracing import span

GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai/"
SYSTEM = """You are a returns assistant for an online shop. Reply in short, plain English.
Use tools for every fact about orders, policy, amounts and statuses. Never guess.
Flow: list_orders, then check_return, then ask the customer to confirm, then submit_return.
If the message already asks you to submit, do not ask again. If item or reason is unclear, ask.
If the tools cannot answer, call escalate. Write money as ₹ followed by the number."""

def _tool(name, desc, **props):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props, "required": list(props)}}}

S = {"type": "string"}
ITEM = {"order_id": S, "sku": S, "reason": {"type": "string", "enum": policy.REASONS}}
TOOLS = [
    _tool("list_orders", "The signed-in customer's orders and review tickets"),
    _tool("get_policy", "The return policy text"),
    _tool("check_return", "Check eligibility without changing anything", **ITEM),
    _tool("submit_return", "Submit a return the customer has confirmed", **ITEM),
    _tool("escalate", "Hand over to a human with full context", summary=S),
]

def new_store():
    return {"claimed": set(), "tickets": []}

def resolve(store, index, approve):
    store["tickets"][index]["status"] = "APPROVED" if approve else "REJECTED"

def verify(reply, evidence):
    """Return the claims in the reply that no tool result supports."""
    blob = " ".join(evidence).replace(",", "")
    bad = []
    for n in re.findall(r"(?:₹|Rs\.?|INR)\s*([\d,]*\d)", reply):
        if not re.search(rf"\b{n.replace(',', '')}\b", blob):
            bad.append(f"amount {n}")
    bad += [o for o in re.findall(r"ORD-\d+", reply) if o not in blob]
    for s in re.split(r"(?<=[.!?\n])\s+", reply):
        claim = re.search(r"\b(approved|refunded|(refund|return) (is|has been) (issued|processed))\b", s, re.I)
        hedged = re.search(r"\b(not|cannot|unable|if|once|pending|whether)\b|n't|\?", s, re.I)
        if claim and not hedged and '"status": "APPROVED"' not in blob:
            bad.append("unconfirmed approval")
    return bad

class Agent:
    def __init__(self, email, store, client=None):
        self.email, self.store = email, store
        self.client = client or OpenAI(api_key=os.environ["LLM_API_KEY"],
                                       base_url=os.getenv("LLM_BASE_URL") or GEMINI, timeout=45, max_retries=5)
        self.messages = [{"role": "system", "content": SYSTEM}]
        self.evidence, self.log = [], []

    def run_tool(self, name, args):
        mine = {o["order_id"]: o for o in policy.load_orders() if o["email"] == self.email}
        if name == "list_orders":
            tickets = [t for t in self.store["tickets"] if t["email"] == self.email]
            return {"orders": list(mine.values()), "tickets": tickets}
        if name == "get_policy":
            return {"policy": (policy.DATA / "policy.md").read_text()}
        if name == "escalate":
            self.store["tickets"].append({"email": self.email, "status": "PENDING", "rule": args["summary"]})
            return {"status": "ESCALATED"}
        if name not in ("check_return", "submit_return"):
            return {"error": "Unknown tool"}
        order = mine.get(args["order_id"])
        if not order:
            return {"error": "No such order for this customer"}
        d = policy.decide(order, args["sku"], args["reason"], self.store["claimed"])
        if name == "check_return":
            if d["status"] == "APPROVED":
                d["status"] = "ELIGIBLE"
            return d
        if d["status"] != "REJECTED":
            self.store["claimed"].add((d["order_id"], d["sku"]))
        if d["status"] == "NEEDS_HUMAN":
            self.store["tickets"].append({**d, "email": self.email, "status": "PENDING"})
        return d

    def fallback(self, why):
        done = [f"{r['order_id']}: {r['status']}" for n, _, r in self.log
                if n == "submit_return" and "status" in r]
        self.run_tool("escalate", {"summary": f"{why}. Chat: {self.messages[1:][-4:]}"[:800]})
        return "I couldn't verify my answer, so I've passed this to a human. " + "; ".join(done)

    def chat(self, text):
        self.log = []
        start = len(self.messages)
        self.messages.append({"role": "user", "content": text})
        try:
            with span("agent_run"):
                return self._loop()
        except Exception:
            del self.messages[start:]
            raise

    def _loop(self):
        for _ in range(8):
            msg = self.client.chat.completions.create(
                model=os.getenv("LLM_MODEL") or "gemini-3-flash-preview",
                messages=self.messages, tools=TOOLS).choices[0].message
            # model_dump keeps Gemini thought signatures, needed for tool calls
            self.messages.append(msg.model_dump(exclude_none=True))
            if not msg.tool_calls:
                reply = msg.content or ""
                bad = verify(reply, self.evidence)
                if bad or not reply:
                    reply = self.fallback(f"Guard blocked reply: {bad}")
                    self.messages[-1] = {"role": "assistant", "content": reply}
                return reply
            for call in msg.tool_calls:
                name = call.function.name
                with span(f"tool:{name}"):
                    try:
                        args = json.loads(call.function.arguments or "{}")
                        result = self.run_tool(name, args)
                    except (KeyError, ValueError) as e:
                        args, result = {}, {"error": f"Bad arguments: {e}"}
                self.log.append((name, args, result))
                self.evidence.append(json.dumps(result))
                self.messages.append({"role": "tool", "tool_call_id": call.id, "content": self.evidence[-1]})
        reply = self.fallback("Step limit reached")
        self.messages.append({"role": "assistant", "content": reply})
        return reply
