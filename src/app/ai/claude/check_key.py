import anthropic


class CheckClaudeKey:
    def execute(self, api_key: str) -> str | None:
        try:
            anthropic.Anthropic(api_key=api_key, max_retries=0, timeout=15).models.list(limit=1)
        except anthropic.AuthenticationError:
            return "Chave recusada pela Anthropic."
        except anthropic.APIError as error:
            return f"Falhou: {error}"
        return None
