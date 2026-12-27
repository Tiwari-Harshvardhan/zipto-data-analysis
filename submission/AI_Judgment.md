# AI judgment

AI assistance was used to develop and debug the Ask the Data application and to help prepare analytical SQL, interpretation and submission documentation. Its outputs require independent checking.

## Verification

The pandas and DuckDB calculations were compared for all 12 questions. The audit rebuilt raw deduplication, timestamp conversion, refund links and test exclusions. Financial checks recomputed order-level contribution from the cost sheet and hourly rider schedule, and compared the store-night calendar and city, hour, store and daypart aggregates with saved outputs. The experiment notebook was rerun with its seeded bootstrap and compared with saved results. Pre-treatment balance and an exploratory endpoint test were calculated separately.

## A specific failure

When asked about stopping night orders at negative-margin Hyderabad stores, the agent asked the user to identify the store-level table, then repeated the question even after the user named cm_by_store_night.csv. The relevant source was already in the project. The response failed to discover and use the available store-grain evidence. The likely issue was missing or poorly selected schema context, although the screenshots alone cannot establish the model's internal cause. The application now catalogs available files and supplies matching schemas and dataset guidance to the analyst. Discovery still depends on the model selecting appropriate evidence.

An independent calculation uses the Hyderabad rows of the store-night output. Their after-fixed contribution totals −₹276,700.42, while contribution before fixed costs is ₹238,499.58 and fixed costs are ₹515,200. These values reconcile to the city output. Closing all such stores would only save the assumed avoidable share of fixed costs. The historical arithmetic alone cannot establish customer redistribution or causal demand effects.

The agent can also encounter provider failures or incomplete queries. Inspect its source and SQL evidence, and use the deterministic analytical outputs for consequential decisions.
