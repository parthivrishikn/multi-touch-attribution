# Multi-Touch Attribution Framework

A Multi-Touch Attribution (MTA) framework for digital marketing channel evaluation built with Python, Streamlit, and R.

**Course:** CSE3506 - Essentials of Data Analytics (Winter 2025-2026)  
**Team:** Ritika Subbaraj (22MIA1137), Jahnavi M (22MIA1047), K N Parthiv Rishi (22MIA1030)

## Project Structure

- `app.py` — Interactive Streamlit dashboard (Executive Summary, Channel Analytics, Model Comparison, Predictions & Budget, Data Explorer)
- `mta_models.py` — Attribution models (Heuristic: First-Touch, Last-Touch, Linear, Time-Decay; Logistic Regression; Graph-based PageRank / E-CLOG; MLP sequence proxy; Python Markov chain removal effect)
- `data_processor.py` — Preprocessing script that builds user-level paths and exports `journeys_for_r.csv`
- `markov_attribution.R` — R Markov chain attribution script (`channelAttribution`)
- `00_ingest_bq_data.R` – `06_final_report.R` — R pipeline scripts for ingestion, preprocessing, linear, time-decay, Markov chain, logistic regression, and final reporting
- `bq.csv` — Google Analytics BigQuery export dataset
- `journeys_for_r.csv` — Aggregated journey paths prepared for R

## Running the Dashboard

```bash
pip install streamlit pandas numpy plotly scikit-learn networkx
streamlit run app.py
```
