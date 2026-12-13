
from __future__ import annotations

import re
import pandas as pd


# ---------------------------------------------------------
# COLUMN DETECTION
# ---------------------------------------------------------

ROLE_WORDS = {
    "rep", "representative", "person", "agent",
    "executive", "manager", "employee", "staff",
    "name", "id", "code"
}


def _normalize_name(value) -> str:
    """Normalize column names for reliable matching."""
    return re.sub(
        r"[^a-z0-9]+",
        " ",
        str(value).lower()
    ).strip()


def _column_match_score(column, keywords) -> int:
    """Return a semantic matching score for a column."""

    name = _normalize_name(column)
    words = name.split()

    if not words:
        return 0

    # Exclude employee/representative fields from sales metrics.
    if "sales" in words:
        sales_index = words.index("sales")
        following_words = words[sales_index + 1:]

        if any(word in ROLE_WORDS for word in following_words):
            return 0

    best_score = 0

    for keyword in keywords:
        phrase = _normalize_name(keyword)

        if not phrase:
            continue

        pattern = r"\b" + re.escape(phrase) + r"\b"

        if re.search(pattern, name):
            score = len(phrase.split()) * 100 + len(phrase)

            # Prefer net sales over gross sales or generic sales.
            if phrase == "net sales":
                score += 500

            if phrase == "net revenue":
                score += 450

            if phrase == "net amount":
                score += 400

            best_score = max(best_score, score)

    return best_score


def guess_column(columns, keywords):
    """
    Detect a column using semantic matching.
    More specific column names receive higher priority.
    """

    best_column = None
    best_score = 0

    for column in columns:
        score = _column_match_score(column, keywords)

        if score > best_score:
            best_score = score
            best_column = column

    return best_column


# ---------------------------------------------------------
# NUMERIC DATA CONVERSION
# ---------------------------------------------------------

def _to_numeric_series(series: pd.Series) -> pd.Series:
    """
    Convert common numeric formats into numeric values.

    Supports:
    1200
    1,200
    ₹1,200
    $500
    (1200) as negative accounting value
    """

    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")

    values = series.astype("string").str.strip()

    # Convert accounting negatives: (1200) -> -1200
    values = values.str.replace(
        r"^\((.*)\)$",
        r"-\1",
        regex=True
    )

    # Remove currency symbols, commas and other text.
    values = values.str.replace(
        r"[^\d.\-+]",
        "",
        regex=True
    )

    values = values.replace("", pd.NA)

    return pd.to_numeric(values, errors="coerce")


def _find_numeric_column(df: pd.DataFrame, keywords):
    """Find the best matching column containing usable numeric data."""

    best_column = None
    best_score = 0

    for column in df.columns:
        score = _column_match_score(column, keywords)

        if score == 0:
            continue

        converted = _to_numeric_series(df[column])

        if converted.notna().sum() == 0:
            continue

        if score > best_score:
            best_score = score
            best_column = column

    return best_column


# ---------------------------------------------------------
# SALES INSIGHTS AND DASHBOARD KPIs
# ---------------------------------------------------------

def build_sales_insights(df: pd.DataFrame) -> tuple[dict, list[str]]:
    """Generate sales KPIs and business insights."""

    metrics = {}
    notes = []

    if not isinstance(df, pd.DataFrame):
        return metrics, ["Invalid dataset. Expected a pandas DataFrame."]

    if df.empty:
        return metrics, ["The uploaded dataset contains no records."]

    if len(df.columns) == 0:
        return metrics, ["The uploaded dataset contains no columns."]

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

    sales_col = _find_numeric_column(df, sales_keywords)

    date_col = guess_column(
        df.columns,
        ["order date", "invoice date", "transaction date", "date"]
    )

    category_col = guess_column(
        df.columns,
        ["category", "product category", "region", "product", "city", "branch"]
    )

    order_col = guess_column(
        df.columns,
        ["order id", "invoice id", "transaction id", "order number"]
    )

    if sales_col is not None:

        sales = _to_numeric_series(df[sales_col]).dropna()

        if not sales.empty:

            metrics["Total sales"] = float(sales.sum())
            metrics["Average transaction value"] = float(sales.mean())
            metrics["Highest transaction"] = float(sales.max())

            notes.append(
                f"Total {sales_col} is {sales.sum():,.2f} "
                f"across {len(sales):,} valid records."
            )

            if category_col:

                grouped_data = pd.DataFrame({
                    "category": df[category_col].fillna("Unknown").astype(str),
                    "sales": _to_numeric_series(df[sales_col])
                })

                grouped = (
                    grouped_data.groupby("category")["sales"]
                    .sum()
                    .sort_values(ascending=False)
                )

                if not grouped.empty:
                    notes.append(
                        f"Top {category_col}: {grouped.index[0]} "
                        f"({grouped.iloc[0]:,.2f} in {sales_col})."
                    )

            if date_col:

                dates = pd.to_datetime(
                    df[date_col],
                    errors="coerce"
                )

                valid = dates.notna()

                if valid.any():

                    monthly_data = pd.DataFrame({
                        "month": dates[valid].dt.to_period("M").astype(str),
                        "sales": _to_numeric_series(
                            df.loc[valid, sales_col]
                        )
                    })

                    monthly = (
                        monthly_data.groupby("month")["sales"]
                        .sum()
                        .sort_index()
                    )

                    if not monthly.empty:

                        best_month = monthly.idxmax()

                        notes.append(
                            f"Best month by {sales_col}: {best_month} "
                            f"({monthly.max():,.2f})."
                        )

        else:
            notes.append(
                f"Column '{sales_col}' was detected, "
                "but it contains no valid numeric values."
            )

    else:
        notes.append(
            "No usable numeric sales, revenue or amount column was detected. "
            "Check the column names and numeric formats."
        )

    if order_col:
        metrics["Unique orders"] = int(
            df[order_col].nunique(dropna=True)
        )

    return metrics, notes


# ---------------------------------------------------------
# PRODUCT PROFITABILITY
# ---------------------------------------------------------

def build_product_profitability(
    df: pd.DataFrame,
    high_profit_threshold: float = 20.0
) -> list[dict]:
    """
    Calculate product revenue, profit and profit margin.

    Profit is taken from an explicit profit column,
    or derived from revenue minus total cost.
    """

    if not isinstance(df, pd.DataFrame) or df.empty:
        return []

    product_col = guess_column(
        df.columns,
        ["product name", "product", "item name", "item", "sku"]
    )

    revenue_col = _find_numeric_column(
        df,
        [
            "net sales",
            "net revenue",
            "total sales",
            "gross sales",
            "revenue",
            "sales",
            "net amount",
            "amount",
        ]
    )

    profit_col = _find_numeric_column(
        df,
        ["net profit", "gross profit", "total profit", "profit"]
    )

    cost_col = _find_numeric_column(
        df,
        [
            "total cost",
            "cost amount",
            "cost of goods sold",
            "cogs",
            "total expense",
            "expenses",
        ]
    )

    if product_col is None:
        return []

    work = df.copy()

    work["_product_name"] = (
        work[product_col]
        .fillna("Unknown")
        .astype(str)
        .str.strip()
        .replace("", "Unknown")
    )

    if revenue_col is not None:
        work["_revenue"] = _to_numeric_series(work[revenue_col])
    else:
        work["_revenue"] = float("nan")

    if profit_col is not None:

        work["_profit"] = _to_numeric_series(work[profit_col])
        profit_source = str(profit_col)

    elif revenue_col is not None and cost_col is not None:

        work["_profit"] = (
            work["_revenue"]
            - _to_numeric_series(work[cost_col])
        )

        profit_source = (
            f"derived from {revenue_col} - {cost_col}"
        )

    else:

        work["_profit"] = float("nan")
        profit_source = None

    grouped = work.groupby(
        "_product_name",
        dropna=False
    ).agg(
        revenue=("_revenue", lambda x: x.sum(min_count=1)),
        profit=("_profit", lambda x: x.sum(min_count=1)),
        revenue_records=("_revenue", "count"),
        profit_records=("_profit", "count"),
    ).reset_index()

    result = []

    for _, row in grouped.iterrows():

        revenue = (
            float(row["revenue"])
            if row["revenue_records"] > 0
            else None
        )

        profit = (
            float(row["profit"])
            if row["profit_records"] > 0
            else None
        )

        margin = (
            profit / revenue * 100.0
            if profit is not None and revenue not in (None, 0)
            else None
        )

        if profit is None or margin is None:
            status = "NOT AVAILABLE"

        elif profit < 0:
            status = "LOSS"

        elif profit == 0:
            status = "BREAK-EVEN"

        elif margin >= high_profit_threshold:
            status = "HIGH PROFIT"

        else:
            status = "LOW PROFIT"

        result.append({
            "product": str(row["_product_name"]),
            "revenue": revenue,
            "profit": profit,
            "profit_margin": margin,
            "status": status,
            "profit_source": profit_source,
        })

    return sorted(
        result,
        key=lambda x: (
            x["profit"] is None,
            -(x["profit"] or 0)
        )
    )
