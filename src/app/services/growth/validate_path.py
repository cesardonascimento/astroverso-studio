from app.lib.countries import ListCountries
from app.services.categories import category_slug
from app.services.growth.growth_outputs import PathAccountOutput, PathOutput

BASES = {"estudo", "precedente", "inferido"}


class ValidatePath:
    def execute(self, path: PathOutput, context: dict) -> dict:
        accounts, dropped = [], []
        for account in path.accounts:
            problem = self._problem(account, context)
            if problem:
                dropped.append(f"{account.name}: {problem}")
            else:
                accounts.append(self._account(account, context))
        return {**path.model_dump(exclude={"accounts", "evidence"}), "key": path.goal, "accounts": accounts,
                "dropped": dropped,
                "evidence": [{**evidence.model_dump(), "basis": evidence.basis.strip().lower()
                              if evidence.basis.strip().lower() in BASES else "inferido"}
                             for evidence in path.evidence]}

    def _problem(self, account: PathAccountOutput, context: dict) -> str:
        networks = {network["network"] for network in context.get("catalog", [])}
        if account.network not in networks:
            return f"a rede {account.network} não está no catálogo do studio"
        if account.country.upper() not in {country.code for country in ListCountries().execute()}:
            return f"país desconhecido: {account.country}"
        existing = {item["id"]: item for item in context.get("accounts", [])}
        if account.account_id and account.account_id not in existing:
            return f"conta {account.account_id} não existe"
        if account.account_id and existing[account.account_id]["network"] != account.network:
            return "a conta é de outra rede"
        country = next((item for item in context.get("countries", []) if item["code"] == account.country.upper()),
                       None)
        posting = ((country or {}).get("posting_from_creator_country") or {}).get(account.network)
        if posting and "não" in (posting["reach"], posting["monetization"]):
            return (f"postando de {context['creator_country']['code']}, a conta não alcança ou não ganha com o "
                    f"público de {account.country.upper()} nessa rede")
        return ""

    def _account(self, account: PathAccountOutput, context: dict) -> dict:
        catalog = next(network for network in context["catalog"] if network["network"] == account.network)
        known = {strategy["name"] for strategy in catalog["strategies"]}
        return {**account.model_dump(), "country": account.country.upper(),
                "niche_key": category_slug(account.niche_key or account.niche_name),
                "videos_per_week": max(1, account.videos_per_week),
                "strategies": [name for name in account.strategies if name in known],
                "is_new": not account.account_id}
