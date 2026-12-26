# Zippto CFO Intelligence

The Streamlit workspace provides a conversational analyst, saved conversations
and the existing scenario simulator. Analytical source files remain unchanged.

## Run

From the project root

```powershell
.\.venv\Scripts\python.exe -m pip install -r ask_the_data_agent\requirements.txt
streamlit run ask_the_data_agent/app.py
```

If Streamlit is not on PATH, use
`.\.venv\Scripts\python.exe -m streamlit run ask_the_data_agent/app.py`.

Set the OpenRouter values in `ask_the_data_agent/.env`. The example file
contains a placeholder for the API key. The configured model is
`openai/gpt-oss-20b` at `https://openrouter.ai/api/v1`. Without a key, the
workspace starts and explains that AI configuration is required.

## Analyst architecture

1. `catalog.py` discovers CSV and JSON files under the project’s raw,
   processed, cleaned and output directories. It records file paths, layer,
   schema, row counts, descriptions and candidate joins on matching ID
   columns. Candidate joins require checking the grain and meaning of the data.
2. `db.py` registers discovered sources in DuckDB. Names follow file stems;
   duplicate stems receive directory-qualified names. The catalog is refreshed
   when source files change. `dataset_inventory.json` is a generated snapshot
   and can be refreshed with `python ask_the_data_agent/catalog.py`.
3. `agent.py` asks the configured model for a compact analytical plan, then
   requests query or completion actions. Each query goes through the existing
   SQL validation and execution path. Results and execution feedback inform
   subsequent steps. The loop is bounded to five actions.
4. The final answer uses the returned query evidence. The interface exposes
   source names, columns, queries, assumptions, charts and CSV downloads.
5. Conversation history is saved in local SQLite. Relevant prior questions,
   answers, source names, assumptions and SQL are supplied for follow-ups.
   **New conversation** resets the active context by opening a new thread.

The analyst also receives `dataset_guide.md`, which describes the preferred
sources, their grain, lineage and calculation caveats. The catalog supplies a
summary of every dataset and detailed schemas for likely matches. The model
can request additional schemas when needed. Edit the guide to update business
guidance without changing the calculation code.

The local chat database defaults to
`ask_the_data_agent/data/chat_history.sqlite3`. Override it with
`ZIPTTO_CHAT_DB`. This is a shared workspace without individual accounts.

## Business interpretation

Night is 00:00–03:59 IST. Net revenue is 22% of GMV less discounts, plus
delivery fees. Subtract rider and packaging costs for contribution before
fixed costs. Night-enabled stores incur ₹2,300 per store-night, including
zero-order nights. Whether those costs disappear in a closure scenario is a
separate assumption. Some outputs include refund reversals and unallocated
costs, so check their definitions and grain before comparing totals.

## Night Operations Simulator

Open **Scenario Simulator** in the sidebar. The planning workspace includes
historical baselines, city scenarios, store closures, delivery fees, rider
costs, demand, break-even analysis and scenario comparison.

Historical orders come from the cleaned delivered-order file after launch.
The hourly rider schedule supplies rider rates. The store-night ledger supplies
fixed costs, including zero-order nights. The cost sheet supplies goods margin,
packaging and the default store-night cost. Select a city, period, store or hour
band where supported. Partial night bands receive an equal share of fixed
costs across the four night hours.

The published profitability outputs reconcile using these definitions

```text
Net revenue = goods margin × (GMV − discount − refunded GMV) + delivery fees
Before fixed costs = net revenue − rider costs − packaging costs
After fixed costs = before fixed costs − applicable night store costs
Break-even orders = fixed costs / positive contribution before fixed costs per order
```

Refunds reduce goods margin by the configured percentage of refunded GMV.
Daytime orders receive no night fixed cost. When a store closes, its variable
revenue and costs are removed and only the selected share of its fixed costs
is saved. Optional redistributed orders use the remaining stores’ observed
average variable economics.

Scenario volume and active-store count are independent inputs. Hourly mix and
refund GMV per order follow observed averages unless the mix is edited. Fee
response uses the user’s percentage order change per ₹5 increase, applied
linearly and floored at zero orders. Static mode keeps volume constant.
These calculations are scenarios, not causal forecasts. Previously inactive
stores without historical night data cannot be estimated from the ledger.

Save scenarios to the current Streamlit session and export the comparison CSV.
Saved rows include scope and assumptions. Compare matching scopes and periods.
The 30-day run rate scales the selected period’s average daily contribution.

Calculation modules are `financial_model.py`, `simulator_data.py` and
`scenario_model.py`. Plotly figures live in `simulator_charts.py` and the
Streamlit interface in `simulator.py`.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest ask_the_data_agent\tests\test_analyst.py ask_the_data_agent\tests\test_chat_store.py ask_the_data_agent\tests\test_frontend_sessions.py ask_the_data_agent\tests\test_simulator.py -q
```

The analyst tests use scripted model responses with actual project data. They
verify calculations and the orchestration of multiple queries. They do not
establish the live model’s ability to generate those queries.

An optional live test makes OpenRouter requests and may incur charges. Set
`RUN_OPENROUTER_INTEGRATION=1` and run
`python -m pytest ask_the_data_agent/tests/test_live_analyst.py` after configuring
the API key.

## Limitations

The model can select an incorrect metric or join. Inspect the evidence and
assumptions for important decisions. Result previews sent to the model are
limited to 60 rows per query, so aggregate in SQL for complete totals. Forecasts
and static scenarios depend on assumptions. Live model quality and availability
depend on the configured provider.
