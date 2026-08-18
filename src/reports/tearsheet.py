import os
import sqlite3
import pandas as pd
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
    KeepTogether,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle


def generate_matplotlib_charts(c_id, conn, temp_dir):
    """Generates the four required charts using Matplotlib and saves them as PNGs."""
    os.makedirs(temp_dir, exist_ok=True)

    # 1. Load P&L for Revenue & Net Profit chart
    pl_df = pd.read_sql(
        "SELECT year, sales, net_profit FROM profitandloss WHERE company_id = ? ORDER BY year ASC",
        conn,
        params=(c_id,),
    )
    # 2. Load ratios for ROE & ROCE
    ratios_df = pd.read_sql(
        "SELECT year, return_on_equity_pct FROM financial_ratios WHERE company_id = ? ORDER BY year ASC",
        conn,
        params=(c_id,),
    )
    # Load Balancesheet for ROCE calculation & stacked BS chart
    bs_df = pd.read_sql(
        "SELECT year, equity_capital, reserves, borrowings, total_assets FROM balancesheet WHERE company_id = ? ORDER BY year ASC",
        conn,
        params=(c_id,),
    )
    # Load Cashflow for latest year waterfall
    cf_df = pd.read_sql(
        "SELECT year, operating_activity, investing_activity, financing_activity FROM cashflow WHERE company_id = ? ORDER BY year ASC",
        conn,
        params=(c_id,),
    )

    # Path initializations
    chart1_path = os.path.join(temp_dir, f"{c_id}_chart1.png")
    chart2_path = os.path.join(temp_dir, f"{c_id}_chart2.png")
    chart3_path = os.path.join(temp_dir, f"{c_id}_chart3.png")
    chart4_path = os.path.join(temp_dir, f"{c_id}_chart4.png")

    # --- CHART 1: Revenue & Net Profit Bar Chart ---
    if not pl_df.empty:
        plt.figure(figsize=(5.5, 3.2))
        years = pl_df["year"]
        x = np.arange(len(years))
        width = 0.35

        plt.bar(
            x - width / 2, pl_df["sales"], width, label="Revenue (Cr)", color="#4682b4"
        )
        plt.bar(
            x + width / 2,
            pl_df["net_profit"],
            width,
            label="Net Profit (Cr)",
            color="#2e8b57",
        )

        plt.title(
            "Historical Revenue & Net Profit",
            fontsize=10,
            fontweight="bold",
            color="#1c3d5a",
        )
        plt.xticks(x, years, rotation=45, fontsize=8)
        plt.yticks(fontsize=8)
        plt.legend(fontsize=8, loc="upper left")
        plt.grid(axis="y", linestyle="--", alpha=0.5)
        plt.tight_layout()
        plt.savefig(chart1_path, dpi=150)
        plt.close()
    else:
        # Save empty placeholder
        plt.figure(figsize=(5.5, 3.2))
        plt.text(0.5, 0.5, "Data Not Available", ha="center", va="center")
        plt.savefig(chart1_path)
        plt.close()

    # --- CHART 2: ROE & ROCE Dual Axis Chart ---
    if not pl_df.empty and not bs_df.empty:
        # Merge for ROCE calculation
        m_hist = pd.merge(
            pl_df,
            bs_df[["year", "equity_capital", "reserves", "borrowings"]],
            on="year",
            how="inner",
        )
        # Add interest
        int_df = pd.read_sql(
            "SELECT year, interest, profit_before_tax FROM profitandloss WHERE company_id = ?",
            conn,
            params=(c_id,),
        )
        m_hist = pd.merge(m_hist, int_df, on="year", how="inner")

        ebit = m_hist["profit_before_tax"].fillna(0) + m_hist["interest"].fillna(0)
        ce = (
            m_hist["equity_capital"].fillna(0)
            + m_hist["reserves"].fillna(0)
            + m_hist["borrowings"].fillna(0)
        )
        m_hist["roce"] = np.where(ce > 0, (ebit / ce) * 100.0, np.nan)

        # Merge with ROE
        m_hist = pd.merge(
            m_hist, ratios_df[["year", "return_on_equity_pct"]], on="year", how="left"
        )

        plt.figure(figsize=(5.5, 3.2))
        plt.plot(
            m_hist["year"],
            m_hist["return_on_equity_pct"],
            marker="o",
            color="#1b9e77",
            label="ROE (%)",
            linewidth=2,
        )
        plt.plot(
            m_hist["year"],
            m_hist["roce"],
            marker="s",
            color="#d95f02",
            label="ROCE (%)",
            linewidth=2,
        )

        plt.title(
            "Capital Return Trends (ROE vs ROCE)",
            fontsize=10,
            fontweight="bold",
            color="#1c3d5a",
        )
        plt.xticks(m_hist["year"], rotation=45, fontsize=8)
        plt.yticks(fontsize=8)
        plt.legend(fontsize=8, loc="upper left")
        plt.grid(linestyle="--", alpha=0.5)
        plt.tight_layout()
        plt.savefig(chart2_path, dpi=150)
        plt.close()
    else:
        plt.figure(figsize=(5.5, 3.2))
        plt.text(0.5, 0.5, "Data Not Available", ha="center", va="center")
        plt.savefig(chart2_path)
        plt.close()

    # --- CHART 3: Balance Sheet Stacked Bar Chart ---
    if not bs_df.empty:
        plt.figure(figsize=(5.5, 3.2))
        years = bs_df["year"]

        eq = bs_df["equity_capital"].fillna(0) + bs_df["reserves"].fillna(0)
        borr = bs_df["borrowings"].fillna(0)
        total_assets = bs_df["total_assets"].fillna(0)
        other_liab = total_assets - eq - borr
        other_liab = np.clip(other_liab, 0, None)  # clip negative values

        plt.bar(years, eq, label="Equity & Reserves", color="#2ca02c", width=0.5)
        plt.bar(years, borr, bottom=eq, label="Borrowings", color="#d62728", width=0.5)
        plt.bar(
            years,
            other_liab,
            bottom=eq + borr,
            label="Other Liabilities",
            color="#7f7f7f",
            width=0.5,
        )

        plt.title(
            "Balance Sheet Liabilities Mix",
            fontsize=10,
            fontweight="bold",
            color="#1c3d5a",
        )
        plt.xticks(years, rotation=45, fontsize=8)
        plt.yticks(fontsize=8)
        plt.legend(fontsize=7, loc="upper left")
        plt.grid(axis="y", linestyle="--", alpha=0.5)
        plt.tight_layout()
        plt.savefig(chart3_path, dpi=150)
        plt.close()
    else:
        plt.figure(figsize=(5.5, 3.2))
        plt.text(0.5, 0.5, "Data Not Available", ha="center", va="center")
        plt.savefig(chart3_path)
        plt.close()

    # --- CHART 4: Cash Flow Waterfall-Style Bar Chart (latest year 2024) ---
    latest_cf = cf_df[cf_df["year"] == 2024]
    if not latest_cf.empty:
        plt.figure(figsize=(5.5, 3.2))
        cfo = latest_cf["operating_activity"].values[0]
        cfi = latest_cf["investing_activity"].values[0]
        cff = latest_cf["financing_activity"].values[0]
        net_cf = cfo + cfi + cff

        categories = ["CFO", "CFI", "CFF", "Net Flow"]
        values = [cfo, cfi, cff, net_cf]
        colors_list = ["#2ca02c" if v >= 0 else "#d62728" for v in values]
        colors_list[3] = "#1f77b4"  # Blue for net cash flow

        plt.bar(categories, values, color=colors_list, width=0.5)
        plt.axhline(0, color="black", linewidth=0.8, linestyle="--")

        plt.title(
            "FY24 Cash Flow Components (Cr)",
            fontsize=10,
            fontweight="bold",
            color="#1c3d5a",
        )
        plt.xticks(fontsize=8)
        plt.yticks(fontsize=8)
        plt.grid(axis="y", linestyle="--", alpha=0.5)
        plt.tight_layout()
        plt.savefig(chart4_path, dpi=150)
        plt.close()
    else:
        plt.figure(figsize=(5.5, 3.2))
        plt.text(0.5, 0.5, "Data Not Available", ha="center", va="center")
        plt.savefig(chart4_path)
        plt.close()

    return chart1_path, chart2_path, chart3_path, chart4_path


def generate_company_tearsheet(
    c_id, db_path, output_dir, temp_dir, pros_cons_df, intel_df
):
    """Generates a styled 2-page PDF tearsheet for a company."""
    conn = sqlite3.connect(db_path)

    # 1. Fetch metadata
    comp_df = pd.read_sql("SELECT * FROM companies WHERE id = ?", conn, params=(c_id,))
    if comp_df.empty:
        conn.close()
        return False
    company = comp_df.iloc[0]

    # 2. Check year count (skip if < 3 years of P&L data)
    pl_count = pd.read_sql(
        "SELECT COUNT(*) FROM profitandloss WHERE company_id = ?", conn, params=(c_id,)
    ).iloc[0, 0]
    if pl_count < 3:
        conn.close()
        # Log skipped company
        skipped_file = "output/skipped_tearsheets.csv"
        with open(skipped_file, "a") as sf:
            sf.write(f"{c_id},Fewer than 3 years of financial records ({pl_count})\n")
        return False

    # 3. Generate charts
    c1, c2, c3, c4 = generate_matplotlib_charts(c_id, conn, temp_dir)

    # Get KPI metrics
    ratios_24 = pd.read_sql(
        "SELECT * FROM financial_ratios WHERE company_id = ? AND year = 2024",
        conn,
        params=(c_id,),
    )
    mcap_24 = pd.read_sql(
        "SELECT * FROM market_cap WHERE company_id = ? AND year = 2024",
        conn,
        params=(c_id,),
    )
    sector_df = pd.read_sql(
        "SELECT broad_sector FROM sectors WHERE company_id = ?", conn, params=(c_id,)
    )

    conn.close()

    # Extract KPI values safely
    def get_kpi(df, col, fmt, suffix=""):
        if df is not None and not df.empty:
            val = df[col].values[0]
            if val is not None and pd.notna(val):
                try:
                    # If it's a string representation, convert to float first
                    val = float(val)
                    return f"{val:{fmt}}{suffix}"
                except (ValueError, TypeError):
                    pass
        return "N/A"

    mcap_val = get_kpi(mcap_24, "market_cap_crore", ",.0f", " Cr")
    pe_val = get_kpi(mcap_24, "pe_ratio", ".1f", "x")
    de_val = get_kpi(ratios_24, "debt_to_equity", ".2f")
    roe_val = get_kpi(ratios_24, "return_on_equity_pct", ".1f", "%")
    fcf_val = get_kpi(ratios_24, "free_cash_flow_cr", ",.1f", " Cr")
    opm_val = get_kpi(ratios_24, "operating_profit_margin_pct", ".1f", "%")

    sector_name = sector_df["broad_sector"].values[0] if not sector_df.empty else "N/A"

    # Read pros and cons
    company_pros = pros_cons_df[
        (pros_cons_df["company_id"] == c_id) & (pros_cons_df["type"] == "pro")
    ]["text"].tolist()
    company_cons = pros_cons_df[
        (pros_cons_df["company_id"] == c_id) & (pros_cons_df["type"] == "con")
    ]["text"].tolist()

    # Read cashflow intelligence labels
    intel_row = intel_df[intel_df["company_id"] == c_id]
    alloc_pattern = (
        str(intel_row["capital_allocation_label"].values[0])
        if not intel_row.empty
        and pd.notna(intel_row["capital_allocation_label"].values[0])
        else "Mixed"
    )
    cfo_quality = (
        str(intel_row["cfo_quality_label"].values[0])
        if not intel_row.empty and pd.notna(intel_row["cfo_quality_label"].values[0])
        else "Moderate"
    )
    capex_intensity = (
        str(intel_row["capex_label"].values[0])
        if not intel_row.empty and pd.notna(intel_row["capex_label"].values[0])
        else "Moderate"
    )

    # --- PDF Setup ---
    pdf_path = os.path.join(output_dir, f"{c_id}_tearsheet.pdf")
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
    )
    story = []

    # Styles
    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.white,
    )
    ticker_style = ParagraphStyle(
        "TickerStyle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=12,
        textColor=colors.white,
        alignment=2,
    )
    label_style = ParagraphStyle(
        "LabelStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=colors.HexColor("#7f8c8d"),
    )
    val_style = ParagraphStyle(
        "ValStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=colors.HexColor("#2c3e50"),
    )
    body_style = ParagraphStyle(
        "BodyStyle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#2c3e50"),
        leading=12,
    )
    bullet_pro = ParagraphStyle(
        "BulletPro",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        textColor=colors.HexColor("#27ae60"),
        leading=11,
    )
    bullet_con = ParagraphStyle(
        "BulletCon",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        textColor=colors.HexColor("#c0392b"),
        leading=11,
    )

    # Header Banner (Page 1)
    header_data = [
        [
            Paragraph(f"{company['company_name']}", title_style),
            Paragraph(f"NSE: {c_id}", ticker_style),
        ]
    ]
    header_table = Table(header_data, colWidths=[380, 160])
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#1a365d")),
                ("PADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 10))

    # Metadata Row (Sector, Website)
    meta_text = f"<b>Sector:</b> {sector_name} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Website:</b> {company['website']}"
    story.append(Paragraph(meta_text, body_style))
    story.append(Spacer(1, 10))

    # KPI Grid (2x3)
    kpis = [
        [
            Paragraph("Market Cap", label_style),
            Paragraph("P/E Ratio", label_style),
            Paragraph("Debt / Equity", label_style),
        ],
        [
            Paragraph(mcap_val, val_style),
            Paragraph(pe_val, val_style),
            Paragraph(de_val, val_style),
        ],
        [
            Paragraph("ROE (%)", label_style),
            Paragraph("Free Cash Flow", label_style),
            Paragraph("OPM (%)", label_style),
        ],
        [
            Paragraph(roe_val, val_style),
            Paragraph(fcf_val, val_style),
            Paragraph(opm_val, val_style),
        ],
    ]
    kpi_table = Table(kpis, colWidths=[180, 180, 180])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8f9fa")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#e9ecef")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e9ecef")),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 12))

    # About Company Block
    about_txt = f"<b>About Company:</b> {company['about_company'] if pd.notna(company['about_company']) else 'No overview available.'}"
    story.append(Paragraph(about_txt, body_style))
    story.append(Spacer(1, 15))

    # Charts Side-by-Side (Page 1)
    chart_data = [[Image(c1, width=260, height=150), Image(c2, width=260, height=150)]]
    chart_table = Table(chart_data, colWidths=[270, 270])
    chart_table.setStyle(
        TableStyle(
            [
                ("PADDING", (0, 0), (-1, -1), 2),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    story.append(chart_table)

    # Page Break!
    story.append(PageBreak())

    # --- PAGE 2 ---
    # Header Banner (Page 2)
    header_table_p2 = Table(header_data, colWidths=[380, 160])
    header_table_p2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#1a365d")),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(header_table_p2)
    story.append(Spacer(1, 10))

    # Charts Side-by-Side (Page 2)
    chart_data_p2 = [
        [Image(c3, width=260, height=150), Image(c4, width=260, height=150)]
    ]
    chart_table_p2 = Table(chart_data_p2, colWidths=[270, 270])
    chart_table_p2.setStyle(
        TableStyle(
            [
                ("PADDING", (0, 0), (-1, -1), 2),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    story.append(chart_table_p2)
    story.append(Spacer(1, 15))

    # Pros & Cons bullet lists
    pros_bullet_list = [Paragraph(f"• {p}", bullet_pro) for p in company_pros]
    cons_bullet_list = [Paragraph(f"• {c}", bullet_con) for c in company_cons]

    if not pros_bullet_list:
        pros_bullet_list = [
            Paragraph("• Solid financial standing within sector", bullet_pro)
        ]
    if not cons_bullet_list:
        cons_bullet_list = [
            Paragraph("• Industry competition demands constant vigilance", bullet_con)
        ]

    pro_col = [
        Paragraph(
            "<b>PROS / STRENGTHS</b>",
            ParagraphStyle(
                "ProHead",
                parent=styles["Normal"],
                fontName="Helvetica-Bold",
                fontSize=10,
                textColor=colors.HexColor("#27ae60"),
            ),
        ),
        Spacer(1, 4),
    ] + pros_bullet_list
    con_col = [
        Paragraph(
            "<b>CONS / RISKS</b>",
            ParagraphStyle(
                "ConHead",
                parent=styles["Normal"],
                fontName="Helvetica-Bold",
                fontSize=10,
                textColor=colors.HexColor("#c0392b"),
            ),
        ),
        Spacer(1, 4),
    ] + cons_bullet_list

    pro_con_table = Table([[pro_col, con_col]], colWidths=[270, 270])
    pro_con_table.setStyle(
        TableStyle(
            [
                ("PADDING", (0, 0), (-1, -1), 6),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#e9ecef")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fdfefe")),
            ]
        )
    )
    story.append(pro_con_table)
    story.append(Spacer(1, 15))

    # Badges row (Capital Allocation, CFO Quality, CapEx Intensity)
    badge_style = ParagraphStyle(
        "BadgeStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        textColor=colors.HexColor("#2c3e50"),
        alignment=1,
    )
    badge_val_style = ParagraphStyle(
        "BadgeValStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=colors.HexColor("#16a085"),
        alignment=1,
    )

    badges_data = [
        [
            Paragraph("Capital Allocation Pattern", badge_style),
            Paragraph("CFO Quality Score", badge_style),
            Paragraph("CapEx Intensity", badge_style),
        ],
        [
            Paragraph(alloc_pattern, badge_val_style),
            Paragraph(cfo_quality, badge_val_style),
            Paragraph(capex_intensity, badge_val_style),
        ],
    ]
    badges_table = Table(badges_data, colWidths=[180, 180, 180])
    badges_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#e8f8f5")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#a3e4d7")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#a3e4d7")),
                ("PADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(badges_table)

    # Build Document
    doc.build(story)
    return True


def run_batch_tearsheets(db_path, output_dir, temp_dir):
    """Loads all companies and runs the batch tearsheet generation."""
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(temp_dir, exist_ok=True)

    # Read output artifacts for tearsheet context
    pros_cons_df = pd.read_csv("output/pros_cons_generated.csv")
    intel_df = pd.read_excel("output/cashflow_intelligence.xlsx")

    conn = sqlite3.connect(db_path)
    companies = pd.read_sql("SELECT id FROM companies", conn)["id"].tolist()
    conn.close()

    # Write CSV skipped tearsheet headers
    skipped_file = "output/skipped_tearsheets.csv"
    with open(skipped_file, "w") as sf:
        sf.write("company_id,reason\n")

    generated_count = 0
    for c_id in companies:
        success = generate_company_tearsheet(
            c_id, db_path, output_dir, temp_dir, pros_cons_df, intel_df
        )
        if success:
            generated_count += 1

    print(f"Batch generation completed: {generated_count} tearsheets created.")

    # Clean up temp files
    for file in os.listdir(temp_dir):
        os.remove(os.path.join(temp_dir, file))
    os.rmdir(temp_dir)


if __name__ == "__main__":
    run_batch_tearsheets("db/nifty100.db", "reports/tearsheets", "reports/temp_charts")
