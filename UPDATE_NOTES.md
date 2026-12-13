# AutoMIS Copilot 2.0 — UI and Word Report Update

This update preserves the existing React + FastAPI structure and existing upload, profiling, cleaning, insight, Excel and CSV workflows.

## Included changes
- Removed the `SALES INTELLIGENCE` subtitle from the sidebar brand.
- Removed the bottom footer text from every page.
- Added subtle motion to the Overview page and KPI cards.
- Replaced the monthly sales area chart with a clearer month-by-month line chart and added it to Overview.
- Applied a complete dark visual theme in `frontend/src/styles.css`.
- Added a Word `.docx` export option in Export Reports.
- Word report includes executive summary, category-wise sales/profit, product profitability and loss-making products, regional performance, monthly trend, recommendations and cleaning audit trail when the required columns exist.

## Files changed
- `frontend/src/App.jsx`
- `frontend/src/styles.css`
- `backend/main.py`
- `backend/requirements.txt`
- `automis/reporting.py`
- `README.md`

## Run after replacing your project files
Backend terminal:
```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend terminal:
```powershell
cd frontend
npm install
npm run dev
```

The added Word report dependency (`python-docx`) is installed by the backend requirements command above.


## Product Profitability Analyzer update
- Added product-level profitability aggregation to the backend.
- Classification uses profit margin with a default HIGH PROFIT threshold of 20%:
  - HIGH PROFIT: margin >= 20%
  - LOW PROFIT: margin > 0% and < 20%
  - LOSS: profit < 0
  - BREAK-EVEN: profit = 0
  - NOT AVAILABLE: required profit/revenue information is unavailable.
- Profit uses an explicitly named profit field. If no profit field exists, it can be derived from revenue minus a clearly named total cost/COGS/total expense field.
- Revenue alone is never treated as profit.
- Added Product Profitability to the Overview page and a Product Profitability sheet to Excel export.
- Expanded the Word report with product revenue, profit/loss, margin, status, and status summary.
- Default threshold is currently 20%; future settings can make it configurable.
