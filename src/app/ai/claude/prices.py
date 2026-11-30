PRICES_PER_MILLION = {
    "claude-fable-5-2": (8.00, 40.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}
LONG_PROMPT_PRICES_PER_MILLION = {
    "claude-haiku-5-5": (100_000, 0.50, 2.50),
}
WEB_SEARCH_USD = 0.01


def is_long_prompt(model: str, input_tokens: int) -> bool:
    threshold = LONG_PROMPT_PRICES_PER_MILLION.get(model, (None,))[0]
    return threshold is not None and input_tokens > threshold


def cost_usd(model: str, input_tokens: int, output_tokens: int, web_searches: int = 0,
             long_input_tokens: int = 0, long_output_tokens: int = 0) -> float:
    input_price, output_price = PRICES_PER_MILLION.get(model, (0.0, 0.0))
    _, long_input_price, long_output_price = LONG_PROMPT_PRICES_PER_MILLION.get(model, (0, input_price, output_price))
    tokens = ((input_tokens - long_input_tokens) / 1e6 * input_price
              + (output_tokens - long_output_tokens) / 1e6 * output_price
              + long_input_tokens / 1e6 * long_input_price + long_output_tokens / 1e6 * long_output_price)
    return round(tokens + web_searches * WEB_SEARCH_USD, 5)
