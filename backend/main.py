
from __future__ import annotations

from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from uuid import uuid4
import sys

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import inspect, text

# -------------------------------------------------------
# PROJECT PATHS AND IMPORTS
# -------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import settings
from backend.database import Base, engine
from backend.models import User
from backend.auth_models import UserSession
from backend.auth_routes import router as auth_router

from automis.profiling import (
    profile_dataframe,
    column_quality,
    detect_iqr_outliers,
)

from automis.cleaning import clean_dataframe
from automis.universal_analytics import analyze_dataset

from automis.insights import (
    build_sales_insights,
    build_product_profitability,
    guess_column,
    _find_numeric_column,
    _to_numeric_series,
)

from automis.reporting import (
    make_excel_report,
    make_word_report,
)


# -------------------------------------------------------
# DATABASE INITIALIZATION
# -------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)

    # Safely add first_name column for existing databases
    user_columns = {
        column["name"]
        for column in inspect(engine).get_columns("users")
    }

    if "first_name" not in user_columns:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE users ADD COLUMN first_name VARCHAR(50)")
            )

    yield

# -------------------------------------------------------
# FASTAPI APPLICATION
# -------------------------------------------------------

app = FastAPI(
    title="AutoMIS Copilot API",
    version="2.0.0",
    description="Local-first MIS data analysis API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)

SESSIONS: dict[str, dict] = {}

MAX_UPLOAD = 200 * 1024 * 1024


# -------------------------------------------------------
# CLEANING OPTIONS
# -------------------------------------------------------

class CleaningOptions(BaseModel):
    drop_duplicates: bool = True
    trim_text: bool = True

    fill_numeric: str = Field(
        default="Keep missing",
        pattern="^(Keep missing|Median|Mean|Zero)$",
    )

    fill_text: str = Field(
        default="Keep missing",
        pattern="^(Keep missing|Mode|Unknown)$",
    )


# -------------------------------------------------------
# DATASET READER
# CSV: MULTIPLE ENCODINGS AND DELIMITERS
# EXCEL: XLSX AND XLS
# -------------------------------------------------------

def read_dataset(filename: str, content: bytes) -> pd.DataFrame:

    suffix = Path(filename).suffix.lower()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty.",
        )

    if suffix == ".csv":

        encodings = [
            "utf-8-sig",
            "utf-8",
            "cp1252",
            "latin-1",
        ]

        candidates = []

        for encoding in encodings:

            try:

                # Automatic delimiter detection
                df = pd.read_csv(
                    BytesIO(content),
                    encoding=encoding,
                    sep=None,
                    engine="python",
                )

                candidates.append(df)

                # Prefer a result with multiple columns
                if len(df.columns) > 1:
                    return df

            except Exception:
                pass

            # Standard comma-separated fallback
            try:

                df = pd.read_csv(
                    BytesIO(content),
                    encoding=encoding,
                    sep=",",
                )

                candidates.append(df)

                if len(df.columns) > 1:
                    return df

            except Exception:
                pass

            # Semicolon-separated fallback
            try:

                df = pd.read_csv(
                    BytesIO(content),
                    encoding=encoding,
                    sep=";",
                )

                candidates.append(df)

                if len(df.columns) > 1:
                    return df

            except Exception:
                pass

            # Tab-separated fallback
            try:

                df = pd.read_csv(
                    BytesIO(content),
                    encoding=encoding,
                    sep="\t",
                )

                candidates.append(df)

                if len(df.columns) > 1:
                    return df

            except Exception:
                pass

        if candidates:

            # Select the parse with the greatest number of columns
            return max(
                candidates,
                key=lambda frame: len(frame.columns),
            )

        raise HTTPException(
            status_code=400,
            detail=(
                "Could not read the CSV file. "
                "Check its encoding, delimiter and file structure."
            ),
        )

    if suffix in (".xlsx", ".xls"):

        try:

            return pd.read_excel(
                BytesIO(content),
                sheet_name=0,
            )

        except ImportError as exc:

            raise HTTPException(
                status_code=400,
                detail=(
                    "An Excel reading dependency is missing. "
                    "For XLSX install openpyxl; "
                    "for XLS install xlrd."
                ),
            ) from exc

        except Exception as exc:

            raise HTTPException(
                status_code=400,
                detail=f"Could not read the Excel file: {exc}",
            ) from exc

    raise HTTPException(
        status_code=400,
        detail="Supported formats are CSV, XLSX and XLS.",
    )


# -------------------------------------------------------
# DATA PROFILE SERIALIZATION
# -------------------------------------------------------

def serialise_profile(df: pd.DataFrame) -> dict:

    p = profile_dataframe(df)

    return {
        "rows": p["rows"],
        "columns": p["columns"],
        "duplicates": p["duplicates"],
        "missing_cells": p["missing_cells"],
        "numeric_columns": p["numeric_columns"],
        "categorical_columns": p["categorical_columns"],
        "memory_mb": p["memory_mb"],
    }


# -------------------------------------------------------
# DATAFRAME TO JSON-SAFE RECORDS
# -------------------------------------------------------

def records(
    df: pd.DataFrame,
    limit: int = 100,
) -> list[dict]:

    preview = df.head(limit).copy()

    safe = (
        preview
        .astype(object)
        .where(pd.notna(preview), None)
    )

    return safe.to_dict(orient="records")


# -------------------------------------------------------
# CENTRAL DATASET PAYLOAD
# -------------------------------------------------------

def dataset_payload(session: dict) -> dict:

    raw = session["raw"]
    working = session["working"]

    # ---------------------------------------------------
    # 1. ORIGINAL DATASET PROFILE
    # ---------------------------------------------------

    original_profile = serialise_profile(raw)

    original_quality = (
        column_quality(raw)
        .to_dict(orient="records")
    )

    original_outliers = (
        detect_iqr_outliers(raw)
        .to_dict(orient="records")
    )

    # ---------------------------------------------------
    # 2. WORKING DATASET PROFILE
    # ---------------------------------------------------

    working_profile = serialise_profile(working)

    working_quality = (
        column_quality(working)
        .to_dict(orient="records")
    )

    working_outliers = (
        detect_iqr_outliers(working)
        .to_dict(orient="records")
    )

    # ---------------------------------------------------
    # 3. BUSINESS INSIGHTS AND KPI
    # ---------------------------------------------------

    metrics, notes = build_sales_insights(working)
    universal_analytics = analyze_dataset(working)

    sales_keywords = [
        "net sales",
        "net revenue",
        "net amount",
        "total sales",
        "gross sales",
        "total revenue",
        "revenue",
        "sales",
        "amount",
    ]

    sales_col = _find_numeric_column(
        working,
        sales_keywords,
    )

    category_col = guess_column(
        working.columns,
        [
            "category",
            "product category",
            "region",
            "product",
            "city",
            "branch",
        ],
    )

    date_col = guess_column(
        working.columns,
        [
            "order date",
            "invoice date",
            "transaction date",
            "date",
        ],
    )

    region_data = []
    monthly_data = []

    # ---------------------------------------------------
    # 4. CONVERT SALES TO NUMERIC VALUES
    # ---------------------------------------------------

    if sales_col:

        sales_values = _to_numeric_series(
            working[sales_col]
        )

        # Keep the original dataframe unchanged.
        sales_values = pd.to_numeric(
            sales_values,
            errors="coerce",
        )

        # ------------------------------------------------
        # 5. CATEGORY / REGION CHART
        # ------------------------------------------------

        if category_col:

            category_values = (
                working[category_col]
                .astype("string")
                .str.strip()
                .replace("", pd.NA)
                .fillna("Unknown")
            )

            category_frame = pd.DataFrame(
                {
                    "category": category_values,
                    "sales": sales_values,
                },
                index=working.index,
            )

            category_frame = category_frame.dropna(
                subset=["sales"]
            )

            if not category_frame.empty:

                grouped = (
                    category_frame
                    .groupby("category")["sales"]
                    .sum(min_count=1)
                    .dropna()
                    .sort_values(ascending=False)
                    .head(12)
                )

                region_data = [
                    {
                        "name": str(key),
                        "sales": float(value),
                    }
                    for key, value in grouped.items()
                    if pd.notna(value)
                ]

        # ------------------------------------------------
        # 6. MONTHLY SALES CHART
        # ------------------------------------------------

        if date_col:

            dates = pd.to_datetime(
                working[date_col],
                errors="coerce",
            )

            monthly_frame = pd.DataFrame(
                {
                    "month": dates.dt.to_period("M").astype("string"),
                    "sales": sales_values,
                },
                index=working.index,
            )

            monthly_frame = monthly_frame.dropna(
                subset=["month", "sales"]
            )

            if not monthly_frame.empty:

                monthly = (
                    monthly_frame
                    .groupby("month")["sales"]
                    .sum(min_count=1)
                    .dropna()
                    .sort_index()
                )

                monthly_data = [
                    {
                        "month": str(key),
                        "sales": float(value),
                    }
                    for key, value in monthly.items()
                    if pd.notna(value)
                ]

    # ---------------------------------------------------
    # 7. PRODUCT PROFITABILITY
    # ---------------------------------------------------

    product_profitability = build_product_profitability(
        working
    )
    
    # ---------------------------------------------------
    # 8. COMPLETE API RESPONSE
    # ---------------------------------------------------

    return {

        "session_id": session["id"],

        "filename": session["filename"],

        # Original dataset information
        "profile": original_profile,
        "quality": original_quality,
        "outliers": original_outliers,
        "preview": records(raw),

        "original_profile": original_profile,
        "original_quality": original_quality,
        "original_outliers": original_outliers,

        # Current working dataset information
        "working_profile": working_profile,
        "working_quality": working_quality,
        "working_outliers": working_outliers,
        "cleaned_preview": records(working),

       # Business analytics
        "metrics": metrics,
        "insights": notes,
        "region_data": region_data,
        "monthly_data": monthly_data,
        "universal_analytics": universal_analytics,

        # Product profitability
        "product_profitability": product_profitability,

        # Cleaning history
        "audit_log": session["audit_log"],
        "cleaning_applied": session["cleaning_applied"],
    }


# -------------------------------------------------------
# HEALTH CHECK
# -------------------------------------------------------

@app.get("/api/health")
def health():

    return {
        "status": "ok",
        "app": "AutoMIS Copilot API",
        "version": "2.0.0",
    }


# -------------------------------------------------------
# UPLOAD DATASET
# -------------------------------------------------------

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):

    content = await file.read()

    if len(content) > MAX_UPLOAD:

        raise HTTPException(
            status_code=413,
            detail="Maximum upload size is 200 MB.",
        )

    df = read_dataset(
        file.filename or "upload.csv",
        content,
    )

    if df.empty:

        raise HTTPException(
            status_code=400,
            detail="The uploaded file has no data rows.",
        )

    sid = str(uuid4())

    session = {
        "id": sid,
        "filename": file.filename or "dataset",
        "raw": df.copy(deep=True),
        "working": df.copy(deep=True),
        "audit_log": [
            "Dataset uploaded and profiled."
        ],
        "cleaning_applied": False,
    }

    SESSIONS[sid] = session

    return dataset_payload(session)


# -------------------------------------------------------
# LOAD SAMPLE DATASET
# -------------------------------------------------------

@app.post("/api/sample")
def load_sample():

    path = ROOT / "sample_data" / "sales_mis_sample.csv"

    if not path.exists():

        raise HTTPException(
            status_code=404,
            detail="Sample dataset is missing.",
        )

    try:

        df = read_dataset(
            path.name,
            path.read_bytes(),
        )

    except HTTPException:
        raise

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=f"Could not load sample dataset: {exc}",
        ) from exc

    if df.empty:

        raise HTTPException(
            status_code=400,
            detail="The sample dataset has no data rows.",
        )

    sid = str(uuid4())

    session = {
        "id": sid,
        "filename": path.name,
        "raw": df.copy(deep=True),
        "working": df.copy(deep=True),
        "audit_log": [
            "Included sample sales dataset loaded."
        ],
        "cleaning_applied": False,
    }

    SESSIONS[sid] = session

    return dataset_payload(session)


# -------------------------------------------------------
# GET DATASET
# -------------------------------------------------------

@app.get("/api/dataset/{session_id}")
def get_dataset(session_id: str):

    session = SESSIONS.get(session_id)

    if not session:

        raise HTTPException(
            status_code=404,
            detail=(
                "Session expired or not found. "
                "Please upload the file again."
            ),
        )

    return dataset_payload(session)


# -------------------------------------------------------
# APPLY APPROVED CLEANING
# -------------------------------------------------------

@app.post("/api/clean/{session_id}")
def apply_cleaning(
    session_id: str,
    options: CleaningOptions,
):

    session = SESSIONS.get(session_id)

    if not session:

        raise HTTPException(
            status_code=404,
            detail="Session expired or not found.",
        )

    cleaned, log = clean_dataframe(
        session["raw"],
        drop_duplicates=options.drop_duplicates,
        trim_text=options.trim_text,
        fill_numeric=options.fill_numeric,
        fill_text=options.fill_text,
    )

    session["working"] = cleaned

    session["audit_log"] = [
        "Cleaning applied to a working copy; original upload retained.",
        *log,
    ]

    session["cleaning_applied"] = True

    return dataset_payload(session)


# -------------------------------------------------------
# EXPORT EXCEL MANAGEMENT REPORT
# -------------------------------------------------------

@app.get("/api/export/{session_id}")
def export_report(session_id: str):

    session = SESSIONS.get(session_id)

    if not session:

        raise HTTPException(
            status_code=404,
            detail="Session expired or not found.",
        )

    df = session["working"]

    quality = column_quality(df)

    report = make_excel_report(
        df,
        quality,
        session["audit_log"],
    )

    return StreamingResponse(
        BytesIO(report),
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition":
            "attachment; filename=AutoMIS_Copilot_MIS_Report.xlsx"
        },
    )


# -------------------------------------------------------
# EXPORT CLEANED CSV
# -------------------------------------------------------

@app.get("/api/export-csv/{session_id}")
def export_csv(session_id: str):

    session = SESSIONS.get(session_id)

    if not session:

        raise HTTPException(
            status_code=404,
            detail="Session expired or not found.",
        )

    data = (
        session["working"]
        .to_csv(index=False)
        .encode("utf-8-sig")
    )

    return StreamingResponse(
        BytesIO(data),
        media_type="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=AutoMIS_Copilot_Cleaned_Data.csv"
        },
    )


# -------------------------------------------------------
# EXPORT WORD BUSINESS REPORT
# -------------------------------------------------------

@app.get("/api/export-word/{session_id}")
def export_word_report(session_id: str):

    session = SESSIONS.get(session_id)

    if not session:

        raise HTTPException(
            status_code=404,
            detail="Session expired or not found.",
        )

    try:

        report = make_word_report(
            session["working"],
            session["audit_log"],
            session["filename"],
        )

    except RuntimeError as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )

    return StreamingResponse(
        BytesIO(report),
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),
        headers={
            "Content-Disposition":
            "attachment; filename=AutoMIS_Copilot_Business_Report.docx"
        },
    )
