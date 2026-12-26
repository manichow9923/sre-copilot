"""Optional local Ollama bridge. Run with uvicorn server:app --host 127.0.0.1."""
import os
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


class Metrics(BaseModel):
    requests: int = Field(ge=0, le=10000)
    server: int = Field(ge=0, le=10000)
    client: int = Field(ge=0, le=10000)
    p95: float | None = Field(ge=0)
    peak: float | None = Field(ge=0)
    top: Literal["timeout", "database", "server", "limited", "access", "client", "backlog", "clear"]


@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.post("/summary")
async def summarize(metrics: Metrics):
    prompt = (
        "Draft three short on-call handoff sentences. State observed counts, one "
        "unverified hypothesis and a read-only check. Do not invent impact, causes "
        "or actions. server=5xx count, client=4xx count, p95=ms, peak=Kafka lag, "
        "top=leading pattern. Null means missing. Data: " + metrics.model_dump_json()
    )
    try:
        async with httpx.AsyncClient(timeout=90, trust_env=False) as client:
            result = await client.post("http://127.0.0.1:11434/api/generate", json={
                "model": os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
                "prompt": prompt, "stream": False, "options": {"temperature": 0.1, "num_predict": 200}
            })
            result.raise_for_status()
            return {"summary": result.json()["response"][:3000]}
    except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
        raise HTTPException(503, "Check local Ollama and OLLAMA_MODEL") from exc
