from fastapi import FastAPI

from commerce_api.api.routes import auth, health

app = FastAPI(title="Twiggy Commerce API", version="0.1.0")
app.include_router(health.router)
app.include_router(auth.router)


@app.post("/api/eval/token", tags=["evaluation"])
def create_eval_token() -> dict[str, str]:
    # TODO: validate profile, create a fresh user, and return a signed bearer token.
    # Keep this endpoint development/evaluation-only in production deployments.
    from fastapi import HTTPException
    raise HTTPException(status_code=501, detail="Evaluation token flow not implemented yet")