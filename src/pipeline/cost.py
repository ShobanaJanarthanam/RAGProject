RATES = {                                  # USD per 1,000,000 tokens — confirm current rates
    "gpt-4o-mini": {"in": 0.15, "out": 0.60},
    "gpt-4o":      {"in": 2.50, "out": 10.00},
}

def cost_from_usage(model: str, usage) -> float:
    r = RATES[model]
    return round((usage.prompt_tokens * r["in"] + usage.completion_tokens * r["out"]) / 1_000_000, 8)