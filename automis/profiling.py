from __future__ import annotations
import pandas as pd
import numpy as np


def profile_dataframe(df: pd.DataFrame) -> dict:
    rows, cols = df.shape
    missing_by_col = df.isna().sum()
    duplicate_count = int(df.duplicated().sum())
    numeric_cols = df.select_dtypes(include=np.number).columns.tolist()
    categorical_cols = df.select_dtypes(exclude=np.number).columns.tolist()
    return {
        "rows": rows,
        "columns": cols,
        "duplicates": duplicate_count,
        "missing_cells": int(missing_by_col.sum()),
        "missing_by_column": missing_by_col[missing_by_col > 0].sort_values(ascending=False),
        "numeric_columns": numeric_cols,
        "categorical_columns": categorical_cols,
        "memory_mb": round(df.memory_usage(deep=True).sum() / (1024**2), 3),
    }


def column_quality(df: pd.DataFrame) -> pd.DataFrame:
    total = max(len(df), 1)
    rows = []
    for col in df.columns:
        missing = int(df[col].isna().sum())
        unique = int(df[col].nunique(dropna=True))
        rows.append({
            "Column": str(col),
            "Data type": str(df[col].dtype),
            "Missing": missing,
            "Missing %": round(missing / total * 100, 2),
            "Unique values": unique,
        })
    return pd.DataFrame(rows)


def detect_iqr_outliers(df: pd.DataFrame) -> pd.DataFrame:
    results = []
    for col in df.select_dtypes(include=np.number).columns:
        series = df[col].dropna()
        if len(series) < 4:
            continue
        q1, q3 = series.quantile([0.25, 0.75])
        iqr = q3 - q1
        if iqr == 0:
            continue
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        count = int(((df[col] < lower) | (df[col] > upper)).sum())
        if count:
            results.append({"Column": str(col), "Outlier count": count,
                            "Lower bound": round(float(lower), 3),
                            "Upper bound": round(float(upper), 3)})
    return pd.DataFrame(results, columns=["Column", "Outlier count", "Lower bound", "Upper bound"])
