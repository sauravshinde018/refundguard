import os

import streamlit as st
from dotenv import load_dotenv

from agent import core, policy, tracing

load_dotenv()
st.set_page_config(page_title="RefundGuard", page_icon="🛡️")
st.cache_resource(tracing.setup)()

S = st.session_state
S.setdefault("store", core.new_store())
S.setdefault("agents", {})
S.setdefault("chats", {})

st.title("RefundGuard")
st.caption("Returns handled by policy, not guesswork. Demo data only.")
orders = policy.load_orders()
email = st.sidebar.selectbox("Signed in as (demo)", sorted({o["email"] for o in orders}))
for o in (o for o in orders if o["email"] == email):
    items = ", ".join(f"{i['name']} ₹{i['price']}" for i in o["items"])
    st.sidebar.write(f"**{o['order_id']}**: {items} (delivered {o['delivered_days_ago']} days ago)")

chat_tab, review_tab = st.tabs(["Customer chat", "Human review"])
history = S.chats.setdefault(email, [])
prompt = st.chat_input("My earbuds arrived damaged")

with chat_tab:
    for role, text, steps in history:
        with st.chat_message(role):
            st.write(text)
            if steps:
                with st.expander("Agent steps"):
                    for name, args, result in steps:
                        st.json({"tool": name, "input": args, "result": result})
    if prompt:
        try:
            if email not in S.agents:
                S.agents[email] = core.Agent(email, S.store)
            with st.spinner("Checking"):
                reply = S.agents[email].chat(prompt)
        except Exception as e:
            st.error(f"Couldn't reach the model. Check LLM_API_KEY and retry. ({type(e).__name__})")
        else:
            history += [("user", prompt, []), ("assistant", reply, S.agents[email].log)]
            st.rerun()

with review_tab:
    if not S.store["tickets"]:
        st.write("Nothing waiting for review.")
    for i, t in enumerate(S.store["tickets"]):
        st.write(f"**{t['status']}** {t['email']} {t.get('order_id', '')} {t.get('amount', '')}")
        st.text(t["rule"])
        if t["status"] == "PENDING":
            yes, no = st.columns(2)
            if yes.button("Approve", key=f"y{i}"):
                core.resolve(S.store, i, True)
                st.rerun()
            if no.button("Reject", key=f"n{i}"):
                core.resolve(S.store, i, False)
                st.rerun()
