"""Optional HTTP layer for the web application:  uvicorn api:app --port 8000   (docs at /docs)

It only translates HTTP to FinRecAdvisor calls. No input is stored."""
import os
from functools import lru_cache
from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from finrec import config as C
from finrec.advisor import FinRecAdvisor

app = FastAPI(title="FinRec API", version=C.ENGINE_VERSION,
              description="Relative vulnerability indicators and analytical suggestions. Not investment advice.")


# Comma-separated origins of the web app, e.g. FINREC_CORS_ORIGINS=http://localhost:3000. Unset: no cross-origin access.
if origins := [o.strip() for o in os.environ.get("FINREC_CORS_ORIGINS", "").split(",") if o.strip()]:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


@lru_cache
def advisor() -> FinRecAdvisor:
    return FinRecAdvisor()


class Statement(BaseModel):
    """Any single currency unit. Expenses are positive numbers. Ratios are decimals."""
    model_config = ConfigDict(extra="forbid")
    short_term_liabilities: float | None = None
    long_term_liabilities: float | None = None
    equity: float | None = None
    revenue: float | None = None
    net_profit: float | None = None
    total_assets: float | None = None
    debt_to_equity: float | None = None
    net_profit_margin: float | None = None
    roa: float | None = None
    interest_bearing_debt: float | None = None
    current_assets: float | None = None
    cash: float | None = None
    trade_receivables: float | None = None
    inventories: float | None = None
    trade_payables: float | None = None
    short_term_borrowings: float | None = None
    long_term_borrowings: float | None = None
    cost_of_sales: float | None = None
    gross_profit: float | None = None
    operating_profit: float | None = None
    finance_expense: float | None = None
    interest_expense: float | None = Field(None, description="Interest part of finance expense, if known. Finance expense is never read as interest.")
    operating_cash_flow: float | None = None


class NewCompany(Statement):
    company_name: str = Field("New company", max_length=200)
    entity_type: str = "corporate"
    sector_group: str | None = None
    fiscal_year: int = Field(C.TEST_YEAR, ge=2005, le=2100)
    previous_year: Statement | None = None


class Target(BaseModel):
    """Either company_id (with an optional year) or company data."""
    model_config = ConfigDict(extra="forbid")
    company_id: str | None = None
    fiscal_year: int | None = None
    company: NewCompany | None = None


class Simulation(Target):
    preset: str | None = None
    levers: dict[str, float | bool] | None = None


class Optimisation(Target):
    release_weight: float = Field(0.5, ge=0, le=1)
    max_equity: float | None = Field(None, ge=0)
    max_asset_share: float = Field(0.10, ge=0, le=0.10)
    max_margin_points: float | None = Field(None, ge=0, le=10)


def _target(t: Target) -> dict[str, Any]:
    return {"company_id": t.company_id, "fiscal_year": t.fiscal_year,
            "financial_data": t.company.model_dump(exclude_none=True) if t.company else None}


@app.exception_handler(ValueError)
async def _bad(_: Request, e: ValueError):
    return JSONResponse({"detail": str(e)}, status_code=422)


@app.exception_handler(KeyError)
async def _missing(_: Request, e: KeyError):
    return JSONResponse({"detail": str(e.args[0])}, status_code=404)


@app.get("/health")
def health():
    return {"status": "ok", "engine_version": C.ENGINE_VERSION}


@app.get("/metadata")
def metadata():
    return advisor().metadata()


@app.get("/coverage")
def coverage():
    return advisor().coverage()


@app.get("/companies")
def companies(q: str = Query("", max_length=100), sector: str | None = None, year: int | None = None, limit: int = Query(20, ge=1, le=1000)):
    return advisor().search_companies(q, sector, year, limit)


@app.get("/companies/{company_id}/analysis")
def company_analysis(company_id: str, fiscal_year: int | None = None):
    return advisor().analyze_company(company_id, fiscal_year)


@app.get("/companies/{company_id}/history")
def company_history(company_id: str, include_other_names: bool = False):
    return advisor().history(company_id, include_other_names)


@app.post("/analysis")
def new_company_analysis(company: NewCompany):
    return advisor().analyze_new_company(company.model_dump(exclude_none=True))


@app.post("/simulate")
def simulate(s: Simulation):
    return advisor().simulate(levers=s.levers, preset=s.preset, **_target(s))


@app.post("/scenarios")
def scenarios(t: Target):
    return advisor().compare_scenarios(**_target(t))


@app.post("/optimize")
def optimize(o: Optimisation):
    return advisor().optimize(**_target(o), release_weight=o.release_weight, max_equity=o.max_equity,
                              max_asset_share=o.max_asset_share, max_margin_points=o.max_margin_points)
