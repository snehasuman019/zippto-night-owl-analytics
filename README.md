# Zippto Night Owl: Are Late-Night Orders Making or Losing Money?

Production-quality analytics solution answering the 12 official business questions, modeling unit economics (with zero-order store-nights), evaluating the free-delivery A/B experiment (ITT + weekly novelty decay), and serving an interactive Streamlit dashboard.

## Project Structure

```text
zippto-night-owl-analytics/
├── app.py                        # Interactive Streamlit CFO Dashboard
├── src/
│   ├── cleaning.py               # Reproducible ETL & audit -> data/processed/zippto.db
│   ├── analysis.py               # 12 SQL answers, unit economics, experiment stats
│   ├── independent_audit.py      # Raw-to-DB independent verification audit
│   └── generate_pdfs.py          # Generates CFO Memo & full PDF report
├── sql/
│   └── questions.sql             # Exact SQLite queries for all 12 business questions
├── tests/
│   └── test_pipeline.py          # Automated data quality & reconciliation tests
├── reports/
│   ├── CFO_Memo_1Page.md         # Executive 1-page CFO decision memo (Markdown)
│   ├── CFO_Memo_1Page.pdf        # Executive 1-page CFO decision memo (1-page PDF)
│   ├── CFO_Report.md             # Full analytical report + AI verification log
│   └── CFO_Report.pdf            # Full analytical report PDF (10 pages, charts + SQL)
├── outputs/                      # Verified JSON & CSV summaries + final audit report
├── data/
│   ├── raw/                      # (gitignored) Raw Zippto Night Owl v1.1 CSV/JSON files
│   └── processed/                # (gitignored) Generated SQLite DB (168 MB)
├── requirements.txt
└── .gitignore
```

## Quickstart

```bash
pip install -r requirements.txt

# 1. Run reproducible cleaning pipeline
python src/cleaning.py

# 2. Run business analysis, unit economics & experiment statistics
python src/analysis.py

# 3. Verify all automated integrity tests
pytest -v

# 4. Launch interactive dashboard
streamlit run app.py
```

## Headline Findings

- **Clean Delivered Orders (16 weeks):** `316,981`
- **Night Share Since Launch (W9–W16):** `16.89%` (`29,343` / `173,726`)
- **Contribution Margin / Order (Night):** **`−₹21.52`** (56 launch nights) / **`−₹22.78`** (57 nights incl. Nov 23 spillover) vs **`+₹97.17` (Day)**
- **Worst City:** **Hyderabad** (`−₹52.14` 56d / `−₹53.96` 57d)
- **Free-Delivery Experiment (ITT):** `+14.85%` pooled lift (`p = 1.66e-10`), **decayed from `+36.57%` in Week 9 to `−0.03%` in Week 16 (`p = 0.994`)**, while eroding **`−₹24.73/order`** in contribution margin before fixed store costs.

## Data Sharing Note

Raw dataset files inside `data/raw/` are excluded via `.gitignore`. Confirm dataset sharing permissions before publishing to a public repository.
