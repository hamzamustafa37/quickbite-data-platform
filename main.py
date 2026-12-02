
from fastapi import FastAPI

from app.api.customers import router as customers_router
from app.api import orders

app = FastAPI(
    title="QuickBite API",
    description="Backend API for QuickBite Data Platform",
    version="1.0.0"
)


# Register API routers
app.include_router(customers_router)
app.include_router(orders.router)

@app.get("/")
def home():
    return {
        "message": "Welcome to QuickBite Data Platform",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


