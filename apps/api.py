"""Versioned HTTP access to published study summaries."""

import os

from fastapi import FastAPI, HTTPException, Query
from sqlalchemy import URL, Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import Request
from starlette.responses import JSONResponse

from apps.catalog import Run, Summary
from causaliq.experimentation.inference import planning


def reader() -> Engine:
    """Use only the restricted PostgreSQL login."""
    return create_engine(
        URL.create(
            "postgresql+psycopg",
            username="causaliq_reader",
            password=os.environ["READER_PASSWORD"],
            host=os.getenv("CAUSALIQ_DB_HOST", "127.0.0.1"),
            port=int(os.getenv("CAUSALIQ_DB_PORT", "55432")),
            database="causaliq",
        ),
        connect_args={"connect_timeout": 3},
        pool_pre_ping=True,
    )


def create_app(engine: Engine | None = None) -> FastAPI:
    api = FastAPI(title="CausalIQ", version="1.0.0")

    def db() -> Engine:
        nonlocal engine
        if engine is None:
            engine = reader()
        return engine

    @api.exception_handler(SQLAlchemyError)
    async def unavailable(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        return JSONResponse({"detail": "Registry unavailable"}, status_code=503)

    @api.get("/health")
    def health() -> dict[str, str]:
        with db().connect() as conn:
            if not conn.scalar(text("SELECT count(*) FROM published_runs")):
                raise HTTPException(503, "No published studies")
        return {"status": "ready"}

    @api.get("/v1/runs")
    def runs() -> list[Summary]:
        with db().connect() as conn:
            return [
                Summary.model_validate(r)
                for r in conn.scalars(
                    text("SELECT evidence - 'metrics' FROM published_runs ORDER BY slug")
                )
            ]

    @api.get("/v1/runs/{slug}")
    def run(slug: str) -> Run:
        with db().connect() as conn:
            data = conn.scalar(
                text("SELECT evidence FROM published_runs WHERE slug=:id"), {"id": slug}
            )
        if not data:
            raise HTTPException(404, "No published run for this ID")
        return Run.model_validate(data)

    @api.get("/v1/design")
    def design(
        baseline: float = Query(gt=0, lt=1),
        lift: float = Query(gt=0, lt=1),
        available: int = Query(ge=10),
    ) -> dict[str, float]:
        try:
            n, mde = planning(baseline, lift, available)
        except (ValueError, OverflowError, ZeroDivisionError) as error:
            raise HTTPException(422, "Use a feasible positive lift and baseline") from error
        return {"per_arm": n, "mde": mde}

    return api


app = create_app()
