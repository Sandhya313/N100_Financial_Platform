import os
import sqlite3
import pandas as pd
import numpy as np
import seaborn as sns
import matplotlib.pyplot as plt

def run_profiling(db_path="db/nifty100.db", output_dir="output", reports_dir="reports"):
    """
    Day 37: Cluster Profiling & Statistics
    - Profile each cluster (from cluster_labels.csv)
    - Generate Pearson correlation matrix heatmap
    - Perform outlier detection using Z-score per broad sector
    - Generate portfolio statistics (P10, P25, P50, P75, P90, Mean, Std)
    """
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(reports_dir, exist_ok=True)

    conn = sqlite3.connect(db_path)
    
    # Load 10 KPIs for latest year 2024
    kpis = [
        'return_on_equity_pct',
        'operating_profit_margin_pct',
        'net_profit_margin_pct',
        'debt_to_equity',
        'interest_coverage',
        'asset_turnover',
        'free_cash_flow_cr',
        'capex_cr',
        'earnings_per_share',
        'book_value_per_share'
    ]
    
    query = f"""
    SELECT 
        fr.company_id,
        s.broad_sector,
        {', '.join(kpis)}
    FROM financial_ratios fr
    LEFT JOIN sectors s ON fr.company_id = s.company_id
    WHERE fr.year = 2024
    """
    df = pd.read_sql(query, conn)
    conn.close()

    # 1. Profile each cluster (Mean & Median of 5 features)
    labels_csv_path = os.path.join(output_dir, 'cluster_labels.csv')
    if os.path.exists(labels_csv_path):
        labels_df = pd.read_csv(labels_csv_path)
        # Merge with KPIs
        df_clustered = pd.merge(df, labels_df, on='company_id', how='inner')
        
        features = [
            'return_on_equity_pct',
            'debt_to_equity',
            'revenue_cagr_5yr',
            'fcf_cagr_5yr',
            'operating_profit_margin_pct'
        ]
        
        # Load the clustering data first to get the exact features
        # Calculate cluster means/medians
        cluster_means = df_clustered.groupby('cluster_name')[kpis].mean()
        cluster_medians = df_clustered.groupby('cluster_name')[kpis].median()
        
        print("\n=== Cluster Profiling: Means ===")
        print(cluster_means)
        print("\n=== Cluster Profiling: Medians ===")
        print(cluster_medians)
    else:
        print("Warning: cluster_labels.csv not found, skipping cluster profiling.")

    # 2. Pearson correlation heatmap of 10 KPIs
    df_filled = df.copy()
    for col in kpis:
        # Fill missing values with median for correlation heatmap stability
        median_val = df_filled[col].median()
        if pd.isna(median_val):
            median_val = 0.0
        df_filled[col] = df_filled[col].fillna(median_val)

    corr = df_filled[kpis].corr(method='pearson')
    
    plt.figure(figsize=(10, 8))
    sns.heatmap(corr, annot=True, cmap='coolwarm', fmt=".2f", linewidths=0.5)
    plt.title('Pearson Correlation Heatmap of 10 KPIs (FY 2024)', fontsize=14, pad=15)
    heatmap_path = os.path.join(reports_dir, 'correlation_heatmap.png')
    plt.savefig(heatmap_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"Correlation heatmap saved to {heatmap_path}")

    # 3. Outlier detection: Z-score > 3 per broad sector
    outliers = []
    for sector, group in df.groupby('broad_sector'):
        if pd.isna(sector) or not str(sector).strip():
            continue
        for col in kpis:
            mean = group[col].mean()
            std = group[col].std()
            if pd.isna(mean) or pd.isna(std) or std == 0:
                continue
            for _, row in group.iterrows():
                val = row[col]
                if pd.isna(val):
                    continue
                z = (val - mean) / std
                if abs(z) > 3.0:
                    outliers.append({
                        'company_id': row['company_id'],
                        'broad_sector': sector,
                        'metric': col,
                        'value': float(val),
                        'sector_mean': float(mean),
                        'sector_std': float(std),
                        'z_score': float(z)
                    })

    outliers_df = pd.DataFrame(outliers)
    outlier_path = os.path.join(output_dir, 'outlier_report.csv')
    outliers_df.to_csv(outlier_path, index=False)
    print(f"Outlier report saved to {outlier_path}")

    # 4. Generate portfolio stats (P10 to P90, Mean, Std)
    stats = []
    for col in kpis:
        vals = df[col].dropna()
        if len(vals) == 0:
            stats.append({
                'kpi': col, 'P10': 0.0, 'P25': 0.0, 'P50': 0.0,
                'P75': 0.0, 'P90': 0.0, 'Mean': 0.0, 'Std': 0.0
            })
            continue
        stats.append({
            'kpi': col,
            'P10': float(np.percentile(vals, 10)),
            'P25': float(np.percentile(vals, 25)),
            'P50': float(np.percentile(vals, 50)),
            'P75': float(np.percentile(vals, 75)),
            'P90': float(np.percentile(vals, 90)),
            'Mean': float(vals.mean()),
            'Std': float(vals.std())
        })

    stats_df = pd.DataFrame(stats)
    stats_path = os.path.join(output_dir, 'portfolio_stats.csv')
    stats_df.to_csv(stats_path, index=False)
    print(f"Portfolio stats saved to {stats_path}")

if __name__ == '__main__':
    run_profiling()
