PRICES_PER_MILLION = {
    "claude-fable-5-2": (8.00, 40.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}
CACHE_READ_PER_MILLION = {
    "claude-fable-5-2": 0.20,
    "claude-opus-5-5": 0.20,
    "claude-sonnet-5-5": 0.10,
    "claude-haiku-5-5": 0.01,
}
CACHE_WRITE_MULTIPLIER = 1.25
LONG_PROMPT_PRICES_PER_MILLION = {
    "claude-haiku-5-5": (100_000, 0.50, 2.50),
}
WEB_SEARCH_USD = 0.01
BATCH_DISCOUNT = 0.5


def is_long_prompt(model: str, prompt_tokens: int) -> bool:
    threshold = LONG_PROMPT_PRICES_PER_MILLION.get(model, (None,))[0]
    return threshold is not None and prompt_tokens > threshold


def cost_usd(model: str, input_tokens: int, output_tokens: int, web_searches: int = 0,
             long_input_tokens: int = 0, long_output_tokens: int = 0, cache_write_tokens: int = 0,
             cache_read_tokens: int = 0, batch: bool = False) -> float:
    input_price, output_price = PRICES_PER_MILLION.get(model, (0.0, 0.0))
    _, long_input_price, long_output_price = LONG_PROMPT_PRICES_PER_MILLION.get(model, (0, input_price, output_price))
    tokens = ((input_tokens - long_input_tokens) / 1e6 * input_price
              + (output_tokens - long_output_tokens) / 1e6 * output_price
              + long_input_tokens / 1e6 * long_input_price + long_output_tokens / 1e6 * long_output_price
              + cache_write_tokens / 1e6 * input_price * CACHE_WRITE_MULTIPLIER
              + cache_read_tokens / 1e6 * CACHE_READ_PER_MILLION.get(model, input_price))
    if batch:
        tokens *= BATCH_DISCOUNT
    return round(tokens + web_searches * WEB_SEARCH_USD, 5)
