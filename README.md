# AutoMIS Copilot 2.0 — React + FastAPI

A local-first Sales MIS workspace. This version replaces the Streamlit UI with a React/Vite frontend and a FastAPI backend while reusing the original `automis` Python processing modules.

## Features
- CSV, XLSX and XLS upload (up to 200 MB)
- Data profiling, column quality, exact duplicate and IQR outlier checks
- Approval-based cleaning on a working copy; original upload is retained
- Rule-based sales KPIs, region/category aggregation and monthly trend
- Excel workbook, cleaned CSV and detailed Microsoft Word (.docx) business report export
- Responsive dark-theme dashboard with animated overview and monthly sales trend chart
- No external AI API key required

## Requirements
- Windows 10/11
- Python 3.10+
- Node.js 20.19+ or 22.12+ recommended
- VS Code

## Run on Windows

### 1. Backend (terminal 1)
Open the `AutoMIS_Copilot_2.0` folder in VS Code, then:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Backend health check: `http://127.0.0.1:8000/api/health`
API docs: `http://127.0.0.1:8000/docs`

### 2. Frontend (terminal 2)
```powershell
cd frontend
npm install
npm run dev
```
Open the Vite URL printed in the terminal, normally `http://localhost:5173`.

## Project layout
```text
AutoMIS_Copilot_2.0/
├── automis/                    # Reused data-processing modules
├── backend/main.py             # FastAPI endpoints and in-memory sessions
├── backend/requirements.txt
├── frontend/                   # React + Vite UI
├── sample_data/
├── tests/                      # Original core tests
├── app_streamlit_backup.py     # Original Streamlit MVP entry point
└── README.md
```

## Notes and limitations
- This is a local development build. Backend datasets are held in process memory; restarting the backend clears active sessions.
- No authentication is implemented. Keep the API bound to localhost and do not expose it to a public network as-is.
- The current insights engine remains deterministic/rule-based; it is not a generative AI model. Word reports are generated locally with python-docx and include category, product profitability, regional and monthly analysis when matching columns are present.
- IQR outliers are review flags, not automatic data errors.
- `.xls` support is provided through `xlrd`.
- The frontend expects the API at `http://127.0.0.1:8000`.

## Original MVP
The original Streamlit application is preserved as `app_streamlit_backup.py`. Its modules, sample data and tests remain included.
