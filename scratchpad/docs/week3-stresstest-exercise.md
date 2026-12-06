# Week 3 stress notes
## 1. Bad requests 
- What I sent: curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "hi"'
- What happened: {"detail":[{"type":"json_invalid","loc":["body",17],"msg":"JSON decode error","input":{},"ctx":{
- What I'd change: curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "hi"}'
## 2. A 5,000-character question
- What I sent: python -c "import json; print(json.dumps({'question': 'Explain RAG. ' * 385}))" > /tmp/long.json
- What happened (status, seconds, cost, compared with a one-line question): Permission denied
- What I'd change:  curl -s -o /dev/null -w 'status %{http_code}\n' \
>   -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d @/tmp/long.json
## 3. A disconnect mid-stream
- What I sent:
- What happened (curl, terminal 1, /health afterwards):
- What I'd change:
## 4. 20 requests, 5 at a time
- What I sent: python scripts/stress_test.py --requests 20 --concurrent 5
- What happened (succeeded, p50, p95, anything else): succeeded Stress test: 20 requests, up to 5 concurrent
────────────────────────────────────────────────────────────
Total wall time:   79.49s
Successes:         20 / 20
Effective req/s:   0.25

Latency (successful requests):
  min:   2.93s
  p50:   17.53s
  p95:   36.67s
  max:   36.67s
- What I'd change:
