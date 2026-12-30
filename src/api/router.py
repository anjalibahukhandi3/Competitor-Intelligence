"""API router aggregator — registers all v1 sub-routers under a single prefix.

Each sub-router is mounted here exactly once. Adding a new domain router
means adding two lines in this file only — the rest of the app is untouched.
"""

from fastapi import APIRouter
from src.api.v1 import (
    alerts,
    ask,
    auth,
    comparison,
    competitors,
    fees,
    monitoring,
    prices,
    promises,
    reports,
    snapshots,
)

api_router = APIRouter()

# Register sub-routers under version 1 prefix
api_router.include_router(auth.router)  # prefix="/auth" is set inside auth.py
api_router.include_router(competitors.router, prefix="/competitors", tags=["Competitors"])
api_router.include_router(monitoring.router, prefix="/monitoring", tags=["Monitoring Schedules"])
api_router.include_router(reports.router, prefix="/reports", tags=["Intelligence Reports"])
api_router.include_router(alerts.router, prefix="/alerts", tags=["Alerts"])
api_router.include_router(ask.router, prefix="/ask", tags=["Ask Your Data"])
api_router.include_router(comparison.router, prefix="/comparison", tags=["Comparison"])
api_router.include_router(prices.router, prefix="/prices", tags=["Price History"])
api_router.include_router(fees.router, prefix="/fees", tags=["True Cost"])
api_router.include_router(promises.router, prefix="/promises", tags=["Promise Check"])
api_router.include_router(snapshots.router, prefix="", tags=["Monitoring"])
