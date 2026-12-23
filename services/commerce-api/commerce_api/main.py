from fastapi import FastAPI

from commerce_api.api.routes import auth, carts, evaluation, health, orders, profile, restaurants

app = FastAPI(title="Twiggy Commerce API", version="0.1.0")
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(evaluation.router)
app.include_router(restaurants.router)
app.include_router(carts.router)
app.include_router(orders.router)

