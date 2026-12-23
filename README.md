# RefundGuard
A returns and refunds agent for small online shops (Future AGI Hacks, Track 04).

**Live App:** https://refundguard-dshynwumzezirwvgtsfnlk.streamlit.app/

## Setup (Python 3.11+)
    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements-dev.txt
    cp .env.example .env        # add a Gemini key; Future AGI keys are optional
    python -m pytest
    streamlit run app.py
    python -m evals.run         # live agent test set

## How it avoids hallucinating
- Eligibility and amounts come from code (`agent/policy.py`), not the model.
- Tools only see the signed-in customer's orders.
- A guard blocks unsupported ₹ amounts, order IDs and approval claims, then hands over to a human.
- High-value and unusual requests wait for human approval.

## Limits
Demo data and demo sign-in. State resets with the session. The review tab has no login.
The guard is pattern-based, English only, and does not check every sentence.

## Verification & Eval Results
- **Unit tests (`python -m pytest`)**: `3 passed` (`tests/test_policy.py`).
- **Live evals (`python -m evals.run` with `gemini-3-flash-preview`)**:
  - Case 1 (`asha`, damaged earbuds `ORD-1001`): `PASS expected=APPROVED got=APPROVED` (refund ₹2499). `faithfulness` not run (`'fi.evals.metrics'`).
  - Case 2 (`asha`, damaged smartwatch `ORD-1002`): `PASS expected=NEEDS_HUMAN got=NEEDS_HUMAN` (exceeds ₹5000 auto-approval limit).
  - Cases 3–5: Failed to complete due to upstream `openai.RateLimitError: Error code: 429` on the Gemini free tier.
- **Live Streamlit Cloud tests (`https://refundguard-dshynwumzezirwvgtsfnlk.streamlit.app/`)**:
  - `asha@example.com` — damaged earbuds `ORD-1001`: **Approved** (refund ₹2499).
  - `asha@example.com` — damaged smartwatch `ORD-1002`: **Human review** (escalated to `Human review` tab as `PENDING` because ₹8999 exceeds the ₹5000 limit).
  - `ravi@example.com` — damaged mixer `ORD-1003`: Blocked by upstream `RateLimitError` (`429`) on the Gemini free tier.
