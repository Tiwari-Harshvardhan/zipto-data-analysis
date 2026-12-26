# Zippto CFO Dashboard

This folder is isolated from the existing project. It reads CSV and output files only. It never
writes, mutates, or attaches source data.

## Run

```powershell
cd C:\Users\harsh\Desktop\ZIPPTO_PROJECT
.venv\Scripts\python.exe -m pip install -r ask_the_data_agent\requirements.txt
.venv\Scripts\python.exe -m streamlit run ask_the_data_agent\app.py
```

OpenRouter configuration:

Copy `.env.example` to `.env`, then add only the key locally:

```text
OPENROUTER_API_KEY=
OPENROUTER_MODEL=openai/gpt-oss-20b
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_HTTP_REFERER=
OPENROUTER_APP_TITLE=Zippto Night Owl Intelligence
```

Do not commit `.env` or print the key. Without a key, the app explains that OpenRouter is not configured.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest ask_the_data_agent\tests
```

## AI Judgment & Failure Modes

- SQL is restricted to a table allowlist, explicit columns, one SELECT/WITH statement, and an automatic 500-row limit.
- LLM SQL that violates the guardrails is rejected; the app also has deterministic fallbacks.
- Refund reversals ending in `-R` or `-r` must not be counted as original orders. Existing cleaned tables and
  unit-economics outputs should be used rather than summing both original and reversal rows.
- The experiment summary is ITT evidence. It does not prove individual causal behavior in the slider.
- The simulator is illustrative, not causal. It does not model demand elasticity, conversion, churn, refunds,
  seasonality, or changing rider availability.
