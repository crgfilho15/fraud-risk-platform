"""FastAPI app: /health and /score.

Run locally:  uvicorn fraudrisk.api.main:app --reload   (needs a registered model in MLflow)
"""

from collections.abc import Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from fraudrisk.api.schemas import HealthResponse, ScoreResponse, TransactionFeatures
from fraudrisk.api.service import ScoringService, load_registered_model


def create_app(loader: Callable[[], ScoringService] = load_registered_model) -> FastAPI:
    """App factory. Tests pass a loader that returns a tiny model, so they need no MLflow."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.service = loader()  # loaded ONCE at startup, not on every request
        yield

    app = FastAPI(title="fraud-risk-platform", version="0.1.0", lifespan=lifespan)

    @app.get("/health", response_model=HealthResponse)
    def health(request: Request):
        service: ScoringService = request.app.state.service
        return {
            "status": "ok",
            "model_name": service.model_name,
            "model_version": service.model_version,
        }

    @app.post("/score", response_model=ScoreResponse)
    def score(transaction: TransactionFeatures, request: Request):
        service: ScoringService = request.app.state.service
        return service.score(transaction.model_dump())

    return app


app = create_app()
