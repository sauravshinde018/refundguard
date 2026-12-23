# RefundGuard
A returns and refunds agent for small online shops (Future AGI Hacks, Track 04).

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
