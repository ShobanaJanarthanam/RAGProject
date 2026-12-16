"""api/main.py — REFERENCE for Week 3 Lab Step 1.

The completed version. Wraps the W2 async pipeline behind a stable HTTP
contract (Question/Answer with field names question/content) while delegating
to the W2 pipeline internally.

Run with:
    uvicorn api.main:app --reload --port 8000

Hit with curl:
    curl -X POST http://localhost:8000/ask_batched \
         -H "Content-Type: application/json" \
         -d '{"question": "What is RAG?"}'
"""
import asyncio
import json 
import logging

from fastapi import FastAPI
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

# W2 pipeline — the underlying engine
from src.pipeline.pipeline import ask_llm as _pipeline_ask_llm
from src.pipeline.pipeline import Question as _PipelineQuestion

#W4
from src.pipeline.settings import Settings

settings = Settings()
MODEL = settings.model
if not settings.use_fake:               # the real client exists only with a key
    from src.pipeline.pipeline import _client as client



logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
log = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Public W3 API models — locked in ADR 0002
# These are intentionally separate from the W2 internal models (which use
# `text` field names). The endpoint handlers translate between the two.
# ─────────────────────────────────────────────────────────────────────────────
class Question(BaseModel):
    """Public request shape — locked in ADR 0002."""
    question: str


class Answer(BaseModel):
    """Public response shape — locked in ADR 0002."""
    content: str
    cost_usd: float
    retries: int
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    sources: list[str] = []
    schema_version: str = "v1"

TOOLS = [{
    "type": "function",
    "function": {
        "name": "answer_question",
        "description": "Answer the user's question using the provided context.",
        "parameters": {
            "type": "object",
            "properties": {
                "content":    {"type": "string",  "description": "The answer itself."},
                "confidence": {"type": "number",  "description": "0.0 to 1.0."},
                "sources":    {"type": "array", "items": {"type": "string"},
                               "description": "Document ids the answer came from."},
            },
            "required": ["content", "confidence", "sources"],
        },
    },
}]

async def ask_llm(question: str, *, tries: int = 3) -> Answer:
    if settings.use_fake:                    # no API key -> the stand-in model
        stand_in = await _pipeline_ask_llm(_PipelineQuestion(text=question))
        return Answer(content  = stand_in.text,
                      cost_usd = stand_in.cost_usd,
                      retries  = stand_in.retries)
    for attempt in range(tries):
        try:
            resp = await client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": question}],
                tools=TOOLS,
                tool_choice={"type": "function",
                             "function": {"name": "answer_question"}},
            )
            call = resp.choices[0].message.tool_calls[0]
            args = json.loads(call.function.arguments)   # arguments is a JSON *string*
            return Answer(
                content        = args["content"],
                confidence     = args["confidence"],
                sources        = args["sources"],
                cost_usd       = 0.0,          # tomorrow this becomes real
                retries        = attempt,
                schema_version = "v1",
            )
        except Exception:
            if attempt == tries - 1:
                raise
            await asyncio.sleep(2 ** attempt)    # 1 s, 2 s, 4 s
    raise RuntimeError("unreachable")

app = FastAPI(
    title="Capstone API",
    description="Wraps the W2 async pipeline. Contract locked in ADR 0002 (W3); internals upgraded W4+.test",
    version="1.0.0",
    # The built-in docs pages hardcode an absolute "/openapi.json", which 404s
    # behind a path-prefix proxy such as the lab VM's /proxy/8000/. The routes
    # below replace them with a relative URL that resolves correctly both
    # locally and behind the proxy.
    docs_url=None,
    redoc_url=None,
)


# ─────────────────────────────────────────────────────────────────────────────
# Docs pages — relative openapi URL so they survive a path-prefix proxy
#   page /docs                 -> openapi.json  ->  /openapi.json
#   page /proxy/8000/docs      -> openapi.json  ->  /proxy/8000/openapi.json
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/docs", include_in_schema=False)
async def swagger_ui_html():
    return get_swagger_ui_html(openapi_url="openapi.json", title="Capstone API — Swagger UI")


@app.get("/redoc", include_in_schema=False)
async def redoc_html():
    return get_redoc_html(openapi_url="openapi.json", title="Capstone API — ReDoc")


# ─────────────────────────────────────────────────────────────────────────────
# /ask_batched — non-streaming reference endpoint
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/ask_batched", response_model=Answer)
async def ask_batched(q: Question) -> Answer:
    return await ask_llm(q.question)

# ─────────────────────────────────────────────────────────────────────────────
# /health — liveness probe
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok"}


# ─────────────────────────────────────────────────────────────────────────────
# /ask — streaming endpoint (the contracted one)
# ─────────────────────────────────────────────────────────────────────────────
async def stream_answer(question_text: str):
    """Async generator yielding the answer word-by-word.

    W3 streams from FastAPI to the client; the pipeline call itself is still
    non-streaming. In W4 the LLM call becomes a real stream end-to-end — this
    generator's shape doesn't change, only what fills it.
    """
    pipeline_q = _PipelineQuestion(text=question_text)
    pipeline_ans = await _pipeline_ask_llm(pipeline_q)
    for word in pipeline_ans.text.split(" "):
        yield word + " "
        await asyncio.sleep(0.05)


@app.post("/ask")
async def ask(q: Question):
    """Streaming /ask — the contracted endpoint."""
    log.info("ask  question=%r", q.question[:80])
    return StreamingResponse(
        stream_answer(q.question),
        media_type="text/plain",
    )
