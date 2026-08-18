import os
import pandas as pd
from fastapi import APIRouter, HTTPException

router = APIRouter()

@router.get("/portfolio/stats")
def get_portfolio_percentiles_stats():
    """
    Returns the pre-calculated portfolio metrics statistics (P10 to P90, Mean, Std) for all 10 KPIs.
    """
    stats_csv_path = "output/portfolio_stats.csv"
    if not os.path.exists(stats_csv_path):
        raise HTTPException(status_code=404, detail="Portfolio statistics not found. Please run the profiling task.")
    
    df = pd.read_csv(stats_csv_path)
    return df.to_dict(orient="records")
