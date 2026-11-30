from datetime import UTC, datetime

from app.config import settings
from app.lib.countries import ListCountries
from app.services.studies.study_prompt import LoadStudyPrompt


class DescribeStudyContext:
    def execute(self, labels: dict[str, str], keys: list[str], searches: int, pages: int = 0) -> str:
        config = settings()
        countries = {country.code: country.name for country in ListCountries().execute()}
        creator = countries.get(config.creator_country, config.creator_country)
        networks = LoadStudyPrompt().execute("networks").subjects
        budget = f"Você tem até {searches} buscas na web"
        budget += f" e pode ler até {pages} páginas inteiras." if pages else "."
        subjects = "\n".join(f"- {key}: {labels.get(key, key)}" for key in keys)
        return "\n".join([
            f"Data de hoje: {datetime.now(UTC).date().isoformat()}.",
            f"O criador mora em: {creator} ({config.creator_country}).",
            f"Redes de vídeo curto que interessam: {', '.join(networks)}.", budget,
            "Estude só estes itens (identificador: nome) e devolva cada um com o identificador exato:", subjects])
