from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import Base, engine
from .routers import auth, insights, investments, tax, transactions
from .services.llm import llm_enabled


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Creates tables on first run. For production schema changes, use Alembic migrations.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="MoneyMind API",
    description="AI personal finance and tax assistant: expense tracking, investment monitoring and Form 16 to ITR.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok", "llm": llm_enabled(), "database": engine.dialect.name}


for r in (auth.router, transactions.router, investments.router, insights.router, tax.router):
    app.include_router(r)
