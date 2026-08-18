import time
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from src.api.routers import (
    companies,
    screener,
    sectors,
    peers,
    valuation,
    portfolio,
    documents,
    health,
)

app = FastAPI(
    title="Nifty 100 Financial Analytics Platform API",
    description="REST API serving clustering, ratio analytics, screener, and profile data for Nifty 100 companies.",
    version="1.0.0"
)

# CORS middleware allowing all origins for internal use
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    print(f"[API Log] {request.method} {request.url.path} - Status: {response.status_code} - Response Time: {process_time:.4f}s")
    response.headers["X-Process-Time"] = str(process_time)
    return response

# Register routers with /api/v1 prefix
app.include_router(health.router, prefix="/api/v1")
app.include_router(companies.router, prefix="/api/v1")
app.include_router(screener.router, prefix="/api/v1")
app.include_router(sectors.router, prefix="/api/v1")
app.include_router(peers.router, prefix="/api/v1")
app.include_router(valuation.router, prefix="/api/v1")
app.include_router(portfolio.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
