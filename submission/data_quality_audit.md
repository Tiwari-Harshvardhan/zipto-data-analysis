# Data quality audit

Counts are computed from the raw and processed CSVs. Raw row counts, distinct IDs and exclusions have different units and can overlap.

| Measure | Value |
|---|---:|
| Raw transaction rows | 340,249 |
| Exact duplicate rows before city normalization | 1,133 |
| Rows after city normalization and exact deduplication | 338,094 |
| Exact duplicates after city normalization | 2,155 |
| Conflicting original rows removed by order ID | 1,497 |
| Total duplicate rows removed | 3,652 |
| Raw rows marked test | 917 |
| Raw refund rows | 10,128 |
| Raw refunded GMV absolute | 3,414,789.14 |
| Deduplicated rows marked test | 904 |
| Rows after original-ID deduplication, refunds retained | 336,597 |
| Test rows after original-ID deduplication | 900 |
| Non-test cancelled originals | 8,661 |
| Deduplicated non-test refund rows | 10,055 |
| Valid delivered orders | 316,981 |
| Final cleaned analytical orders | 316,981 |
| Raw UTC Z rows | 102,224 |
| Raw naive timestamp rows | 238,025 |
| Raw duplicate order IDs (distinct IDs) | 3,702 |
| Conflicting order IDs after normalized exact deduplication | 1,547 |
| Matched refund rows | 10,055 |
| Unmatched refund rows | 0 |
| Refunded GMV absolute, deduplicated non-test | 3,390,392.50 |
| Cleaned linked refunded GMV | 3,390,392.50 |
| Post-launch delivered orders | 173,726 |
| Post-launch night orders | 29,343 |

## City normalization

| Original spelling | Normalized city | Rows |
|---|---|---:|
| 'BLR' | Bengaluru | 11,501 |
| 'Bangalore' | Bengaluru | 11,578 |
| 'Bengaluru' | Bengaluru | 80,300 |
| 'Bombay' | Mumbai | 15,687 |
| 'Gurgaon' | Gurugram | 9,228 |
| 'Gurugram' | Gurugram | 42,640 |
| 'Hyd' | Hyderabad | 9,035 |
| 'Hyderabad' | Hyderabad | 42,111 |
| 'Mumbai' | Mumbai | 72,839 |
| 'bengaluru ' | Bengaluru | 11,624 |
| 'gurugram' | Gurugram | 9,088 |
| 'hyderabad ' | Hyderabad | 9,041 |
| 'mumbai' | Mumbai | 15,577 |

### Normalized city totals

| City | Raw rows after normalization |
|---|---:|
| Bengaluru | 115,003 |
| Mumbai | 104,103 |
| Gurugram | 60,956 |
| Hyderabad | 60,187 |

## Timestamp source split

| Source | UTC Z | Naive |
|---|---:|---:|
| app | 0 | 238,025 |
| legacy_pos | 102,224 | 0 |

## Method and reconciliation

Normalize city spelling, then remove identical rows across all original columns. An order ID appearing twice is not necessarily an identical row. After exact deduplication, the EDA retains one original per order ID, sorting by raw timestamp ascending and then by completeness descending. The total removed includes these conflicting originals. Repeated refund IDs can represent separate reversal rows and are retained after exact deduplication. Refund IDs retain a -R or -r suffix in raw records. Strip that suffix to link reversals to the original order ID. Only non-test DELIVERED rows with nonnegative GMV enter the order table. Non-test REFUNDED rows with negative GMV are linked separately and never counted as deliveries.

The timestamp source split supports the dataset convention that naive timestamps are already local IST. Z timestamps explicitly denote UTC and are converted to Asia/Kolkata before deriving date and hour. The script verifies every cleaned timestamp, hour and night flag. Launch is 28 September 2026 at 00:00 IST, and night is [00:00, 04:00) IST.

Net GMV adds the signed refund to original GMV. The economics model reverses goods margin on the signed refund and discount, while retaining original delivery fees and incurred rider and packaging costs. Refund and test exclusions are applied after deduplication, so raw test counts and duplicate counts must not be added as disjoint exclusions.

Rebuild with python scripts/build_submission_data.py from the repository root.
