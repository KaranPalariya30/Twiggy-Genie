from fastapi import FastAPI

app = FastAPI(title="Twiggy Commerce API", version="0.1.0")


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "commerce-api"}


@app.post("/api/eval/token", tags=["evaluation"])
def create_eval_token() -> dict[str, str]:
    # TODO: validate profile, create a fresh user, and return a signed bearer token.
    # Keep this endpoint development/evaluation-only in production deployments.
    from fastapi import HTTPException
    raise HTTPException(status_code=501, detail="Evaluation token flow not implemented yet")
