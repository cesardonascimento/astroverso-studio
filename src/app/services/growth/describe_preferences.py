class DescribePreferences:
    def execute(self, preferences: str) -> str:
        if not preferences.strip():
            return ""
        return ("\n## Restrições e preferências do criador\nRespeite sempre, acima de qualquer precedente ou "
                f"sugestão: o que ele não quer fazer fica fora do plano.\n{preferences.strip()}")
