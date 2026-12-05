from typing import Literal

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

from app.config import Settings


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


app = FastAPI(title="Decision Room AI")
app.state.settings = Settings()


@app.get("/api/health")
def health() -> HealthResponse:
    return HealthResponse()


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=app.state.settings.port, workers=1)
