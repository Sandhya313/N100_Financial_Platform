import os
import sqlite3
import yaml
import pandas as pd
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font


class ScreenerEngine:
    """
    Core Financial Screener Engine.
    Handles data joining, custom/preset filters, composite scoring, and Excel exporting.
    """

    def __init__(self, db_path, config_path):
        self.db_path = db_path
        self.config_path = config_path
        self.config = self._load_config()
        self.raw_data = None

    def _load_config(self):
        if os.path.exists(self.config_path):
            with open(self.config_path, "r") as f:
                return yaml.safe_load(f)
        return {"presets": {}}

    def load_data(self):
        """Loads and joins all required tables from SQLite database."""
        conn = sqlite3.connect(self.db_path)

        # Load tables
        query = """
        SELECT 
            fr.company_id,
            c.company_name,
            fr.year,
            s.broad_sector,
            s.sub_sector,
            s.index_weight_pct,
            s.market_cap_category,
            -- P&L
            pl.sales,
            pl.operating_profit,
            pl.opm_percentage,
            pl.other_income,
            pl.interest,
            pl.profit_before_tax,
            pl.net_profit,
            pl.eps,
            -- BS
            bs.equity_capital,
            bs.reserves,
            bs.borrowings,
            bs.total_assets,
            -- CashFlow
            cf.operating_activity,
            cf.investing_activity,
            cf.financing_activity,
            -- Ratios
            fr.net_profit_margin_pct,
            fr.operating_profit_margin_pct,
            fr.return_on_equity_pct,
            fr.debt_to_equity,
            fr.interest_coverage,
            fr.icr_label,
            fr.asset_turnover,
            fr.free_cash_flow_cr,
            fr.capex_cr,
            fr.earnings_per_share,
            fr.book_value_per_share,
            fr.dividend_payout_ratio_pct,
            fr.total_debt_cr,
            fr.cash_from_operations_cr,
            fr.revenue_cagr_5yr,
            fr.revenue_cagr_5yr_flag,
            fr.pat_cagr_5yr,
            fr.pat_cagr_5yr_flag,
            fr.eps_cagr_5yr,
            fr.eps_cagr_5yr_flag,
            fr.icr_warning_flag,
            -- Market Cap
            mc.market_cap_crore,
            mc.enterprise_value_crore,
            mc.pe_ratio,
            mc.pb_ratio,
            mc.ev_ebitda,
            mc.dividend_yield_pct
        FROM financial_ratios fr
        LEFT JOIN profitandloss pl ON fr.company_id = pl.company_id AND fr.year = pl.year
        LEFT JOIN balancesheet bs ON fr.company_id = bs.company_id AND fr.year = bs.year
        LEFT JOIN cashflow cf ON fr.company_id = cf.company_id AND fr.year = cf.year
        LEFT JOIN market_cap mc ON fr.company_id = mc.company_id AND fr.year = mc.year
        LEFT JOIN sectors s ON fr.company_id = s.company_id
        LEFT JOIN companies c ON fr.company_id = c.id;
        """

        self.raw_data = pd.read_sql(query, conn)
        conn.close()

        # Calculate ROCE inside DataFrame
        ebit = self.raw_data["profit_before_tax"].fillna(0) + self.raw_data[
            "interest"
        ].fillna(0)
        capital_employed = (
            self.raw_data["equity_capital"].fillna(0)
            + self.raw_data["reserves"].fillna(0)
            + self.raw_data["borrowings"].fillna(0)
        )
        self.raw_data["roce_pct"] = np.where(
            capital_employed > 0, (ebit / capital_employed) * 100.0, np.nan
        )

        # Calculate 3-year Revenue CAGR for Turnaround Watch
        self._calculate_3yr_cagr()

        # Calculate FCF CAGR (5-year) for Composite Score
        self._calculate_fcf_cagr()

        # Calculate Sector-relative Composite Score
        self._calculate_composite_scores()

        return self.raw_data

    def _calculate_3yr_cagr(self):
        """Calculates 3-year Revenue CAGR for each row."""
        pl_indexed = self.raw_data.set_index(["company_id", "year"])
        cagr_3yr_vals = []
        for idx, row in self.raw_data.iterrows():
            c_id = row["company_id"]
            y = row["year"]
            sales_end = row["sales"]
            sales_start = (
                pl_indexed.loc[(c_id, y - 3)]["sales"]
                if (c_id, y - 3) in pl_indexed.index
                else None
            )

            cagr = np.nan
            if (
                pd.notna(sales_start)
                and pd.notna(sales_end)
                and sales_start > 0
                and sales_end > 0
            ):
                cagr = ((sales_end / sales_start) ** (1.0 / 3.0) - 1.0) * 100.0
            cagr_3yr_vals.append(cagr)
        self.raw_data["revenue_cagr_3yr"] = cagr_3yr_vals

    def _calculate_fcf_cagr(self):
        """Calculates 5-year FCF CAGR for each row."""
        pl_indexed = self.raw_data.set_index(["company_id", "year"])
        cagr_vals = []
        for idx, row in self.raw_data.iterrows():
            c_id = row["company_id"]
            y = row["year"]
            fcf_end = row["free_cash_flow_cr"]
            fcf_start = (
                pl_indexed.loc[(c_id, y - 5)]["free_cash_flow_cr"]
                if (c_id, y - 5) in pl_indexed.index
                else None
            )

            cagr = np.nan
            if (
                pd.notna(fcf_start)
                and pd.notna(fcf_end)
                and fcf_start > 0
                and fcf_end > 0
            ):
                cagr = ((fcf_end / fcf_start) ** (1.0 / 5.0) - 1.0) * 100.0
            cagr_vals.append(cagr)
        self.raw_data["fcf_cagr_5yr"] = cagr_vals

    def _calculate_composite_scores(self):
        """Computes sector-relative composite quality score (0-100 scale)."""
        df = self.raw_data.copy()

        # Calculate sub-components
        # 1. CFO/PAT Ratio
        df["cfo_pat_ratio"] = np.where(
            df["net_profit"] != 0,
            df["cash_from_operations_cr"] / df["net_profit"],
            np.nan,
        )
        # 2. FCF positive flag (1 if FCF > 0 else 0)
        df["fcf_pos_flag"] = np.where(df["free_cash_flow_cr"] > 0, 1.0, 0.0)

        # Metrics to score and their weightings (Higher is better for all except D/E)
        metrics = {
            "return_on_equity_pct": ("higher", 15.0),
            "roce_pct": ("higher", 10.0),
            "net_profit_margin_pct": ("higher", 10.0),
            "fcf_cagr_5yr": ("higher", 15.0),
            "cfo_pat_ratio": ("higher", 10.0),
            "fcf_pos_flag": ("higher", 5.0),
            "revenue_cagr_5yr": ("higher", 10.0),
            "pat_cagr_5yr": ("higher", 10.0),
            "debt_to_equity": ("lower", 10.0),
            "interest_coverage": ("higher", 5.0),
        }

        score_cols = []

        # Group by broad sector to perform sector-relative scoring
        for col, (direction, weight) in metrics.items():
            score_col_name = f"{col}_score"
            score_cols.append((score_col_name, weight))

            df[score_col_name] = np.nan

            for sector, group in df.groupby("broad_sector"):
                # Extract values
                vals = group[col].dropna()
                if vals.empty:
                    continue

                # Calculate P10 and P90 winsorisation thresholds
                p10 = np.percentile(vals, 10)
                p90 = np.percentile(vals, 90)

                # Capping values
                capped = np.clip(group[col], p10, p90)

                # Scale between P10 and P90 to 0-100
                if p90 != p10:
                    scaled = ((capped - p10) / (p90 - p10)) * 100.0
                else:
                    scaled = np.where(pd.notna(capped), 100.0, np.nan)

                if direction == "lower":
                    score = 100.0 - scaled
                else:
                    score = scaled

                # Store
                df.loc[group.index, score_col_name] = pd.Series(
                    score, index=group.index
                ).fillna(0.0)

        # Calculate weighted sum
        total_weight = sum([w for _, w in score_cols])
        weighted_sum = sum([df[col] * w for col, w in score_cols])
        df["composite_score"] = (weighted_sum / total_weight).round(2)

        self.raw_data["composite_quality_score"] = df["composite_score"]

    def apply_preset(self, preset_name, year=2024):
        """Applies a preset screener and returns the matching rows."""
        df = self.raw_data[self.raw_data["year"] == year].copy()
        presets_cfg = self.config.get("presets", {})
        cfg = presets_cfg.get(preset_name, {})

        if preset_name == "quality_compounder":
            roe_min = cfg.get("roe_min", 15.0)
            de_max = cfg.get("de_max", 1.0)
            fcf_min = cfg.get("fcf_min", 0.0)
            rev_cagr_min = cfg.get("revenue_cagr_5yr_min", 10.0)

            cond_roe = df["return_on_equity_pct"] > roe_min
            cond_de = (df["debt_to_equity"] < de_max) | (
                df["broad_sector"].str.lower() == "financials"
            )
            cond_fcf = df["free_cash_flow_cr"] > fcf_min
            cond_rev = df["revenue_cagr_5yr"] > rev_cagr_min
            res = df[cond_roe & cond_de & cond_fcf & cond_rev]

        elif preset_name == "value_pick":
            pe_max = cfg.get("pe_max", 20.0)
            pb_max = cfg.get("pb_max", 3.0)
            de_max = cfg.get("de_max", 2.0)
            div_min = cfg.get("dividend_yield_min", 1.0)

            cond_pe = df["pe_ratio"] < pe_max
            cond_pb = df["pb_ratio"] < pb_max
            cond_de = (df["debt_to_equity"] < de_max) | (
                df["broad_sector"].str.lower() == "financials"
            )
            cond_div = df["dividend_yield_pct"] > div_min
            res = df[cond_pe & cond_pb & cond_de & cond_div]

        elif preset_name == "growth_accelerator":
            pat_cagr_min = cfg.get("pat_cagr_5yr_min", 20.0)
            rev_cagr_min = cfg.get("revenue_cagr_5yr_min", 15.0)
            de_max = cfg.get("de_max", 2.0)

            cond_pat = df["pat_cagr_5yr"] > pat_cagr_min
            cond_rev = df["revenue_cagr_5yr"] > rev_cagr_min
            cond_de = (df["debt_to_equity"] < de_max) | (
                df["broad_sector"].str.lower() == "financials"
            )
            res = df[cond_pat & cond_rev & cond_de]

        elif preset_name == "dividend_champion":
            div_min = cfg.get("dividend_yield_min", 2.0)
            payout_max = cfg.get("dividend_payout_max", 80.0)
            fcf_min = cfg.get("fcf_min", 0.0)

            cond_div = df["dividend_yield_pct"] > div_min
            cond_pay = df["dividend_payout_ratio_pct"] < payout_max
            cond_fcf = df["free_cash_flow_cr"] > fcf_min
            res = df[cond_div & cond_pay & cond_fcf]

        elif preset_name == "debt_free_blue_chip":
            de_max = cfg.get("de_max", 0.0)
            roe_min = cfg.get("roe_min", 12.0)
            sales_min = cfg.get("sales_min", 5000.0)

            cond_de = df["debt_to_equity"].fillna(0) <= de_max + 0.01
            cond_roe = df["return_on_equity_pct"] > roe_min
            cond_rev = df["sales"] > sales_min
            res = df[cond_de & cond_roe & cond_rev]

        elif preset_name == "turnaround_watch":
            rev_cagr_3yr_min = cfg.get("revenue_cagr_3yr_min", 10.0)
            fcf_latest_min = cfg.get("fcf_latest_min", 0.0)

            pl_indexed = self.raw_data.set_index(["company_id", "year"])
            declining_de = []
            for idx, row in df.iterrows():
                c_id = row["company_id"]
                de_prev = (
                    pl_indexed.loc[(c_id, year - 1)]["debt_to_equity"]
                    if (c_id, year - 1) in pl_indexed.index
                    else None
                )
                de_curr = row["debt_to_equity"]

                if pd.notna(de_prev) and pd.notna(de_curr) and de_curr < de_prev:
                    declining_de.append(True)
                else:
                    declining_de.append(False)
            df["de_declining"] = declining_de

            cond_rev = df["revenue_cagr_3yr"] > rev_cagr_3yr_min
            cond_fcf = df["free_cash_flow_cr"] > fcf_latest_min
            cond_de = df["de_declining"]
            res = df[cond_rev & cond_fcf & cond_de]
        else:
            res = pd.DataFrame(columns=df.columns)

        return res.sort_values(by="composite_quality_score", ascending=False)

    def export_presets_excel(self, output_path, year=2024):
        """Generates a workbook with 6 sheets, applying green/red cell color formatting."""
        wb = Workbook()
        wb.remove(wb.active)

        green_fill = PatternFill(
            start_color="C6EFCE", end_color="C6EFCE", fill_type="solid"
        )
        red_fill = PatternFill(
            start_color="FFC7CE", end_color="FFC7CE", fill_type="solid"
        )
        font_style = Font(name="Segoe UI", size=10)
        header_font = Font(name="Segoe UI", size=11, bold=True)

        presets = [
            "quality_compounder",
            "value_pick",
            "growth_accelerator",
            "dividend_champion",
            "debt_free_blue_chip",
            "turnaround_watch",
        ]

        columns_to_show = [
            "company_id",
            "company_name",
            "composite_quality_score",
            "return_on_equity_pct",
            "debt_to_equity",
            "free_cash_flow_cr",
            "revenue_cagr_5yr",
            "pe_ratio",
            "pb_ratio",
            "dividend_yield_pct",
            "dividend_payout_ratio_pct",
            "sales",
            "revenue_cagr_3yr",
        ]

        for p in presets:
            sheet_title = p.replace("_", " ").title()
            ws = wb.create_sheet(title=sheet_title)
            res_df = self.apply_preset(p, year=year)
            ws.append(columns_to_show)
            for cell in ws[1]:
                cell.font = header_font

            for idx, row in res_df[columns_to_show].iterrows():
                ws.append(row.replace({np.nan: None}).tolist())

            cfg = self.config.get("presets", {}).get(p, {})
            for r_idx in range(2, ws.max_row + 1):
                for c_idx in range(1, len(columns_to_show) + 1):
                    cell = ws.cell(row=r_idx, column=c_idx)
                    cell.font = font_style
                    col_name = columns_to_show[c_idx - 1]
                    val = cell.value

                    if val is None:
                        continue

                    if p == "quality_compounder":
                        if col_name == "return_on_equity_pct":
                            cell.fill = (
                                green_fill
                                if val > cfg.get("roe_min", 15.0)
                                else red_fill
                            )
                        elif col_name == "debt_to_equity":
                            is_fin = (
                                res_df.iloc[r_idx - 2]["broad_sector"] == "Financials"
                            )
                            cell.fill = (
                                green_fill
                                if (val < cfg.get("de_max", 1.0) or is_fin)
                                else red_fill
                            )
                        elif col_name == "free_cash_flow_cr":
                            cell.fill = (
                                green_fill
                                if val > cfg.get("fcf_min", 0.0)
                                else red_fill
                            )
                        elif col_name == "revenue_cagr_5yr":
                            cell.fill = (
                                green_fill
                                if val > cfg.get("revenue_cagr_5yr_min", 10.0)
                                else red_fill
                            )

                    elif p == "value_pick":
                        if col_name == "pe_ratio":
                            cell.fill = (
                                green_fill
                                if val < cfg.get("pe_max", 20.0)
                                else red_fill
                            )
                        elif col_name == "pb_ratio":
                            cell.fill = (
                                green_fill if val < cfg.get("pb_max", 3.0) else red_fill
                            )
                        elif col_name == "debt_to_equity":
                            is_fin = (
                                res_df.iloc[r_idx - 2]["broad_sector"] == "Financials"
                            )
                            cell.fill = (
                                green_fill
                                if (val < cfg.get("de_max", 2.0) or is_fin)
                                else red_fill
                            )
                        elif col_name == "dividend_yield_pct":
                            cell.fill = (
                                green_fill
                                if val > cfg.get("dividend_yield_min", 1.0)
                                else red_fill
                            )

                    elif p == "growth_accelerator":
                        if col_name == "revenue_cagr_5yr":
                            cell.fill = (
                                green_fill
                                if val > cfg.get("revenue_cagr_5yr_min", 15.0)
                                else red_fill
                            )
                        elif col_name == "debt_to_equity":
                            is_fin = (
                                res_df.iloc[r_idx - 2]["broad_sector"] == "Financials"
                            )
                            cell.fill = (
                                green_fill
                                if (val < cfg.get("de_max", 2.0) or is_fin)
                                else red_fill
                            )

                    elif p == "dividend_champion":
                        if col_name == "dividend_yield_pct":
                            cell.fill = (
                                green_fill
                                if val > cfg.get("dividend_yield_min", 2.0)
                                else red_fill
                            )
                        elif col_name == "dividend_payout_ratio_pct":
                            cell.fill = (
                                green_fill
                                if val < cfg.get("dividend_payout_max", 80.0)
                                else red_fill
                            )
                        elif col_name == "free_cash_flow_cr":
                            cell.fill = (
                                green_fill
                                if val > cfg.get("fcf_min", 0.0)
                                else red_fill
                            )

                    elif p == "debt_free_blue_chip":
                        if col_name == "debt_to_equity":
                            cell.fill = (
                                green_fill
                                if val <= cfg.get("de_max", 0.0) + 0.01
                                else red_fill
                            )
                        elif col_name == "return_on_equity_pct":
                            cell.fill = (
                                green_fill
                                if val > cfg.get("roe_min", 12.0)
                                else red_fill
                            )
                        elif col_name == "sales":
                            cell.fill = (
                                green_fill
                                if val > cfg.get("sales_min", 5000.0)
                                else red_fill
                            )

                    elif p == "turnaround_watch":
                        if col_name == "revenue_cagr_3yr":
                            cell.fill = (
                                green_fill
                                if val > cfg.get("revenue_cagr_3yr_min", 10.0)
                                else red_fill
                            )
                        elif col_name == "free_cash_flow_cr":
                            cell.fill = (
                                green_fill
                                if val > cfg.get("fcf_latest_min", 0.0)
                                else red_fill
                            )

            # Auto-fit column widths
            for col in ws.columns:
                max_len = max(len(str(cell.value or "")) for cell in col)
                ws.column_dimensions[col[0].column_letter].width = max(max_len + 3, 12)

        wb.save(output_path)
        print(f"Presets Excel exported successfully to {output_path}")
