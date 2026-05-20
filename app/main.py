from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from app.circuit_breaker import CircuitBreaker, CircuitOpenError
from app.llm_client import LLMUnavailableError, call_external_llm


STUDENT_ID = "BSCS23020"
student_header_name = "X-Student-ID"

app = FastAPI(title="StudySync Resilience Demo")
circuit_breaker = CircuitBreaker(failure_threshold=2, recovery_timeout_seconds=3.0)


class LLMRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    fail: bool = False
    delay_seconds: float = Field(default=0.1, ge=0, le=65)


@app.middleware("http")
async def add_student_id_header(request: Request, call_next):
    response = await call_next(request)
    response.headers[student_header_name] = STUDENT_ID
    return response


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/llm/naive")
async def naive_llm(request: LLMRequest):
    try:
        result = await call_external_llm(
            prompt=request.prompt,
            fail=request.fail,
            delay_seconds=request.delay_seconds,
        )
    except LLMUnavailableError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    return {"mode": "naive", "result": result}


@app.post("/llm/resilient")
async def resilient_llm(request: LLMRequest):
    try:
        result = await circuit_breaker.call(
            lambda: call_external_llm(
                prompt=request.prompt,
                fail=request.fail,
                delay_seconds=request.delay_seconds,
            )
        )
        return {
            "mode": "resilient",
            "source": "llm",
            "circuit_state": circuit_breaker.state,
            "result": result,
        }
    except (CircuitOpenError, LLMUnavailableError):
        return {
            "mode": "resilient",
            "source": "fallback",
            "circuit_state": circuit_breaker.state,
            "result": "The AI tutor is temporarily unavailable. Please retry in a few moments.",
        }


@app.post("/admin/reset-circuit")
async def reset_circuit():
    circuit_breaker.reset()
    return {"circuit_state": circuit_breaker.state, "failure_count": circuit_breaker.failure_count}
