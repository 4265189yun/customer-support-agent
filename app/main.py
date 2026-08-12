import os
import secrets
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from app.session import chat


app = FastAPI(title="企业订单智能客服 Agent", version="1.0.0")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
request_times = defaultdict(deque)
request_times_lock = Lock()


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=300)


def require_api_key(provided: str | None = Depends(api_key_header)):
    expected = os.getenv("ASSISTANT_API_KEY")
    if not expected:
        raise HTTPException(status_code=503, detail="服务端尚未设置 ASSISTANT_API_KEY")
    if not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="API Key 无效")
    return provided


def enforce_rate_limit(api_key: str = Depends(require_api_key)):
    limit = int(os.getenv("ASSISTANT_RATE_LIMIT", "10"))
    now = time.monotonic()
    with request_times_lock:
        times = request_times[api_key]
        while times and now - times[0] >= 60:
            times.popleft()
        if len(times) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="请求过于频繁，请稍后重试",
            )
        times.append(now)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/assistant/chat", dependencies=[Depends(enforce_rate_limit)])
def assistant_chat(request: ChatRequest):
    try:
        return chat(request.session_id, request.message)
    except RuntimeError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
