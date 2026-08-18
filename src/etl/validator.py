import pandas as pd
import re


class DataQualityValidator:
    """
    Implements the 16 Data Quality Rules for Nifty100 platform data.
    Generates logs of validation failures and saves them as CSV.
    """

    def __init__(self):
        self.failures = []

    def log_failure(
        self,
        rule_id,
        table_name,
        row_identifier,
        column_name,
        failure_message,
        severity,
    ):
        self.failures.append(
            {
                "rule_id": rule_id,
                "table_name": table_name,
                "row_identifier": str(row_identifier),
                "column_name": column_name,
                "failure_message": failure_message,
                "severity": severity,
            }
        )

    def validate_all(self, dfs):
        """
        Runs all 16 validation rules on the loaded tables dictionary.
        Returns a DataFrame containing all validation failures.
        """
        self.failures = []

        # DQ-01: Primary key of companies is unique
        self.validate_dq_01(dfs.get("companies"))

        # DQ-02: Composite key (company_id, year) is unique in yearly tables
        yearly_tables = [
            "profitandloss",
            "balancesheet",
            "cashflow",
            "financial_ratios",
            "market_cap",
            "documents",
        ]
        for t in yearly_tables:
            if dfs.get(t) is not None:
                self.validate_dq_02(dfs[t], t)

        # DQ-03: Foreign Key integrity: company_id exists in companies
        for t, df in dfs.items():
            if t != "companies" and df is not None and "company_id" in df.columns:
                self.validate_dq_03(df, t, dfs.get("companies"))

        # DQ-04: Balance sheet balance discrepancy < 1%
        self.validate_dq_04(dfs.get("balancesheet"))

        # DQ-05: OPM % cross-check (within 1% tolerance)
        self.validate_dq_05(dfs.get("profitandloss"))

        # DQ-06: Positive Sales
        self.validate_dq_06(dfs.get("profitandloss"))

        # DQ-07: Net Cash check
        self.validate_dq_07(dfs.get("cashflow"))

        # DQ-08: Tax Rate check
        self.validate_dq_08(dfs.get("profitandloss"))

        # DQ-09: Dividend Cap check (for profitandloss and financial_ratios)
        self.validate_dq_09(dfs.get("profitandloss"))
        self.validate_dq_09_ratios(dfs.get("financial_ratios"))

        # DQ-10: URL validation for website, logo, and chart links
        self.validate_dq_10(dfs.get("companies"))

        # DQ-11: EPS Sign Consistency
        self.validate_dq_11(dfs.get("profitandloss"))

        # DQ-12: BSE Profile code check
        self.validate_dq_12(dfs.get("companies"))

        # DQ-13: Interest Coverage ratio check (non-negative)
        self.validate_dq_13(dfs.get("financial_ratios"))

        # DQ-14: Positive Company metrics (face value and book value)
        self.validate_dq_14(dfs.get("companies"))

        # DQ-15: Year Coverage (at least 5 years of historical data)
        self.validate_dq_15(dfs.get("companies"), dfs.get("profitandloss"))

        # DQ-16: Index Weight check
        self.validate_dq_16(dfs.get("sectors"))

        return (
            pd.DataFrame(self.failures)
            if self.failures
            else pd.DataFrame(
                columns=[
                    "rule_id",
                    "table_name",
                    "row_identifier",
                    "column_name",
                    "failure_message",
                    "severity",
                ]
            )
        )

    def validate_dq_01(self, df):
        if df is None:
            return
        dups = df[df.duplicated(subset=["id"], keep=False)]
        for _, row in dups.iterrows():
            self.log_failure(
                "DQ-01",
                "companies",
                row["id"],
                "id",
                f"Duplicate primary key: {row['id']}",
                "CRITICAL",
            )

    def validate_dq_02(self, df, table_name):
        if df is None:
            return
        dups = df[df.duplicated(subset=["company_id", "year"], keep=False)]
        for _, row in dups.iterrows():
            row_id = f"company_id={row['company_id']}, year={row['year']}"
            self.log_failure(
                "DQ-02",
                table_name,
                row_id,
                "company_id, year",
                f"Duplicate composite key for {row['company_id']} in year {row['year']}",
                "CRITICAL",
            )

    def validate_dq_03(self, df, table_name, companies_df):
        if df is None or companies_df is None:
            return
        valid_ids = set(companies_df["id"])
        invalid_rows = df[~df["company_id"].isin(valid_ids)]
        for _, row in invalid_rows.iterrows():
            row_id = (
                f"id={row['id']}" if "id" in row else f"company_id={row['company_id']}"
            )
            self.log_failure(
                "DQ-03",
                table_name,
                row_id,
                "company_id",
                f"Foreign key violation: company_id '{row['company_id']}' not in companies table",
                "CRITICAL",
            )

    def validate_dq_04(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            assets = row.get("total_assets", 0)
            liabilities = row.get("total_liabilities", 0)
            if pd.isna(assets) or assets == 0 or pd.isna(liabilities):
                continue
            discrepancy = abs(assets - liabilities) / assets
            if discrepancy >= 0.01:
                row_id = f"company_id={row['company_id']}, year={row['year']}"
                self.log_failure(
                    "DQ-04",
                    "balancesheet",
                    row_id,
                    "total_assets, total_liabilities",
                    f"BS discrepancy >= 1% (assets={assets}, liabilities={liabilities}, diff={discrepancy*100:.2f}%)",
                    "WARNING",
                )

    def validate_dq_05(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            sales = row.get("sales", 0)
            op = row.get("operating_profit", 0)
            opm = row.get("opm_percentage", 0)
            if pd.isna(sales) or sales <= 0 or pd.isna(op) or pd.isna(opm):
                continue
            computed_opm = (op / sales) * 100
            if abs(computed_opm - opm) > 1.0:
                row_id = f"company_id={row['company_id']}, year={row['year']}"
                self.log_failure(
                    "DQ-05",
                    "profitandloss",
                    row_id,
                    "opm_percentage",
                    f"OPM mismatch: reported={opm}%, computed={computed_opm:.2f}%",
                    "WARNING",
                )

    def validate_dq_06(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            sales = row.get("sales", 0)
            if not pd.isna(sales) and sales <= 0:
                row_id = f"company_id={row['company_id']}, year={row['year']}"
                self.log_failure(
                    "DQ-06",
                    "profitandloss",
                    row_id,
                    "sales",
                    f"Non-positive sales: {sales}",
                    "WARNING",
                )

    def validate_dq_07(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            operating = row.get("operating_activity", 0)
            investing = row.get("investing_activity", 0)
            financing = row.get("financing_activity", 0)
            net_cash = row.get("net_cash_flow", 0)
            if (
                pd.isna(operating)
                or pd.isna(investing)
                or pd.isna(financing)
                or pd.isna(net_cash)
            ):
                continue
            sum_activities = operating + investing + financing
            if abs(net_cash - sum_activities) > 1.0:
                row_id = f"company_id={row['company_id']}, year={row['year']}"
                self.log_failure(
                    "DQ-07",
                    "cashflow",
                    row_id,
                    "net_cash_flow",
                    f"Net cash flow mismatch: reported={net_cash}, sum of activities={sum_activities}",
                    "WARNING",
                )

    def validate_dq_08(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            tax = row.get("tax_percentage", 0)
            if not pd.isna(tax) and (tax < 0 or tax > 100):
                row_id = f"company_id={row['company_id']}, year={row['year']}"
                self.log_failure(
                    "DQ-08",
                    "profitandloss",
                    row_id,
                    "tax_percentage",
                    f"Tax percentage out of bounds: {tax}%",
                    "WARNING",
                )

    def validate_dq_09(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            div = row.get("dividend_payout", 0)
            if not pd.isna(div) and (div < 0 or div > 100):
                row_id = f"company_id={row['company_id']}, year={row['year']}"
                self.log_failure(
                    "DQ-09",
                    "profitandloss",
                    row_id,
                    "dividend_payout",
                    f"Dividend payout out of bounds: {div}%",
                    "WARNING",
                )

    def validate_dq_09_ratios(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            div = row.get("dividend_payout_ratio_pct", 0)
            if not pd.isna(div) and (div < 0 or div > 100):
                row_id = f"company_id={row['company_id']}, year={row['year']}"
                self.log_failure(
                    "DQ-09",
                    "financial_ratios",
                    row_id,
                    "dividend_payout_ratio_pct",
                    f"Dividend payout ratio out of bounds: {div}%",
                    "WARNING",
                )

    def validate_dq_10(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            for col in ["website", "company_logo", "chart_link"]:
                val = row.get(col)
                if pd.isna(val) or not str(val).strip():
                    continue
                val_str = str(val).strip()
                if not (
                    val_str.startswith("http://") or val_str.startswith("https://")
                ):
                    self.log_failure(
                        "DQ-10",
                        "companies",
                        row["id"],
                        col,
                        f"Invalid URL schema for {col}: '{val}'",
                        "WARNING",
                    )

    def validate_dq_11(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            eps = row.get("eps")
            net_profit = row.get("net_profit")
            if pd.isna(eps) or pd.isna(net_profit):
                continue
            if (eps > 0 and net_profit < 0) or (eps < 0 and net_profit > 0):
                row_id = f"company_id={row['company_id']}, year={row['year']}"
                self.log_failure(
                    "DQ-11",
                    "profitandloss",
                    row_id,
                    "eps, net_profit",
                    f"EPS and Net Profit sign consistency failure: eps={eps}, net_profit={net_profit}",
                    "WARNING",
                )

    def validate_dq_12(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            bse_url = row.get("bse_profile")
            if pd.isna(bse_url) or not str(bse_url).strip():
                continue
            bse_str = str(bse_url).strip()
            match = re.search(r"\b\d{6}\b", bse_str)
            if not match:
                self.log_failure(
                    "DQ-12",
                    "companies",
                    row["id"],
                    "bse_profile",
                    f"BSE profile URL does not contain 6-digit numeric code: '{bse_url}'",
                    "WARNING",
                )

    def validate_dq_13(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            ic = row.get("interest_coverage")
            if not pd.isna(ic) and ic < 0:
                row_id = f"company_id={row['company_id']}, year={row['year']}"
                self.log_failure(
                    "DQ-13",
                    "financial_ratios",
                    row_id,
                    "interest_coverage",
                    f"Negative interest coverage: {ic}",
                    "WARNING",
                )

    def validate_dq_14(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            fv = row.get("face_value")
            bv = row.get("book_value")
            if not pd.isna(fv) and fv <= 0:
                self.log_failure(
                    "DQ-14",
                    "companies",
                    row["id"],
                    "face_value",
                    f"Non-positive face value: {fv}",
                    "WARNING",
                )
            if not pd.isna(bv) and bv <= 0:
                self.log_failure(
                    "DQ-14",
                    "companies",
                    row["id"],
                    "book_value",
                    f"Non-positive book value: {bv}",
                    "WARNING",
                )

    def validate_dq_15(self, companies_df, pl_df):
        if companies_df is None or pl_df is None:
            return
        counts = pl_df.groupby("company_id")["year"].nunique().to_dict()
        for _, row in companies_df.iterrows():
            c_id = row["id"]
            cnt = counts.get(c_id, 0)
            if cnt < 5:
                self.log_failure(
                    "DQ-15",
                    "companies",
                    c_id,
                    "year_coverage",
                    f"Low year coverage: only {cnt} years of historical data found in profit & loss",
                    "WARNING",
                )

    def validate_dq_16(self, df):
        if df is None:
            return
        for _, row in df.iterrows():
            weight = row.get("index_weight_pct")
            if not pd.isna(weight) and (weight < 0 or weight > 100):
                row_id = f"company_id={row['company_id']}"
                self.log_failure(
                    "DQ-16",
                    "sectors",
                    row_id,
                    "index_weight_pct",
                    f"Index weight out of bounds: {weight}%",
                    "WARNING",
                )
