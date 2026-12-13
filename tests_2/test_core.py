import pandas as pd
from automis.profiling import profile_dataframe, column_quality, detect_iqr_outliers
from automis.cleaning import clean_dataframe
from automis.insights import build_sales_insights, build_product_profitability


def test_profile_and_cleaning():
    df = pd.DataFrame({"Sales": [10, 20, 20, None], "Region": [" North ", "South", "South", None]})
    p = profile_dataframe(df)
    assert p["rows"] == 4 and p["duplicates"] == 1 and p["missing_cells"] == 2
    cleaned, log = clean_dataframe(df, drop_duplicates=True, trim_text=True, fill_numeric="Median", fill_text="Unknown")
    assert len(cleaned) == 3
    assert cleaned["Sales"].isna().sum() == 0
    assert "North" in cleaned["Region"].values
    assert len(log) >= 3


def test_insights():
    df = pd.DataFrame({"Sales": [100, 200], "Region": ["East", "West"]})
    metrics, notes = build_sales_insights(df)
    assert metrics["Total sales"] == 300
    assert notes


def test_product_profitability_statuses():
    df = pd.DataFrame({
        "Product": ["A", "B", "C", "D"],
        "Sales": [200, 100, 100, 100],
        "Profit": [50, 10, -5, 0],
    })
    rows = {r["product"]: r for r in build_product_profitability(df)}
    assert rows["A"]["status"] == "HIGH PROFIT"
    assert rows["B"]["status"] == "LOW PROFIT"
    assert rows["C"]["status"] == "LOSS"
    assert rows["D"]["status"] == "BREAK-EVEN"


def test_profitability_derived_from_revenue_and_cost():
    df = pd.DataFrame({"Product": ["A", "B"], "Revenue": [100, 100], "Total Cost": [70, 110]})
    rows = {r["product"]: r for r in build_product_profitability(df)}
    assert rows["A"]["profit"] == 30
    assert rows["A"]["status"] == "HIGH PROFIT"
    assert rows["B"]["status"] == "LOSS"


def test_profitability_does_not_assume_revenue_is_profit():
    df = pd.DataFrame({"Product": ["A"], "Revenue": [100]})
    rows = build_product_profitability(df)
    assert rows[0]["status"] == "NOT AVAILABLE"
