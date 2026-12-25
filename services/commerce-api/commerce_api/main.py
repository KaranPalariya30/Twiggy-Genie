from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from commerce_api.api.routes import auth, carts, evaluation, health, orders, profile, restaurants
from commerce_api.core.config import cors_origins

app = FastAPI(title="Twiggy Commerce API", version="0.1.0")
# Read directly from the environment so importing the app needs no database settings.
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(evaluation.router)
app.include_router(restaurants.router)
app.include_router(carts.router)
app.include_router(orders.router)

