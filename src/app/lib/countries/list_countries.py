from dataclasses import dataclass
from unicodedata import normalize

from app.lib.countries.country_names import COUNTRY_NAMES


@dataclass(frozen=True)
class Country:
    code: str
    name: str


def _sort_key(country: Country) -> str:
    return normalize("NFKD", country.name).encode("ascii", "ignore").decode().lower()


class ListCountries:
    def execute(self) -> list[Country]:
        return sorted((Country(code, name) for code, name in COUNTRY_NAMES.items()), key=_sort_key)
