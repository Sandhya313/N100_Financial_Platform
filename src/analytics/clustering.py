import os
import sqlite3
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from src.analytics.cagr import calculate_cagr

def run_clustering(db_path="db/nifty100.db", output_dir="output", reports_dir="reports"):
    """
    Implements KMeans clustering (k=5) on Nifty 100 companies using latest 2024 ratios.
    Saves elbow plot to reports/elbow_plot.png and cluster labels to output/cluster_labels.csv.
    """
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(reports_dir, exist_ok=True)

    conn = sqlite3.connect(db_path)
    
    # Load 2024 financial ratios
    query_2024 = """
    SELECT 
        fr.company_id,
        s.broad_sector,
        fr.return_on_equity_pct,
        fr.debt_to_equity,
        fr.revenue_cagr_5yr,
        fr.operating_profit_margin_pct,
        fr.free_cash_flow_cr as fcf_2024
    FROM financial_ratios fr
    LEFT JOIN sectors s ON fr.company_id = s.company_id
    WHERE fr.year = 2024
    """
    df_2024 = pd.read_sql(query_2024, conn)

    # Load 2019 FCF for CAGR calculation
    query_2019 = """
    SELECT company_id, free_cash_flow_cr as fcf_2019
    FROM financial_ratios
    WHERE year = 2019
    """
    df_2019 = pd.read_sql(query_2019, conn)
    conn.close()

    # Merge data
    df = pd.merge(df_2024, df_2019, on="company_id", how="left")

    # Compute FCF CAGR 5Yr
    def get_fcf_cagr(row):
        val, _ = calculate_cagr(row['fcf_2019'], row['fcf_2024'], 5)
        return val

    df['fcf_cagr_5yr'] = df.apply(get_fcf_cagr, axis=1)

    features = [
        'return_on_equity_pct',
        'debt_to_equity',
        'revenue_cagr_5yr',
        'fcf_cagr_5yr',
        'operating_profit_margin_pct'
    ]

    # Impute missing values with sector median for each metric
    for feat in features:
        # Group by sector and compute median
        sector_medians = df.groupby('broad_sector')[feat].transform('median')
        df[feat] = df[feat].fillna(sector_medians)
        # Fallback to overall median if sector median is NaN
        overall_median = df[feat].median()
        if pd.isna(overall_median):
            overall_median = 0.0
        df[feat] = df[feat].fillna(overall_median)

    # Apply StandardScaler
    scaler = StandardScaler()
    X = scaler.fit_transform(df[features])

    # Generate elbow plot
    inertias = []
    K = range(2, 11)
    for k in K:
        km = KMeans(n_clusters=k, random_state=42, n_init='auto')
        km.fit(X)
        inertias.append(km.inertia_)

    plt.figure(figsize=(8, 5))
    plt.plot(K, inertias, 'bx-')
    plt.xlabel('Number of clusters (k)')
    plt.ylabel('Inertia (Within-cluster sum of squares)')
    plt.title('Elbow Plot for Optimal k Selection')
    plt.grid(True)
    elbow_path = os.path.join(reports_dir, 'elbow_plot.png')
    plt.savefig(elbow_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"Elbow plot saved to {elbow_path}")

    # Run KMeans with k=5
    kmeans = KMeans(n_clusters=5, random_state=42, n_init='auto')
    df['cluster_id'] = kmeans.fit_predict(X)

    # Compute Euclidean distance from centroid for each company
    distances = kmeans.transform(X)
    df['distance_from_centroid'] = [
        float(distances[i, cid]) for i, cid in enumerate(df['cluster_id'])
    ]

    # Profile centroids to assign descriptive names
    centroids = kmeans.cluster_centers_
    
    # Assign cluster name mappings based on rank profiles
    cluster_profiles = []
    for cid in range(5):
        c_rows = df[df['cluster_id'] == cid]
        profile = {
            'cluster_id': cid,
            'roe': c_rows['return_on_equity_pct'].median(),
            'de': c_rows['debt_to_equity'].median(),
            'rev_cagr': c_rows['revenue_cagr_5yr'].median(),
            'fcf_cagr': c_rows['fcf_cagr_5yr'].median(),
            'opm': c_rows['operating_profit_margin_pct'].median(),
            'count': len(c_rows)
        }
        cluster_profiles.append(profile)

    profiles_sorted_by_roe = sorted(cluster_profiles, key=lambda x: x['roe'])
    distressed_id = profiles_sorted_by_roe[0]['cluster_id']
    
    profiles_sorted_by_growth = sorted(cluster_profiles, key=lambda x: x['rev_cagr'], reverse=True)
    # Filter out distressed from growth
    growth_candidates = [p for p in profiles_sorted_by_growth if p['cluster_id'] != distressed_id]
    emerging_growth_id = growth_candidates[0]['cluster_id']
    
    # High OPM, low D/E candidates (excluding distressed and growth)
    other_candidates = [p for p in cluster_profiles if p['cluster_id'] not in [distressed_id, emerging_growth_id]]
    other_candidates_sorted_by_roe = sorted(other_candidates, key=lambda x: x['roe'], reverse=True)
    
    high_quality_id = other_candidates_sorted_by_roe[0]['cluster_id']
    
    defensive_candidates = [p for p in other_candidates_sorted_by_roe if p['cluster_id'] != high_quality_id]
    defensive_id = defensive_candidates[0]['cluster_id']
    value_cyclicals_id = defensive_candidates[1]['cluster_id']

    name_mapping = {
        high_quality_id: "High-Quality Compounders",
        defensive_id: "Defensive Dividend Payers",
        value_cyclicals_id: "Value Cyclicals",
        distressed_id: "Distressed or Turnaround",
        emerging_growth_id: "Emerging Growth"
    }

    df['cluster_name'] = df['cluster_id'].map(name_mapping)

    # Save to output/cluster_labels.csv
    labels_df = df[['company_id', 'cluster_id', 'cluster_name', 'distance_from_centroid']]
    labels_csv_path = os.path.join(output_dir, 'cluster_labels.csv')
    labels_df.to_csv(labels_csv_path, index=False)
    print(f"Cluster labels saved to {labels_csv_path}")

    return df, kmeans, scaler, X, name_mapping

if __name__ == "__main__":
    run_clustering()
