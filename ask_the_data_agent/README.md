# Zippto CFO Intelligence

The Streamlit workspace includes Ask the Data, a scenario simulator, and a sidebar
for reopening and renaming conversations. Analytics source files remain read-only.
Chat history is stored separately in SQLite.

## Run

From the project root in PowerShell

```powershell
.\.venv\Scripts\python.exe -m pip install -r ask_the_data_agent\requirements.txt
.\.venv\Scripts\python.exe -m streamlit run ask_the_data_agent\app.py
```

For OpenRouter, copy `.env.example` to `.env` and configure the values locally.

```text
OPENROUTER_API_KEY=
OPENROUTER_MODEL=openai/gpt-oss-20b
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_HTTP_REFERER=
OPENROUTER_APP_TITLE=Zippto Night Owl Intelligence
```

Keep `.env` local. Without a key the sidebar reports that OpenRouter is not
configured. The simulator remains available.

## Conversations

Use **New conversation** to start a thread. The first question becomes its
title. Use **Rename current conversation** to change it. Selecting a thread
restores its messages, result tables, charts, and available query details.
The active thread is also reflected in the URL, so refreshing can reopen it.
Conversation context is rebuilt from that thread when asking a follow-up.

The default database is `ask_the_data_agent/data/chat_history.sqlite3`. It is
created on first use and excluded from Git. Set `ZIPTTO_CHAT_DB` to use another
file path. Back up the database to retain history. For hosted deployments, use
a persistent writable volume and arrange backups.

This is a shared local workspace. Anyone using the same database can see its
conversations. The app does not provide user accounts or per-user isolation.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest ask_the_data_agent\tests
```

The chat storage and frontend session tests use temporary databases and a
substitute response, so they do not need an OpenRouter request.

## Analysis notes

- The app uses existing cleaned tables and unit-economics outputs. Refund
  reversals ending in `-R` or `-r` should not count as original orders.
- The experiment summary is ITT evidence. It does not establish individual
  causal behavior in the slider.
- The simulator is illustrative and does not model demand elasticity,
  conversion, churn, refunds, seasonality, or changing rider availability.
