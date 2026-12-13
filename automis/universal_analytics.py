
import re
import pandas as pd


# =========================================================
# AUTOMIS COPILOT - UNIVERSAL ANALYTICS ENGINE V2
# =========================================================

COLUMN_PATTERNS = {
    "revenue": [
        "total_revenue", "revenue", "total_sales",
        "sales_amount", "sales", "total_income",
        "income", "turnover", "total_amount"
    ],
    "profit": [
        "net_profit", "gross_profit", "profit",
        "earnings"
    ],
    "cost": [
        "total_cost", "purchase_cost", "cost",
        "expenses", "expense"
    ],
    "order": [
        "order_id", "invoice_id",
        "transaction_id", "booking_id"
    ],
    "date": [
        "order_date", "transaction_date",
        "invoice_date", "date", "joining_date"
    ],
    "product": [
        "product_name", "product",
        "item_name", "item", "sku"
    ],
    "category": [
        "product_category", "category",
        "department", "business_unit"
    ],
    "region": [
        "region", "location", "city",
        "branch", "country"
    ],
    "employee": [
        "employee_id", "employee_name",
        "staff_id", "staff_name"
    ],
    "salary": [
        "monthly_salary", "annual_salary",
        "salary", "wage", "compensation"
    ],
    "status": [
        "attendance_status", "employment_status",
        "status"
    ],
    "stock": [
        "units_in_stock", "stock_quantity",
        "stock", "quantity", "inventory"
    ],
    "price": [
        "unit_price", "selling_price",
        "price"
    ],
    "attendance": [
        "attendance", "present", "absent"
    ],
    "spend": [
        "marketing_spend", "ad_spend",
        "campaign_cost", "spend"
    ],
    "leads": [
        "lead_count", "leads", "prospects"
    ],
    "conversions": [
        "conversion_count", "conversions",
        "converted", "purchases"
    ],
}


# ---------------------------------------------------------
# COLUMN UTILITIES
# ---------------------------------------------------------

def normalize_column(name):
    return re.sub(
        r"[^a-z0-9]+",
        "_",
        str(name).lower()
    ).strip("_")


def find_column(df, role):
    """
    Detect a column using exact matches first,
    followed by conservative partial matches.
    """

    patterns = COLUMN_PATTERNS.get(role, [])

    normalized = {
        column: normalize_column(column)
        for column in df.columns
    }

    # Exact matches have highest priority.
    for pattern in patterns:
        for original, clean in normalized.items():
            if clean == pattern:
                return original

    # Partial matches have lower priority.
    for pattern in patterns:
        for original, clean in normalized.items():
            if (
                clean.startswith(pattern + "_")
                or clean.endswith("_" + pattern)
            ):
                return original

    return None


def is_identifier_column(column):
    """
    Exclude identifier and contact columns
    from general numeric statistics.
    """

    name = normalize_column(column)

    identifiers = {
        "id",
        "phone",
        "mobile",
        "telephone",
        "zip",
        "zipcode",
        "postal_code",
        "pincode",
        "pin_code",
    }

    return (
        name in identifiers
        or name.endswith("_id")
        or name.endswith("_code")
    )


# ---------------------------------------------------------
# NUMERIC CONVERSION
# ---------------------------------------------------------

def numeric_series(series):
    """
    Convert common numeric formats into numeric values.

    Supports:
    - Currency symbols
    - Thousands separators
    - Accounting negatives
    - Percentage symbols
    """

    cleaned = series.astype("string").str.strip()

    # Convert accounting negatives: (1200) -> -1200
    accounting_negative = cleaned.str.match(r"^\(.*\)$", na=False)

    cleaned = cleaned.str.replace(
        r"^\((.*)\)$",
        r"\1",
        regex=True
    )

    cleaned = cleaned.str.replace(",", "", regex=False)

    cleaned = cleaned.str.replace(
        r"[₹$€£¥%]",
        "",
        regex=True
    )

    cleaned = cleaned.str.replace(
        r"\s+",
        "",
        regex=True
    )

    converted = pd.to_numeric(cleaned, errors="coerce")

    converted.loc[accounting_negative] = (
        -converted.loc[accounting_negative].abs()
    )

    return converted.replace(
        [float("inf"), float("-inf")],
        pd.NA
    )


def detect_numeric_columns(df):
    result = {}

    for column in df.columns:
        converted = numeric_series(df[column])

        if converted.notna().sum() > 0:
            result[column] = converted

    return result


# ---------------------------------------------------------
# SAFE CALCULATIONS
# ---------------------------------------------------------

def safe_number(value):
    try:
        if pd.isna(value):
            return 0

        return round(float(value), 2)

    except (TypeError, ValueError, OverflowError):
        return 0


def add_metric(metrics, label, value):
    metrics[label] = safe_number(value)


def unique_count(series):
    return int(series.nunique(dropna=True))


# ---------------------------------------------------------
# CHART BUILDER
# ---------------------------------------------------------

def build_chart(title, chart_type, data, x_key, y_key):

    if not data:
        return None

    return {
        "title": title,
        "type": chart_type,
        "data": data,
        "x_key": x_key,
        "y_key": y_key,
    }


def category_chart(
    df,
    category_column,
    value_column,
    numeric,
    title,
    limit=10
):
    """
    Build a category-wise chart using valid numeric values.
    """

    if not category_column or not value_column:
        return None

    if value_column not in numeric:
        return None

    grouped_data = pd.DataFrame({
        "category": df[category_column],
        "value": numeric[value_column],
    }).dropna()

    if grouped_data.empty:
        return None

    summary = (
        grouped_data.groupby("category")["value"]
        .sum()
        .sort_values(ascending=False)
        .head(limit)
    )

    chart_data = [
        {
            "category": str(category),
            "value": safe_number(value),
        }
        for category, value in summary.items()
    ]

    return build_chart(
        title,
        "bar",
        chart_data,
        "category",
        "value",
    )


# ---------------------------------------------------------
# DATASET CLASSIFICATION
# ---------------------------------------------------------


def classify_dataset(df):

    columns = [
        normalize_column(column)
        for column in df.columns
    ]

    def has_any(words):
        return any(
            word in column
            for column in columns
            for word in words
        )

    # 1. Marketing
    if has_any([
        "ad_spend", "campaign",
        "impressions", "clicks", "leads"
    ]):
        return "marketing"

    # 2. Attendance
    if has_any([
        "attendance", "present",
        "absent", "check_in", "check_out"
    ]):
        return "attendance"

    # 3. Finance - check before HR
    if has_any([
        "expense", "income",
        "balance", "account"
    ]):
        return "finance"

    # 4. HR - department alone is not sufficient
    if has_any([
        "employee", "staff",
        "salary", "designation",
        "joining_date", "performance_rating"
    ]):
        return "hr"

    # 5. Inventory
    if has_any([
        "stock", "inventory",
        "warehouse", "reorder", "sku"
    ]):
        return "inventory"

    # 6. Operations
    if has_any([
        "production", "delivery",
        "shipment", "machine", "downtime"
    ]):
        return "operations"

    # 7. Sales
    if has_any([
        "revenue", "sales",
        "order", "invoice", "product"
    ]):
        return "sales"

    return "generic"


# ---------------------------------------------------------
# MAIN UNIVERSAL ANALYTICS FUNCTION
# ---------------------------------------------------------s

def analyze_dataset(df):

    if df is None or df.empty:

        return {
            "dataset_type": "generic",
            "dataset_label": "Empty Dataset",
            "metrics": {
                "Total Records": 0,
                "Total Columns": 0,
            },
            "charts": [],
            "insights": [
                "Upload a dataset containing records to begin analysis."
            ],
            "detected_columns": {},
        }

    working = df.copy()

    dataset_type = classify_dataset(working)

    numeric = detect_numeric_columns(working)

    metrics = {}
    charts = []
    insights = []

    # -----------------------------------------------------
    # GENERAL DATA QUALITY
    # -----------------------------------------------------

    row_count = len(working)
    column_count = len(working.columns)

    missing_cells = int(
        working.isna().sum().sum()
    )

    duplicate_rows = int(
        working.duplicated().sum()
    )

    add_metric(metrics, "Total Records", row_count)
    add_metric(metrics, "Total Columns", column_count)
    add_metric(metrics, "Missing Cells", missing_cells)
    add_metric(metrics, "Duplicate Rows", duplicate_rows)

    # -----------------------------------------------------
    # COLUMN DETECTION
    # -----------------------------------------------------

    detected = {
        role: find_column(working, role)
        for role in COLUMN_PATTERNS
    }

    # -----------------------------------------------------
    # SALES ANALYTICS
    # -----------------------------------------------------

    if dataset_type == "sales":

        revenue_col = detected["revenue"]
        profit_col = detected["profit"]
        cost_col = detected["cost"]
        order_col = detected["order"]

        if revenue_col and revenue_col in numeric:

            revenue = numeric[revenue_col].dropna()

            add_metric(
                metrics,
                "Total Revenue",
                revenue.sum()
            )

            add_metric(
                metrics,
                "Average Transaction Value",
                revenue.mean()
            )

            insights.append(
                f"Total revenue is {safe_number(revenue.sum())}."
            )

        if profit_col and profit_col in numeric:

            add_metric(
                metrics,
                "Total Profit",
                numeric[profit_col].sum()
            )

        elif (
            revenue_col
            and cost_col
            and revenue_col in numeric
            and cost_col in numeric
        ):

            profit_values = (
                numeric[revenue_col] - numeric[cost_col]
            )

            add_metric(
                metrics,
                "Total Profit",
                profit_values.sum()
            )

            insights.append(
                "Profit was calculated as revenue minus cost."
            )

        if order_col:

            add_metric(
                metrics,
                "Unique Orders",
                unique_count(working[order_col])
            )

        category_col = (
            detected["category"]
            or detected["product"]
        )

        chart = category_chart(
            working,
            category_col,
            revenue_col,
            numeric,
            "Revenue by Category"
        )

        if chart:
            charts.append(chart)

        region_col = detected["region"]

        region_chart = category_chart(
            working,
            region_col,
            revenue_col,
            numeric,
            "Revenue by Region"
        )

        if region_chart:
            charts.append(region_chart)

    # -----------------------------------------------------
    # HR ANALYTICS
    # -----------------------------------------------------

    elif dataset_type == "hr":

        employee_col = detected["employee"]
        salary_col = detected["salary"]
        department_col = detected["category"]

        if employee_col:

            add_metric(
                metrics,
                "Total Employees",
                unique_count(working[employee_col])
            )

        else:

            add_metric(
                metrics,
                "Employee Records",
                row_count
            )

        if salary_col and salary_col in numeric:

            salaries = numeric[salary_col].dropna()

            add_metric(
                metrics,
                "Average Salary",
                salaries.mean()
            )

            add_metric(
                metrics,
                "Total Salary",
                salaries.sum()
            )

        if department_col:

            add_metric(
                metrics,
                "Departments",
                unique_count(working[department_col])
            )

            counts = (
                working[department_col]
                .value_counts()
                .head(10)
            )

            charts.append(
                build_chart(
                    "Employees by Department",
                    "bar",
                    [
                        {
                            "category": str(key),
                            "value": int(value),
                        }
                        for key, value in counts.items()
                    ],
                    "category",
                    "value",
                )
            )

    # -----------------------------------------------------
    # INVENTORY ANALYTICS
    # -----------------------------------------------------

    elif dataset_type == "inventory":

        stock_col = detected["stock"]
        product_col = detected["product"]
        price_col = detected["price"]

        if product_col:

            add_metric(
                metrics,
                "Unique Products",
                unique_count(working[product_col])
            )

        if stock_col and stock_col in numeric:

            stock = numeric[stock_col].dropna()

            add_metric(
                metrics,
                "Total Stock Units",
                stock.sum()
            )

            add_metric(
                metrics,
                "Average Stock",
                stock.mean()
            )

            add_metric(
                metrics,
                "Zero Stock Items",
                (stock <= 0).sum()
            )

            if price_col and price_col in numeric:

                inventory_value = (
                    numeric[stock_col] * numeric[price_col]
                )

                add_metric(
                    metrics,
                    "Estimated Inventory Value",
                    inventory_value.sum()
                )

            if product_col:

                chart = category_chart(
                    working,
                    product_col,
                    stock_col,
                    numeric,
                    "Stock by Product"
                )

                if chart:
                    charts.append(chart)

    # -----------------------------------------------------
    # ATTENDANCE ANALYTICS
    # -----------------------------------------------------

    elif dataset_type == "attendance":

        status_col = detected["status"]

        if status_col:

            statuses = (
                working[status_col]
                .astype(str)
                .str.lower()
                .str.strip()
            )

            present = statuses.isin([
                "present", "p", "1", "yes", "attended"
            ]).sum()

            absent = statuses.isin([
                "absent", "a", "0", "no"
            ]).sum()

            add_metric(
                metrics,
                "Present Records",
                present
            )

            add_metric(
                metrics,
                "Absent Records",
                absent
            )

            known = present + absent

            if known > 0:

                add_metric(
                    metrics,
                    "Attendance Rate (%)",
                    present / known * 100
                )

            charts.append(
                build_chart(
                    "Attendance Status",
                    "bar",
                    [
                        {
                            "category": "Present",
                            "value": int(present),
                        },
                        {
                            "category": "Absent",
                            "value": int(absent),
                        },
                    ],
                    "category",
                    "value",
                )
            )

    # -----------------------------------------------------
    # FINANCE ANALYTICS
    # -----------------------------------------------------

    elif dataset_type == "finance":

        revenue_col = detected["revenue"]
        cost_col = detected["cost"]
        profit_col = detected["profit"]

        if revenue_col and revenue_col in numeric:

            add_metric(
                metrics,
                "Total Income",
                numeric[revenue_col].sum()
            )

        if cost_col and cost_col in numeric:

            add_metric(
                metrics,
                "Total Expenses",
                numeric[cost_col].sum()
            )

        if profit_col and profit_col in numeric:

            add_metric(
                metrics,
                "Net Profit",
                numeric[profit_col].sum()
            )

        elif (
            revenue_col
            and cost_col
            and revenue_col in numeric
            and cost_col in numeric
        ):

            balance = (
                numeric[revenue_col] - numeric[cost_col]
            )

            add_metric(
                metrics,
                "Calculated Net Balance",
                balance.sum()
            )

        financial_data = []

        for label, column in [
            ("Income", revenue_col),
            ("Expenses", cost_col),
            ("Profit", profit_col),
        ]:

            if column and column in numeric:

                financial_data.append({
                    "category": label,
                    "value": safe_number(numeric[column].sum()),
                })

        if financial_data:

            charts.append(
                build_chart(
                    "Financial Overview",
                    "bar",
                    financial_data,
                    "category",
                    "value",
                )
            )

    # -----------------------------------------------------
    # MARKETING ANALYTICS
    # -----------------------------------------------------

    elif dataset_type == "marketing":

        spend_col = detected["spend"]
        leads_col = detected["leads"]
        conversions_col = detected["conversions"]

        if spend_col and spend_col in numeric:

            add_metric(
                metrics,
                "Total Marketing Spend",
                numeric[spend_col].sum()
            )

        if leads_col and leads_col in numeric:

            add_metric(
                metrics,
                "Total Leads",
                numeric[leads_col].sum()
            )

        if conversions_col and conversions_col in numeric:

            conversions = numeric[conversions_col].sum()

            add_metric(
                metrics,
                "Total Conversions",
                conversions
            )

            if leads_col and leads_col in numeric:

                leads = numeric[leads_col].sum()

                if leads > 0:

                    add_metric(
                        metrics,
                        "Conversion Rate (%)",
                        conversions / leads * 100
                    )

        marketing_data = []

        for label, column in [
            ("Spend", spend_col),
            ("Leads", leads_col),
            ("Conversions", conversions_col),
        ]:

            if column and column in numeric:

                marketing_data.append({
                    "category": label,
                    "value": safe_number(numeric[column].sum()),
                })

        if marketing_data:

            charts.append(
                build_chart(
                    "Marketing Overview",
                    "bar",
                    marketing_data,
                    "category",
                    "value",
                )
            )

    # -----------------------------------------------------
    # OPERATIONS ANALYTICS
    # -----------------------------------------------------

    elif dataset_type == "operations":

        insights.append(
            "Operations dataset detected. "
            "General statistics are available; "
            "specialized operational KPIs require suitable columns."
        )

    # -----------------------------------------------------
    # GENERIC ANALYTICS
    # -----------------------------------------------------

    else:

        insights.append(
            "No specific business model was confidently identified. "
            "General dataset analytics will be displayed."
        )

    # -----------------------------------------------------
    # GENERAL NUMERIC INSIGHTS
    # -----------------------------------------------------

    for column, values in numeric.items():

        if is_identifier_column(column):
            continue

        valid_values = values.dropna()

        if not valid_values.empty:

            insights.append(
                f"{column}: average {safe_number(valid_values.mean())}, "
                f"minimum {safe_number(valid_values.min())}, "
                f"maximum {safe_number(valid_values.max())}."
            )

    # -----------------------------------------------------
    # DATA QUALITY INSIGHTS
    # -----------------------------------------------------

    if missing_cells:

        insights.append(
            f"The dataset contains {missing_cells} missing cells."
        )

    if duplicate_rows:

        insights.append(
            f"The dataset contains {duplicate_rows} duplicate rows."
        )

    if not missing_cells and not duplicate_rows:

        insights.append(
            "No missing cells or duplicate rows were detected."
        )

    # -----------------------------------------------------
    # DATASET LABELS
    # -----------------------------------------------------

    labels = {
        "sales": "Sales Analytics",
        "hr": "Human Resources Analytics",
        "inventory": "Inventory Analytics",
        "attendance": "Attendance Analytics",
        "finance": "Finance Analytics",
        "marketing": "Marketing Analytics",
        "operations": "Operations Analytics",
        "generic": "General Dataset Analytics",
    }

    # -----------------------------------------------------
    # FINAL RESPONSE
    # -----------------------------------------------------

    return {
        "dataset_type": dataset_type,

        "dataset_label": labels.get(
            dataset_type,
            "General Dataset Analytics"
        ),

        "metrics": metrics,

        "charts": [
            chart
            for chart in charts
            if chart is not None
        ],

        "insights": insights,

        "detected_columns": {
            role: (
                str(column)
                if column is not None
                else None
            )
            for role, column in detected.items()
        },
    }
