from __future__ import annotations
import pandas as pd


def clean_dataframe(df: pd.DataFrame, *, drop_duplicates: bool = False,
                    trim_text: bool = False, fill_numeric: str = "Keep missing",
                    fill_text: str = "Keep missing") -> tuple[pd.DataFrame, list[str]]:
    """Return a cleaned copy and a human-readable audit log."""
    out = df.copy(deep=True)
    log: list[str] = []
    if trim_text:
        text_cols = out.select_dtypes(include=["object", "string"]).columns
        changed = 0
        for col in text_cols:
            before = out[col].copy()
            out[col] = out[col].map(lambda x: x.strip() if isinstance(x, str) else x)
            changed += int((before.astype("string") != out[col].astype("string")).fillna(False).sum())
        log.append(f"Trimmed leading/trailing spaces in text fields ({changed} values changed).")
    if drop_duplicates:
        before = len(out)
        out = out.drop_duplicates().reset_index(drop=True)
        log.append(f"Removed {before - len(out)} duplicate rows.")
    if fill_numeric != "Keep missing":
        cols = out.select_dtypes(include="number").columns
        total = int(out[cols].isna().sum().sum()) if len(cols) else 0
        for col in cols:
            if fill_numeric == "Median" and out[col].notna().any():
                out[col] = out[col].fillna(out[col].median())
            elif fill_numeric == "Mean" and out[col].notna().any():
                out[col] = out[col].fillna(out[col].mean())
            elif fill_numeric == "Zero":
                out[col] = out[col].fillna(0)
        log.append(f"Filled {total} missing numeric cells using {fill_numeric.lower()} strategy.")
    if fill_text != "Keep missing":
        cols = out.select_dtypes(include=["object", "string", "category"]).columns
        total = int(out[cols].isna().sum().sum()) if len(cols) else 0
        for col in cols:
            if fill_text == "Mode" and out[col].notna().any():
                mode = out[col].mode(dropna=True)
                if not mode.empty:
                    out[col] = out[col].fillna(mode.iloc[0])
            elif fill_text == "Unknown":
                out[col] = out[col].fillna("Unknown")
        log.append(f"Filled {total} missing text cells using {fill_text.lower()} strategy.")
    if not log:
        log.append("No cleaning actions selected; dataset unchanged.")
    return out, log
