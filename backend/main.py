from fastapi import FastAPI

from app.routers import (
    health,
    instruments,
    portfolio,
    positions
)


app = FastAPI(
    title="Paper Trading Tracker API",
    description="Educational paper-trading simulation API",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "Paper Trading Tracker API is running!"
    }


app.include_router(
    health.router,
    prefix="/api",
    tags=["Health"]
)

app.include_router(
    instruments.router,
    prefix="/api/instruments",
    tags=["Instruments"]
)

app.include_router(
    positions.router,
    prefix="/api/positions",
    tags=["Positions and Price Entries"]
)

app.include_router(
    portfolio.router,
    prefix="/api/portfolio",
    tags=["Portfolio"]
)