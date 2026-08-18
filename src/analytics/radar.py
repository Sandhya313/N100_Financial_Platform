import os
import sqlite3
import pandas as pd
import numpy as np
import matplotlib

matplotlib.use("Agg")  # Non-interactive backend
import matplotlib.pyplot as plt


def generate_all_radar_charts(db_path, output_dir):
    """
    Generates 8-axis polar radar charts for all companies.
    Plots company performance vs. peer group average (or Nifty 100 average if no peer group).
    Saves PNG files to output_dir/reports/radar_charts/.
    """
    radar_dir = os.path.join(output_dir, "reports", "radar_charts")
    os.makedirs(radar_dir, exist_ok=True)

    conn = sqlite3.connect(db_path)

    # 1. Load peer group mappings
    peer_groups = pd.read_sql("SELECT * FROM peer_groups", conn)
    peer_map = dict(zip(peer_groups["company_id"], peer_groups["peer_group_name"]))

    # 2. Query metric values
    # To get standard 0-100 scores, we can fetch from the joined data.
    # We will use percentile rank (0-100 scale) of each metric within the peer group (or Nifty 100)
    # as the values for the 8 axes to keep them uniformly scaled!
    # Axes: ROE, ROCE, NPM, D/E (inverted), FCF, PAT CAGR 5yr, Revenue CAGR 5yr, Composite Score
    query = """
    SELECT 
        fr.company_id,
        fr.year,
        fr.return_on_equity_pct AS roe,
        (IFNULL(pl.profit_before_tax, 0) + IFNULL(pl.interest, 0)) AS ebit,
        (IFNULL(bs.equity_capital, 0) + IFNULL(bs.reserves, 0) + IFNULL(bs.borrowings, 0)) AS capital_employed,
        fr.net_profit_margin_pct AS npm,
        fr.debt_to_equity AS de,
        fr.free_cash_flow_cr AS fcf,
        fr.pat_cagr_5yr,
        fr.revenue_cagr_5yr,
        fr.composite_quality_score AS comp_score
    FROM financial_ratios fr
    LEFT JOIN profitandloss pl ON fr.company_id = pl.company_id AND fr.year = pl.year
    LEFT JOIN balancesheet bs ON fr.company_id = bs.company_id AND fr.year = bs.year
    WHERE fr.year = 2024
    """

    df = pd.read_sql(query, conn)
    conn.close()

    # Calculate ROCE
    df["roce"] = np.where(
        df["capital_employed"] > 0,
        (df["ebit"] / df["capital_employed"]) * 100.0,
        np.nan,
    )
    df = df.drop(columns=["ebit", "capital_employed"])

    # Add peer group name
    df["peer_group"] = df["company_id"].map(peer_map).fillna("Nifty 100")

    # Define axes
    axes = [
        "ROE",
        "ROCE",
        "NPM",
        "D/E",
        "FCF",
        "PAT CAGR 5yr",
        "Rev CAGR 5yr",
        "Quality Score",
    ]
    metrics = [
        "roe",
        "roce",
        "npm",
        "de",
        "fcf",
        "pat_cagr_5yr",
        "revenue_cagr_5yr",
        "comp_score",
    ]

    # Pre-scale/normalize all metrics to 0-100 percentile rank within peer group (or Nifty 100) for clean radar charts
    scaled_df = df[["company_id", "peer_group"]].copy()

    for metric in metrics:
        scaled_df[metric] = np.nan
        # Group by peer group to calculate rankings
        for pg, group in df.groupby("peer_group"):
            series = group[metric].dropna()
            if series.empty:
                continue
            # Rank
            if metric == "de":
                # Invert: lower D/E is better
                ranks = 1.0 - series.rank(pct=True, method="min")
            else:
                ranks = series.rank(pct=True, method="min")

            scaled_df.loc[group.index, metric] = (ranks * 100.0).fillna(0.0)

    # Calculate group averages for overlay
    group_averages = scaled_df.groupby("peer_group")[metrics].mean()

    # Loop and generate radar charts
    num_axes = len(axes)
    angles = np.linspace(0, 2 * np.pi, num_axes, endpoint=False).tolist()
    # Close the loop
    angles += angles[:1]

    for idx, row in scaled_df.iterrows():
        c_id = row["company_id"]
        pg = row["peer_group"]

        # Company values
        values = row[metrics].fillna(0.0).tolist()
        values += values[:1]

        # Group average values
        avg_row = group_averages.loc[pg]
        avg_values = avg_row[metrics].fillna(0.0).tolist()
        avg_values += avg_values[:1]

        # Plot
        fig, ax = plt.subplots(figsize=(6, 6), subplot_kw=dict(polar=True))

        # Draw background grids
        ax.set_theta_offset(np.pi / 2)
        ax.set_theta_direction(-1)

        # Set axes labels
        plt.xticks(angles[:-1], axes, color="grey", size=8)

        # Radial limits
        ax.set_rlabel_position(0)
        plt.yticks([25, 50, 75, 100], ["25", "50", "75", "100"], color="grey", size=7)
        plt.ylim(0, 100)

        # Plot company
        ax.plot(
            angles,
            values,
            color="#1b9e77",
            linewidth=2,
            linestyle="solid",
            label=f"{c_id} Percentile",
        )
        ax.fill(angles, values, color="#1b9e77", alpha=0.25)

        # Plot peer avg
        label_text = f"{pg} Average"
        ax.plot(
            angles,
            avg_values,
            color="#d95f02",
            linewidth=1.5,
            linestyle="dashed",
            label=label_text,
        )

        # Title
        plt.title(
            f"Financial Position Radar - {c_id}\n(Peer Group: {pg})",
            size=11,
            y=1.1,
            weight="bold",
        )

        # Legend
        plt.legend(loc="upper right", bbox_to_anchor=(0.1, 0.1), fontsize=8)

        # Save PNG
        output_file = os.path.join(radar_dir, f"{c_id}_radar.png")
        plt.savefig(output_file, dpi=150, bbox_inches="tight")
        plt.close(fig)

    print(
        f"Radar charts successfully generated for all {len(scaled_df)} companies in {radar_dir}"
    )
