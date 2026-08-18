import os
import sqlite3
import pandas as pd
import numpy as np

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle


def generate_sector_report(sector_name, db_path, output_dir, intel_df):
    """Generates a PDF sector analysis report using ReportLab."""
    conn = sqlite3.connect(db_path)

    # Clean sector filename
    safe_sector_name = sector_name.replace("/", "_").replace(" ", "_")
    pdf_path = os.path.join(output_dir, f"{safe_sector_name}_report.pdf")

    # 1. Fetch metrics for companies in this sector for year 2024
    query = """
        SELECT 
            c.id, c.company_name, s.broad_sector,
            fr.return_on_equity_pct, fr.debt_to_equity, fr.operating_profit_margin_pct,
            fr.revenue_cagr_5yr, fr.pat_cagr_5yr,
            mc.market_cap_crore, mc.pe_ratio
        FROM companies c
        LEFT JOIN sectors s ON c.id = s.company_id
        LEFT JOIN financial_ratios fr ON c.id = fr.company_id AND fr.year = 2024
        LEFT JOIN market_cap mc ON c.id = mc.company_id AND mc.year = 2024
        WHERE s.broad_sector = ?
    """
    sec_companies = pd.read_sql(query, conn, params=(sector_name,))
    conn.close()

    if sec_companies.empty:
        return False

    # Merge with cashflow intelligence for quality label
    sec_companies = pd.merge(
        sec_companies,
        intel_df[["company_id", "cfo_quality_label", "capital_allocation_label"]],
        left_on="id",
        right_on="company_id",
        how="left",
    )

    # Calculate median metrics for summary page
    med_mcap = sec_companies["market_cap_crore"].median()
    med_pe = sec_companies["pe_ratio"].median()
    med_de = sec_companies["debt_to_equity"].median()
    med_roe = sec_companies["return_on_equity_pct"].median()
    med_opm = sec_companies["operating_profit_margin_pct"].median()
    med_rev = sec_companies["revenue_cagr_5yr"].median()
    med_pat = sec_companies["pat_cagr_5yr"].median()

    # Setup document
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
    title_style = ParagraphStyle(
        "SecTitleStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=22,
        textColor=colors.HexColor("#1a365d"),
        spaceAfter=15,
    )
    subtitle_style = ParagraphStyle(
        "SecSubTitleStyle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=12,
        textColor=colors.HexColor("#7f8c8d"),
        spaceAfter=20,
    )
    section_head = ParagraphStyle(
        "SecHead",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=14,
        textColor=colors.HexColor("#2c3e50"),
        spaceAfter=10,
    )
    label_style = ParagraphStyle(
        "MedLabel",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        textColor=colors.HexColor("#7f8c8d"),
    )
    val_style = ParagraphStyle(
        "MedVal",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12,
        textColor=colors.HexColor("#16a085"),
    )
    table_head = ParagraphStyle(
        "TableHead",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        textColor=colors.white,
        alignment=1,
    )
    table_cell = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        textColor=colors.HexColor("#2c3e50"),
        alignment=1,
    )
    table_cell_bold = ParagraphStyle(
        "TableCellBold",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        textColor=colors.HexColor("#1c3d5a"),
    )

    # Cover / Sector Summary
    story.append(Paragraph(f"Sector Intelligence Report", subtitle_style))
    story.append(Paragraph(f"{sector_name}", title_style))
    story.append(Spacer(1, 10))
    story.append(Paragraph("<b>SECTOR METRIC MEDIANS</b>", section_head))

    # Summary Grid
    summary_data = [
        [
            Paragraph("Median Market Cap", label_style),
            Paragraph("Median P/E Ratio", label_style),
            Paragraph("Median Debt/Equity", label_style),
        ],
        [
            Paragraph(
                f"{med_mcap:,.0f} Cr" if pd.notna(med_mcap) else "N/A", val_style
            ),
            Paragraph(f"{med_pe:.1f}x" if pd.notna(med_pe) else "N/A", val_style),
            Paragraph(f"{med_de:.2f}" if pd.notna(med_de) else "N/A", val_style),
        ],
        [
            Paragraph("Median ROE (%)", label_style),
            Paragraph("Median OPM (%)", label_style),
            Paragraph("Median 5Yr Rev CAGR", label_style),
        ],
        [
            Paragraph(f"{med_roe:.1f}%" if pd.notna(med_roe) else "N/A", val_style),
            Paragraph(f"{med_opm:.1f}%" if pd.notna(med_opm) else "N/A", val_style),
            Paragraph(f"{med_rev:.1f}%" if pd.notna(med_rev) else "N/A", val_style),
        ],
    ]
    summary_table = Table(summary_data, colWidths=[180, 180, 180])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8f9fa")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#dcdde1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dcdde1")),
                ("PADDING", (0, 0), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(summary_table)
    story.append(Spacer(1, 20))

    # Detailed listing section
    story.append(Paragraph("<b>CONSTITUENT COMPANIES LISTING</b>", section_head))

    # Create Table of Companies
    comp_table_data = [
        [
            Paragraph("Ticker", table_head),
            Paragraph("Market Cap (Cr)", table_head),
            Paragraph("P/E", table_head),
            Paragraph("D/E", table_head),
            Paragraph("ROE (%)", table_head),
            Paragraph("OPM (%)", table_head),
            Paragraph("5Y Rev CAGR", table_head),
            Paragraph("Allocation Pattern", table_head),
        ]
    ]

    for _, r in sec_companies.sort_values("id").iterrows():
        # Get metrics safely
        pe_str = f"{r['pe_ratio']:.1f}x" if pd.notna(r["pe_ratio"]) else "N/A"
        de_str = (
            f"{r['debt_to_equity']:.2f}" if pd.notna(r["debt_to_equity"]) else "N/A"
        )
        roe_str = (
            f"{r['return_on_equity_pct']:.1f}%"
            if pd.notna(r["return_on_equity_pct"])
            else "N/A"
        )
        opm_str = (
            f"{r['operating_profit_margin_pct']:.1f}%"
            if pd.notna(r["operating_profit_margin_pct"])
            else "N/A"
        )
        rev_str = (
            f"{r['revenue_cagr_5yr']:.1f}%"
            if pd.notna(r["revenue_cagr_5yr"])
            else "N/A"
        )
        alloc_str = (
            str(r["capital_allocation_label"])
            if pd.notna(r["capital_allocation_label"])
            else "Mixed"
        )

        comp_table_data.append(
            [
                Paragraph(r["id"], table_cell_bold),
                Paragraph(
                    (
                        f"{r['market_cap_crore']:,.0f}"
                        if pd.notna(r["market_cap_crore"])
                        else "N/A"
                    ),
                    table_cell,
                ),
                Paragraph(pe_str, table_cell),
                Paragraph(de_str, table_cell),
                Paragraph(roe_str, table_cell),
                Paragraph(opm_str, table_cell),
                Paragraph(rev_str, table_cell),
                Paragraph(alloc_str, table_cell),
            ]
        )

    # Table styling for constituent grid
    listing_table = Table(comp_table_data, colWidths=[65, 75, 50, 50, 60, 60, 70, 110])
    listing_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1c3d5a")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#dcdde1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dcdde1")),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#f8f9fa")],
                ),
                ("PADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )

    story.append(listing_table)

    doc.build(story)
    return True


def run_batch_sector_reports(db_path, output_dir):
    """Generates all 11 sector PDF reports."""
    os.makedirs(output_dir, exist_ok=True)
    intel_df = pd.read_excel("output/cashflow_intelligence.xlsx")

    conn = sqlite3.connect(db_path)
    sectors = pd.read_sql(
        "SELECT DISTINCT broad_sector FROM sectors WHERE broad_sector IS NOT NULL", conn
    )["broad_sector"].tolist()
    conn.close()

    generated_count = 0
    for s_name in sectors:
        success = generate_sector_report(s_name, db_path, output_dir, intel_df)
        if success:
            generated_count += 1

    print(f"Batch sector generation completed: {generated_count} reports created.")


if __name__ == "__main__":
    run_batch_sector_reports("db/nifty100.db", "reports/sector")
