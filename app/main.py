from fastapi import FastAPI

from app.api.routes import router as payment_router

app = FastAPI(title="Payment Service")
app.include_router(payment_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
