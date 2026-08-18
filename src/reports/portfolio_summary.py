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


def get_trend_indicator(val_24, val_23, is_debt=False):
    """
    Returns a styled trend symbol and color.
    Up arrow (green) if improved (increased for most, decreased for debt).
    Down arrow (red) if declined.
    Right arrow (grey) if flat within 2%.
    """
    if (
        val_24 is None
        or val_23 is None
        or pd.isna(val_24)
        or pd.isna(val_23)
        or val_23 == 0
    ):
        return "▶", "#7f8c8d"  # Flat/No data

    change_pct = (val_24 - val_23) / abs(val_23)

    # Define improvement logic
    if is_debt:
        # Debt: decreasing is good
        if change_pct < -0.02:
            return "▲", "#27ae60"  # Improved (declined debt)
        elif change_pct > 0.02:
            return "▼", "#c0392b"  # Declined (increased debt)
        else:
            return "▶", "#7f8c8d"
    else:
        if change_pct > 0.02:
            return "▲", "#27ae60"  # Improved (increased metric)
        elif change_pct < -0.02:
            return "▼", "#c0392b"  # Declined (decreased metric)
        else:
            return "▶", "#7f8c8d"


def generate_portfolio_summary(db_path, output_pdf):
    """Generates the portfolio summary PDF with one company dashboard per page."""
    os.makedirs(os.path.dirname(output_pdf), exist_ok=True)
    conn = sqlite3.connect(db_path)

    # Load all companies alphabetically
    companies = pd.read_sql(
        "SELECT id, company_name FROM companies ORDER BY id ASC", conn
    )

    # Load financial ratios & market cap for 2023 and 2024
    ratios = pd.read_sql(
        "SELECT * FROM financial_ratios WHERE year IN (2023, 2024)", conn
    )
    mcap = pd.read_sql("SELECT * FROM market_cap WHERE year IN (2023, 2024)", conn)
    sectors = pd.read_sql("SELECT company_id, broad_sector FROM sectors", conn)

    conn.close()

    sector_map = dict(zip(sectors["company_id"], sectors["broad_sector"]))

    # Setup document
    doc = SimpleDocTemplate(
        output_pdf,
        pagesize=letter,
        leftMargin=40,
        rightMargin=40,
        topMargin=40,
        bottomMargin=40,
    )
    story = []

    styles = getSampleStyleSheet()

    # Styles
    title_style = ParagraphStyle(
        "PortTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=20,
        textColor=colors.HexColor("#1a365d"),
    )
    sector_style = ParagraphStyle(
        "PortSector",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=12,
        textColor=colors.HexColor("#7f8c8d"),
    )
    label_style = ParagraphStyle(
        "PortLabel",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        textColor=colors.HexColor("#7f8c8d"),
    )
    val_style = ParagraphStyle(
        "PortVal",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=14,
        textColor=colors.HexColor("#2c3e50"),
    )

    total_companies = len(companies)

    for idx, row in companies.iterrows():
        c_id = row["id"]
        c_name = row["company_name"]
        sector = sector_map.get(c_id, "N/A")

        # Get metrics for 2023 & 2024
        c_ratios_24 = ratios[(ratios["company_id"] == c_id) & (ratios["year"] == 2024)]
        c_ratios_23 = ratios[(ratios["company_id"] == c_id) & (ratios["year"] == 2023)]
        c_mcap_24 = mcap[(mcap["company_id"] == c_id) & (mcap["year"] == 2024)]
        c_mcap_23 = mcap[(mcap["company_id"] == c_id) & (mcap["year"] == 2023)]

        # Extract metrics values
        mcap_24_val = (
            c_mcap_24["market_cap_crore"].values[0] if not c_mcap_24.empty else None
        )
        mcap_23_val = (
            c_mcap_23["market_cap_crore"].values[0] if not c_mcap_23.empty else None
        )

        pe_24_val = c_mcap_24["pe_ratio"].values[0] if not c_mcap_24.empty else None
        pe_23_val = c_mcap_23["pe_ratio"].values[0] if not c_mcap_23.empty else None

        de_24_val = (
            c_ratios_24["debt_to_equity"].values[0] if not c_ratios_24.empty else None
        )
        de_23_val = (
            c_ratios_23["debt_to_equity"].values[0] if not c_ratios_23.empty else None
        )

        roe_24_val = (
            c_ratios_24["return_on_equity_pct"].values[0]
            if not c_ratios_24.empty
            else None
        )
        roe_23_val = (
            c_ratios_23["return_on_equity_pct"].values[0]
            if not c_ratios_23.empty
            else None
        )

        fcf_24_val = (
            c_ratios_24["free_cash_flow_cr"].values[0]
            if not c_ratios_24.empty
            else None
        )
        fcf_23_val = (
            c_ratios_23["free_cash_flow_cr"].values[0]
            if not c_ratios_23.empty
            else None
        )

        opm_24_val = (
            c_ratios_24["operating_profit_margin_pct"].values[0]
            if not c_ratios_24.empty
            else None
        )
        opm_23_val = (
            c_ratios_23["operating_profit_margin_pct"].values[0]
            if not c_ratios_23.empty
            else None
        )

        # Compute Trend Arrows
        t_mcap, c_mcap = get_trend_indicator(mcap_24_val, mcap_23_val)
        t_pe, c_pe = get_trend_indicator(
            pe_24_val, pe_23_val
        )  # treat P/E change as numeric
        t_de, c_de = get_trend_indicator(de_24_val, de_23_val, is_debt=True)
        t_roe, c_roe = get_trend_indicator(roe_24_val, roe_23_val)
        t_fcf, c_fcf = get_trend_indicator(fcf_24_val, fcf_23_val)
        t_opm, c_opm = get_trend_indicator(opm_24_val, opm_23_val)

        # Helper to format cell Paragraphs
        def make_cell(label, val_txt, trend_sym, trend_col):
            t_style = ParagraphStyle(
                "TStyle",
                parent=styles["Normal"],
                fontName="Helvetica-Bold",
                fontSize=14,
                textColor=colors.HexColor(trend_col),
            )
            return [
                Paragraph(label, label_style),
                Spacer(1, 4),
                Table(
                    [[Paragraph(val_txt, val_style), Paragraph(trend_sym, t_style)]],
                    colWidths=[120, 30],
                    style=TableStyle(
                        [
                            ("PADDING", (0, 0), (-1, -1), 0),
                            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ]
                    ),
                ),
            ]

        mcap_cell = make_cell(
            "Market Cap",
            f"{mcap_24_val:,.0f} Cr" if mcap_24_val else "N/A",
            t_mcap,
            c_mcap,
        )
        pe_cell = make_cell(
            "P/E Ratio", f"{pe_24_val:.1f}x" if pe_24_val else "N/A", t_pe, c_pe
        )
        de_cell = make_cell(
            "Debt / Equity", f"{de_24_val:.2f}" if de_24_val else "N/A", t_de, c_de
        )
        roe_cell = make_cell(
            "Return on Equity",
            f"{roe_24_val:.1f}%" if roe_24_val else "N/A",
            t_roe,
            c_roe,
        )
        fcf_cell = make_cell(
            "Free Cash Flow",
            f"{fcf_24_val:,.1f} Cr" if fcf_24_val else "N/A",
            t_fcf,
            c_fcf,
        )
        opm_cell = make_cell(
            "Operating Margin",
            f"{opm_24_val:.1f}%" if opm_24_val else "N/A",
            t_opm,
            c_opm,
        )

        # Grid layout
        kpi_table_data = [
            [mcap_cell, pe_cell],
            [de_cell, roe_cell],
            [fcf_cell, opm_cell],
        ]

        kpi_table = Table(kpi_table_data, colWidths=[260, 260])
        kpi_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8f9fa")),
                    ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#e9ecef")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e9ecef")),
                    ("PADDING", (0, 0), (-1, -1), 15),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )

        # Build page structure
        page_header = [
            Paragraph(f"{c_name} ({c_id})", title_style),
            Paragraph(f"Sector: {sector}", sector_style),
            Spacer(1, 15),
        ]

        story.extend(page_header)
        story.append(kpi_table)

        # Page Footer Info
        footer_style = ParagraphStyle(
            "PortFooter",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8,
            textColor=colors.HexColor("#bdc3c7"),
            alignment=2,
        )
        story.append(Spacer(1, 200))
        story.append(
            Paragraph(
                f"Portfolio Summary Page {idx+1} of {total_companies}", footer_style
            )
        )

        if idx < total_companies - 1:
            story.append(PageBreak())

    doc.build(story)
    print(f"Portfolio summary PDF generated successfully at {output_pdf}")


if __name__ == "__main__":
    generate_portfolio_summary(
        "db/nifty100.db", "reports/portfolio/portfolio_summary.pdf"
    )
