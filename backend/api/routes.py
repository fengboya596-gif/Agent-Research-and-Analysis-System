from uuid import uuid4

from fastapi import APIRouter
from pydantic import BaseModel

from api.pipeline_service import (
    run_pipeline_data_api,
    run_pipeline_demo,
    run_pipeline_live,
    run_pipeline_search,
)

router = APIRouter()


# ── 旧管道（保留兼容）──────────────────────────────────────────────────────────

class SearchRequest(BaseModel):
    stocks: str        # 逗号分隔，如 "000001,600036"
    date_from: str     # "2024-01-01"
    date_to: str       # "2025-12-31"
    category: str      # "category_ndbg_szsh"
    column: str = "szse"


@router.get("/pipeline/demo")
def demo_pipeline() -> dict:
    return run_pipeline_demo(trace_id=str(uuid4()))


@router.get("/pipeline/live")
def live_pipeline() -> dict:
    return run_pipeline_live(trace_id=str(uuid4()))


@router.post("/pipeline/search")
def search_pipeline(req: SearchRequest) -> dict:
    stocks = [s.strip() for s in req.stocks.split(",") if s.strip()]
    return run_pipeline_search(
        stocks=stocks,
        date_from=req.date_from,
        date_to=req.date_to,
        category=req.category,
        trace_id=str(uuid4()),
    )


# ── 新管道：akshare 直连 ────────────────────────────────────────────────────────

class DataApiRequest(BaseModel):
    stocks:     str  # 逗号分隔股票代码，如 "600519,000858"
    start_year: int = 2022
    periods:    int = 8


@router.post("/pipeline/data-api")
def data_api_pipeline(req: DataApiRequest) -> dict:
    stocks = [s.strip() for s in req.stocks.split(",") if s.strip()]
    return run_pipeline_data_api(
        stocks=stocks,
        start_year=req.start_year,
        periods=req.periods,
        trace_id=str(uuid4()),
    )
