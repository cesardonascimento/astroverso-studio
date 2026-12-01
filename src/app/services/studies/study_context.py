from datetime import UTC, datetime

from app.services.settings import studio_settings
from app.lib.countries import ListCountries
from app.services.studies.study_prompt import LoadStudyPrompt


def _budget(searches: int, pages: int) -> str:
    budget = f"Você tem até {searches} buscas na web"
    return budget + (f" e pode ler até {pages} páginas inteiras." if pages else ".")


class DescribeStudyBasics:
    def execute(self, searches: int, pages: int = 0) -> list[str]:
        config = studio_settings()
        countries = {country.code: country.name for country in ListCountries().execute()}
        creator = countries.get(config.creator_country, config.creator_country)
        networks = LoadStudyPrompt().execute("networks").subjects
        return [f"Data de hoje: {datetime.now(UTC).date().isoformat()}.",
                f"O criador mora em: {creator} ({config.creator_country}).",
                f"Redes de vídeo curto que interessam: {', '.join(networks)}.", _budget(searches, pages)]


class DescribeStudyContext:
    def execute(self, labels: dict[str, str], keys: list[str], searches: int, pages: int = 0) -> str:
        subjects = "\n".join(f"- {key}: {labels.get(key, key)}" for key in keys)
        return "\n".join([*DescribeStudyBasics().execute(searches, pages),
                          "Estude só estes itens (identificador: nome) e devolva cada um com o identificador exato:",
                          subjects])
