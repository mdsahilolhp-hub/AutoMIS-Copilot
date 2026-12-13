
from __future__ import annotations

from io import BytesIO
import pandas as pd

from automis.insights import build_product_profitability


# ============================================================
# COMMON COLUMN DETECTION
# ============================================================

def _find_column(df: pd.DataFrame, keywords: list[str]):
    for keyword in keywords:
        for col in df.columns:
            name = str(col).lower().replace("_", " ").strip()
            if keyword.lower() in name:
                return col
    return None


def _get_profit_columns(df: pd.DataFrame):
    revenue_col = _find_column(
        df,
        ["net sales", "total sales", "sales", "revenue", "net amount", "amount"]
    )

    profit_col = None

    for col in df.columns:
        name = str(col).lower().replace("_", " ")

        if "margin" not in name and any(
            k in name for k in ["net profit", "gross profit", "profit"]
        ):
            profit_col = col
            break

    cost_col = _find_column(
        df,
        ["total cost", "cost amount", "total_cost", "cost"]
    )

    revenue = (
        pd.to_numeric(df[revenue_col], errors="coerce")
        if revenue_col is not None else None
    )

    if profit_col is not None:
        profit = pd.to_numeric(df[profit_col], errors="coerce")
    elif revenue is not None and cost_col is not None:
        cost = pd.to_numeric(df[cost_col], errors="coerce")
        profit = revenue - cost
    else:
        profit = None

    return revenue_col, revenue, profit_col, profit, cost_col


# ============================================================
# PROFITABILITY CLASSIFICATION
# ============================================================

def _profitability_status(revenue, profit, threshold=20.0):

    if profit is None or pd.isna(profit):
        return "NOT AVAILABLE"

    if profit < 0:
        return "LOSS"

    if profit == 0:
        return "BREAK-EVEN"

    if revenue is None or pd.isna(revenue) or revenue <= 0:
        return "NOT AVAILABLE"

    margin = (profit / revenue) * 100

    if margin >= threshold:
        return "HIGH PROFIT"

    return "LOW PROFIT"


def _overall_status(profit):

    if profit is None or pd.isna(profit):
        return "NOT AVAILABLE"

    if profit > 0:
        return "PROFITABLE"

    if profit < 0:
        return "LOSS-MAKING"

    return "BREAK-EVEN"


# ============================================================
# GROUP PERFORMANCE
# ============================================================

def _build_group_summary(df, group_col, revenue, profit):

    if group_col is None:
        return None

    if revenue is None and profit is None:
        return None

    data = pd.DataFrame({
        "Name": df[group_col].fillna("Unknown").astype(str)
    })

    if revenue is not None:
        data["Sales"] = revenue

    if profit is not None:
        data["Profit / Loss"] = profit

    aggregation = {
        col: "sum"
        for col in data.columns
        if col != "Name"
    }

    grouped = (
        data.groupby("Name", dropna=False)
        .agg(aggregation)
        .reset_index()
    )

    if "Sales" in grouped.columns:
        grouped = grouped.sort_values("Sales", ascending=False)

    if "Profit / Loss" in grouped.columns:
        grouped["Profitability Status"] = grouped.apply(
            lambda row: _profitability_status(
                row["Sales"] if "Sales" in row.index else None,
                row["Profit / Loss"]
            ),
            axis=1
        )

    return grouped


# ============================================================
# MONTHLY SALES TREND
# ============================================================

def _build_monthly_summary(df, date_col, revenue_col):

    if date_col is None or revenue_col is None:
        return None

    dates = pd.to_datetime(df[date_col], errors="coerce")
    sales = pd.to_numeric(df[revenue_col], errors="coerce")

    valid = dates.notna() & sales.notna()

    if not valid.any():
        return None

    monthly = pd.DataFrame({
        "Month": dates[valid].dt.to_period("M"),
        "Sales": sales[valid]
    })

    monthly = (
        monthly.groupby("Month", as_index=False)["Sales"]
        .sum()
        .sort_values("Month")
        .reset_index(drop=True)
    )

    monthly["Month"] = monthly["Month"].astype(str)

    statuses = []

    for index in range(len(monthly)):

        if index == 0:
            statuses.append("BASELINE")
            continue

        previous = monthly.loc[index - 1, "Sales"]
        current = monthly.loc[index, "Sales"]

        if current > previous:
            statuses.append("SALES INCREASED")
        elif current < previous:
            statuses.append("SALES DECREASED")
        else:
            statuses.append("NO CHANGE")

    monthly["Trend Status"] = statuses

    return monthly


# ============================================================
# STATUS COLORS
# ============================================================

STATUS_COLORS = {
    "HIGH PROFIT": ("C6EFCE", "006100"),
    "LOW PROFIT": ("DDEBF7", "1F4E78"),
    "LOSS": ("FFC7CE", "9C0006"),
    "BREAK-EVEN": ("E7E6E6", "666666"),
    "NOT AVAILABLE": ("E7E6E6", "666666"),
    "PROFITABLE": ("C6EFCE", "006100"),
    "LOSS-MAKING": ("FFC7CE", "9C0006"),
    "BASELINE": ("E7E6E6", "666666"),
    "SALES INCREASED": ("C6EFCE", "006100"),
    "SALES DECREASED": ("FFC7CE", "9C0006"),
    "NO CHANGE": ("E7E6E6", "666666")
}


# ============================================================
# EXCEL FORMATTING
# ============================================================

def _format_excel_workbook(workbook):

    from openpyxl.styles import Font, PatternFill, Alignment

    for ws in workbook.worksheets:

        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(
                fill_type="solid",
                fgColor="24476B"
            )
            cell.alignment = Alignment(
                horizontal="center",
                vertical="center"
            )

        for column in ws.columns:

            max_length = 0
            letter = column[0].column_letter

            for cell in column:
                if cell.value is not None:
                    max_length = max(
                        max_length,
                        len(str(cell.value))
                    )

            ws.column_dimensions[letter].width = min(
                max(max_length + 3, 12), 35
            )

        for row in ws.iter_rows(min_row=2):
            for cell in row:

                if isinstance(cell.value, str):
                    status = cell.value.upper()

                    if status in STATUS_COLORS:
                        bg, fg = STATUS_COLORS[status]

                        cell.fill = PatternFill(
                            fill_type="solid",
                            fgColor=bg
                        )

                        cell.font = Font(
                            bold=True,
                            color=fg
                        )


# ============================================================
# EXCEL REPORT
# ============================================================

def make_excel_report(
    df: pd.DataFrame,
    quality: pd.DataFrame,
    audit_log: list[str]
) -> bytes:

    buffer = BytesIO()

    revenue_col, revenue, profit_col, profit, cost_col = (
        _get_profit_columns(df)
    )

    category_col = _find_column(
        df, ["category", "product category", "segment"]
    )

    product_col = _find_column(
        df, ["product name", "product", "item", "sku"]
    )

    region_col = _find_column(
        df, ["region", "territory", "area", "branch"]
    )

    date_col = _find_column(
        df, ["order date", "invoice date", "date"]
    )

    category_data = _build_group_summary(
        df, category_col, revenue, profit
    )

    product_data = _build_group_summary(
        df, product_col, revenue, profit
    )

    regional_data = _build_group_summary(
        df, region_col, revenue, profit
    )

    monthly_data = _build_monthly_summary(
        df, date_col, revenue_col
    )

    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:

        df.to_excel(
            writer,
            sheet_name="Cleaned Data",
            index=False
        )

        quality.to_excel(
            writer,
            sheet_name="Data Quality",
            index=False
        )

        pd.DataFrame({
            "Cleaning audit": audit_log
        }).to_excel(
            writer,
            sheet_name="Audit Log",
            index=False
        )

        total_sales = (
            float(revenue.sum()) if revenue is not None else None
        )

        total_profit = (
            float(profit.sum()) if profit is not None else None
        )

        executive = pd.DataFrame([
            {"Metric": "Total Records", "Value": len(df)},
            {"Metric": "Total Sales", "Value": total_sales},
            {"Metric": "Total Profit / Loss", "Value": total_profit},
            {
                "Metric": "Overall Status",
                "Value": _overall_status(total_profit)
            }
        ])

        executive.to_excel(
            writer,
            sheet_name="Executive Summary",
            index=False
        )

        if category_data is not None:
            category_data.to_excel(
                writer,
                sheet_name="Category Performance",
                index=False
            )

        if product_data is not None:
            product_data.to_excel(
                writer,
                sheet_name="Product Sales",
                index=False
            )

        profitability = build_product_profitability(df)

        if profitability:
            pd.DataFrame(profitability).to_excel(
                writer,
                sheet_name="Product Profitability",
                index=False
            )

        if regional_data is not None:
            regional_data.to_excel(
                writer,
                sheet_name="Regional Performance",
                index=False
            )

        if monthly_data is not None:
            monthly_data.to_excel(
                writer,
                sheet_name="Monthly Sales Trend",
                index=False
            )

        _format_excel_workbook(writer.book)

    return buffer.getvalue()


# ============================================================
# WORD REPORT
# ============================================================

def make_word_report(
    df: pd.DataFrame,
    audit_log: list[str],
    source_name: str = "Dataset"
) -> bytes:

    try:
        from docx import Document
        from docx.shared import Inches, Pt, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

    except ImportError as exc:
        raise RuntimeError(
            "Word report support requires python-docx. "
            "Install backend requirements again."
        ) from exc

    doc = Document()

    section = doc.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)

    styles = doc.styles

    styles["Normal"].font.name = "Aptos"
    styles["Normal"].font.size = Pt(9)
    styles["Normal"].font.color.rgb = RGBColor(55, 65, 81)

    for style_name in ("Title", "Heading 1", "Heading 2"):
        styles[style_name].font.name = "Aptos Display"
        styles[style_name].font.color.rgb = RGBColor(32, 74, 135)

    # --------------------------------------------------------
    # REPORT TITLE
    # --------------------------------------------------------

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    run = title.add_run("AUTOMIS COPILOT")
    run.bold = True
    run.font.size = Pt(22)
    run.font.color.rgb = RGBColor(38, 99, 190)

    subtitle = doc.add_paragraph(
        "SALES PERFORMANCE & MANAGEMENT REPORT"
    )
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for run in subtitle.runs:
        run.bold = True
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor(100, 116, 139)

    doc.add_paragraph(
        f"Source file: {source_name} | "
        f"Records analysed: {len(df):,} | "
        f"Columns: {len(df.columns):,}"
    )

    # --------------------------------------------------------
    # DETECT COLUMNS
    # --------------------------------------------------------

    revenue_col, revenue, profit_col, profit, cost_col = (
        _get_profit_columns(df)
    )

    category_col = _find_column(
        df, ["category", "product category", "segment"]
    )

    product_col = _find_column(
        df, ["product name", "product", "item", "sku"]
    )

    region_col = _find_column(
        df, ["region", "territory", "area", "branch"]
    )

    date_col = _find_column(
        df, ["order date", "invoice date", "date"]
    )

    order_col = _find_column(
        df, ["order id", "invoice id", "transaction id"]
    )

    total_sales = (
        float(revenue.sum()) if revenue is not None else None
    )

    total_profit = (
        float(profit.sum()) if profit is not None else None
    )

    avg_sales = (
        float(revenue.mean())
        if revenue is not None and revenue.notna().any()
        else None
    )

    unique_orders = (
        int(df[order_col].nunique())
        if order_col is not None else None
    )

    def money(value):

        if value is None or pd.isna(value):
            return "Not available"

        return f"₹{value:,.2f}"

    # --------------------------------------------------------
    # STATUS CELL FORMATTING
    # --------------------------------------------------------

    def style_status_cell(cell, value):

        status = str(value).upper()

        if status not in STATUS_COLORS:
            return

        bg, fg = STATUS_COLORS[status]

        shading = OxmlElement("w:shd")
        shading.set(qn("w:fill"), bg)

        cell._tc.get_or_add_tcPr().append(shading)

        for paragraph in cell.paragraphs:
            for run in paragraph.runs:
                run.bold = True
                run.font.color.rgb = RGBColor.from_string(fg)

    # --------------------------------------------------------
    # IMPORTANT: WORD TABLE CREATION
    # Every table gets a visible header row.
    # --------------------------------------------------------

    def add_table(headers, rows):

        table = doc.add_table(
            rows=1,
            cols=len(headers)
        )

        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER

        # Visible blue header row
        for i, header in enumerate(headers):

            cell = table.rows[0].cells[i]
            cell.text = str(header)

            shading = OxmlElement("w:shd")
            shading.set(qn("w:fill"), "24476B")
            cell._tc.get_or_add_tcPr().append(shading)

            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.bold = True
                    run.font.size = Pt(9)
                    run.font.color.rgb = RGBColor(255, 255, 255)

        # Table data rows
        for row in rows:

            cells = table.add_row().cells

            for i, value in enumerate(row):

                cells[i].text = str(value)

                if headers[i] in (
                    "Status",
                    "Profitability Status",
                    "Trend Status",
                    "Overall Status"
                ):
                    style_status_cell(cells[i], value)

        return table

    # --------------------------------------------------------
    # 1. EXECUTIVE SUMMARY
    # --------------------------------------------------------

    doc.add_heading("1. Executive Summary", level=1)

    overall = _overall_status(total_profit)

    summary_rows = [
        ["Total Records", f"{len(df):,}"],
        ["Total Sales", money(total_sales)],
        ["Total Profit / Loss", money(total_profit)],
        ["Average Sales per Record", money(avg_sales)],
        [
            "Unique Orders",
            f"{unique_orders:,}"
            if unique_orders is not None else "Not detected"
        ],
        ["Overall Status", overall]
    ]

    add_table(["Metric", "Value"], summary_rows)

    if total_profit is not None:
        doc.add_paragraph(
            f"The analysed dataset is {overall.lower()}, "
            f"with a recorded or derived profit/loss of "
            f"{money(total_profit)}."
        )
    else:
        doc.add_paragraph(
            "Profitability could not be calculated because "
            "required profit or cost information was not detected."
        )

    # --------------------------------------------------------
    # GROUP TABLE HELPER
    # --------------------------------------------------------

    def add_group_table(heading, group_col, revenue_data, profit_data):

        grouped = _build_group_summary(
            df,
            group_col,
            revenue_data,
            profit_data
        )

        # Section heading is kept separately from table headings.
        doc.add_heading(heading, level=1)

        if grouped is None or grouped.empty:
            doc.add_paragraph(
                "Suitable columns or compatible numeric metrics "
                "were not found in this dataset."
            )
            return None

        headers = list(grouped.columns)
        rows = []

        for _, row in grouped.iterrows():

            values = []

            for col in headers:

                value = row[col]

                if col in ("Sales", "Profit / Loss"):
                    values.append(money(value))
                else:
                    values.append(value)

            rows.append(values)

        add_table(headers, rows)

        return grouped

    # --------------------------------------------------------
    # 2. CATEGORY PERFORMANCE
    # --------------------------------------------------------

    category_group = add_group_table(
        "2. Category-wise Performance",
        category_col,
        revenue,
        profit
    )

    # --------------------------------------------------------
    # 3. PRODUCT SALES
    # --------------------------------------------------------

    product_group = add_group_table(
        "3. Product Sales and Recorded Profit",
        product_col,
        revenue,
        profit
    )

    # --------------------------------------------------------
    # 4. PRODUCT PROFITABILITY
    # --------------------------------------------------------

    profitability = build_product_profitability(df)

    doc.add_heading(
        "4. Product Profitability Status",
        level=1
    )

    if profitability:

        doc.add_paragraph(
            "Product profitability is classified using product-level "
            "profit margin. HIGH PROFIT uses a default threshold of "
            "20%. LOSS and BREAK-EVEN are based on the sign of profit."
        )

        headers = [
            "Product",
            "Revenue",
            "Profit / Loss",
            "Profit Margin",
            "Status"
        ]

        rows = []

        for item in profitability:

            rows.append([
                item["product"],
                money(item["revenue"]),
                money(item["profit"]),
                (
                    f'{item["profit_margin"]:.2f}%'
                    if item["profit_margin"] is not None
                    else "Not available"
                ),
                item["status"]
            ])

        add_table(headers, rows)

        counts = pd.Series(
            [item["status"] for item in profitability]
        ).value_counts()

        doc.add_paragraph(
            "Product status summary: "
            + " | ".join(
                f"{key}: {value}"
                for key, value in counts.items()
            )
        )

    else:

        doc.add_paragraph(
            "Product profitability could not be calculated because "
            "a recognizable product column was not found."
        )

    # --------------------------------------------------------
    # 5. PROFITABILITY HIGHLIGHTS
    # --------------------------------------------------------

    if profitability:

        doc.add_heading(
            "5. Profitability Highlights",
            level=1
        )

        for status in (
            "HIGH PROFIT",
            "LOW PROFIT",
            "LOSS",
            "BREAK-EVEN",
            "NOT AVAILABLE"
        ):

            matches = [
                item["product"]
                for item in profitability
                if item["status"] == status
            ]

            if matches:
                doc.add_paragraph(
                    f"{status}: " + ", ".join(matches),
                    style="List Bullet"
                )

    # --------------------------------------------------------
    # 6. REGIONAL PERFORMANCE
    # --------------------------------------------------------

    add_group_table(
        "6. Regional Performance",
        region_col,
        revenue,
        profit
    )

    # --------------------------------------------------------
    # 7. MONTHLY SALES TREND
    # --------------------------------------------------------

    monthly = _build_monthly_summary(
        df,
        date_col,
        revenue_col
    )

    doc.add_heading(
        "7. Monthly Sales Trend",
        level=1
    )

    if monthly is not None and not monthly.empty:

        rows = []

        for _, row in monthly.iterrows():

            rows.append([
                row["Month"],
                money(row["Sales"]),
                row["Trend Status"]
            ])

        add_table(
            ["Month", "Sales", "Trend Status"],
            rows
        )

    else:

        doc.add_paragraph(
            "Monthly sales trend could not be generated. "
            "A valid date and sales column are required."
        )

    # --------------------------------------------------------
    # 8. BUSINESS OBSERVATIONS
    # --------------------------------------------------------

    doc.add_heading(
        "8. Business Observations and Recommendations",
        level=1
    )

    recommendations = []

    if (
        product_group is not None
        and "Profit / Loss" in product_group.columns
        and not product_group.empty
    ):

        valid_products = product_group.dropna(
            subset=["Profit / Loss"]
        )

        if not valid_products.empty:

            best = valid_products.sort_values(
                "Profit / Loss",
                ascending=False
            ).iloc[0]

            recommendations.append(
                f"Review {best['Name']}, which has the highest "
                f"grouped product profit of "
                f"{money(best['Profit / Loss'])}."
            )

            worst = valid_products.sort_values(
                "Profit / Loss"
            ).iloc[0]

            if worst["Profit / Loss"] < 0:

                recommendations.append(
                    f"Investigate pricing, costs and discounts "
                    f"for {worst['Name']}, which records a loss of "
                    f"{money(abs(worst['Profit / Loss']))}."
                )

    if category_group is not None and not category_group.empty:

        top = category_group.iloc[0]

        recommendations.append(
            f"Review stock availability and sales drivers "
            f"in the {top['Name']} category."
        )

    if not recommendations:

        recommendations.append(
            "Confirm that the dataset contains clearly labelled "
            "Sales, Profit, Category and Product fields."
        )

    recommendations.append(
        "Validate unusual values and missing profit entries "
        "with the source system before making pricing or "
        "inventory decisions."
    )

    for item in recommendations:
        doc.add_paragraph(item, style="List Bullet")

    # --------------------------------------------------------
    # 9. DATA PREPARATION AND AUDIT TRAIL
    # --------------------------------------------------------

    doc.add_heading(
        "9. Data Preparation and Audit Trail",
        level=1
    )

    doc.add_paragraph(
        "The report uses the current working dataset after "
        "any approved cleaning actions. The original upload "
        "is retained separately by the application."
    )

    if audit_log:

        for item in audit_log:
            doc.add_paragraph(str(item), style="List Bullet")

    else:

        doc.add_paragraph(
            "No cleaning actions were recorded."
        )

    # --------------------------------------------------------
    # FOOTER
    # --------------------------------------------------------

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER

    footer.add_run(
        "Generated locally by AutoMIS Copilot 2.0"
    ).font.color.rgb = RGBColor(120, 130, 145)

    output = BytesIO()
    doc.save(output)

    return output.getvalue()
