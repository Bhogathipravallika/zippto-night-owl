# Zippto Night Owl
Are late-night orders making or losing money?

- `analysis.py`: cleaning and the 12 queries (DuckDB SQL)
- `extra.py`: data quality, unit economics, experiment
- `report.py`: builds the report
- `app.py`: Streamlit dashboard, reads `dashboard_data/`

Run: put the dataset CSVs and cost_sheet.json in `data/`, then `pip install -r requirements.txt`, `python analysis.py`, `python extra.py`, `streamlit run app.py`.
