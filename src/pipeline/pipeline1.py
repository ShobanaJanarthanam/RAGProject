"""pipeline.py — Week 2 reference with run_batch + run_batch_stream.


## Stretch (if you have ~5 extra minutes)

- **Add a concurrency cap.** Use `asyncio.Semaphore(3)` to limit yourself to 3 in-flight calls at a time. Watch the output — now answers print in batches of 3 even though they're "all in flight" conceptually. (This is the same pattern you'll see in real-world rate-limited APIs.)
- **Time it.** Add `time.time()` around the `asyncio.run(...)` call and print the elapsed seconds. Compare to a sync version of the same loop (which would take roughly the sum of all the sleeps).
- **Mix the patterns.** Try batches-of-3 *using* `as_completed` inside each batch. Notice how the patterns compose.

This is the working solution for the W2 activity: adds `run_batch_stream`
alongside the existing `run_batch`. Both use the same `fake_ask_llm`
underneath, but `run_batch_stream` uses `asyncio.as_completed` so
answers print in completion order.

Run with:
    python -m src.pipeline.pipeline           # clean, fail_rate=0.0
    python -m src.pipeline.pipeline 0.4       # forced failures

To revert to the lab-required `run_batch`, comment out the call in
__main__ (the function definition can stay).
"""
from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass


@dataclass
class Question:
    text: str


@dataclass
class Answer:
    text: str


# ─── Fake LLM (replace with real one in production) ─────────────────────

class TransientError(Exception):
    """Raised by fake_ask_llm to simulate transient failures."""
    pass


async def fake_ask_llm(question: Question, fail_rate: float = 0.0) -> Answer:
    """Simulates an LLM call. Sleeps for a random 0.3-1.5s, may fail."""
    if random.random() < fail_rate:
        await asyncio.sleep(0.1)  # small delay before failing
        raise TransientError("simulated transient failure")
    await asyncio.sleep(random.uniform(0.3, 1.5))
    # Return a stub answer that includes the question for visibility
    return Answer(text=f"Stub answer for: {question.text[:40]}")


# ─── Retry wrapper with exponential backoff ─────────────────────────────

async def ask_llm_with_retry(question: Question, fail_rate: float = 0.0,
                              max_attempts: int = 4,
                              semaphore: asyncio.Semaphore | None = None) -> Answer:
    """Wraps fake_ask_llm with 1s/2s/4s backoff on transient failures."""
    for attempt in range(max_attempts):
        try:
            if semaphore is None:
                return await fake_ask_llm(question, fail_rate=fail_rate)
            async with semaphore:
                return await fake_ask_llm(question, fail_rate=fail_rate)
        except TransientError:
            if attempt == max_attempts - 1:
                raise
            backoff_seconds = 2 ** attempt  # 1, 2, 4
            await asyncio.sleep(backoff_seconds)
    raise RuntimeError("unreachable")


# ─── run_batch — the lab pattern (gather, returns in input order) ───────

async def run_batch(questions: list[Question],
                     fail_rate: float = 0.0) -> list[Answer]:
    """Print and return answers in question order after all calls finish."""
    tasks = [ask_llm_with_retry(q, fail_rate=fail_rate) for q in questions]
    answers = await asyncio.gather(*tasks)
    for index, (question, answer) in enumerate(zip(questions, answers), start=1):
        print(f"  {index}. {question.text} -> {answer.text[:60]}...")
    return answers


# ─── run_batch_stream — the W2 activity pattern (as_completed) ──────────

async def run_batch_stream(questions: list[Question],
                            fail_rate: float = 0.0,
                            max_concurrency: int | None = None) -> list[Answer]:
    """Streams: prints each answer as it arrives, returns in completion order.

    Use this when you want to start processing as results stream in,
    or to see which calls are slow vs fast. Don't use this when input
    order matters in the returned list.
    """
    semaphore = asyncio.Semaphore(max_concurrency) if max_concurrency else None
    tasks = [
        ask_llm_with_retry(q, fail_rate=fail_rate, semaphore=semaphore)
        for q in questions
    ]
    results: list[Answer] = []
    for coro in asyncio.as_completed(tasks):
        ans = await coro
        print(f"  ✓ {ans.text[:60]}...")  # arrives the instant it's ready
        results.append(ans)
    return results


async def run_batch_stream_in_batches(
        questions: list[Question], fail_rate: float = 0.0,
        batch_size: int = 3) -> list[Answer]:
    """Process fixed-size groups, streaming each group's results by completion."""
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")

    results: list[Answer] = []
    for batch_start in range(0, len(questions), batch_size):
        batch_number = batch_start // batch_size + 1
        batch = questions[batch_start:batch_start + batch_size]
        print(f"  batch {batch_number}")
        tasks = [ask_llm_with_retry(q, fail_rate=fail_rate) for q in batch]
        for coro in asyncio.as_completed(tasks):
            answer = await coro
            print(f"    ✓ {answer.text[:60]}...")
            results.append(answer)
    return results


def fake_ask_llm_sync(question: Question, fail_rate: float = 0.0) -> Answer:
    """Synchronous counterpart to fake_ask_llm for timing comparison."""
    if random.random() < fail_rate:
        time.sleep(0.1)
        raise TransientError("simulated transient failure")
    time.sleep(random.uniform(0.3, 1.5))
    return Answer(text=f"Stub answer for: {question.text[:40]}")


def run_batch_sync(questions: list[Question], fail_rate: float = 0.0) -> list[Answer]:
    """Run the same calls sequentially to compare their elapsed time."""
    answers: list[Answer] = []
    for question in questions:
        for attempt in range(4):
            try:
                answer = fake_ask_llm_sync(question, fail_rate=fail_rate)
                break
            except TransientError:
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)
        answers.append(answer)
        print(f"  {question.text} -> {answer.text[:60]}...")
    return answers


# ─── __main__ — switch between the two for the activity ─────────────────

if __name__ == "__main__":
    import sys

    fail_rate = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0
    sample = [Question(text=t) for t in [
        "What is RAG in one sentence?",
        "Name three uses of vector databases.",
        "Why might an LLM hallucinate?",
        "Explain async and await in plain language.",
        "What is the difference between a chatbot and an agent?",
    ]]
    print(f"\nSemaphore-limited stream (max 3), fail_rate={fail_rate}")
    started = time.time()
    async_answers = asyncio.run(
        run_batch_stream(sample, fail_rate=fail_rate, max_concurrency=3)
    )
    async_elapsed = time.time() - started
    print(f"returned {len(async_answers)} answers in {async_elapsed:.2f}s")

    print("\nSynchronous run")
    started = time.time()
    sync_answers = run_batch_sync(sample, fail_rate=fail_rate)
    sync_elapsed = time.time() - started
    print(f"returned {len(sync_answers)} answers in {sync_elapsed:.2f}s")
    print(f"\nAsync: {async_elapsed:.2f}s; sync: {sync_elapsed:.2f}s")

    print("\nBatches of 3 with as_completed")
    started = time.time()
    batch_answers = asyncio.run(
        run_batch_stream_in_batches(sample, fail_rate=fail_rate, batch_size=3)
    )
    batch_elapsed = time.time() - started
    print(f"returned {len(batch_answers)} answers in {batch_elapsed:.2f}s")
