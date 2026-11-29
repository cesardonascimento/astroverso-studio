from app.algorithms.base import Algorithm, Parameter
from app.services.generations.invalid_request import InvalidRequest

CUSTOM_CHOICE = "custom"


class ReadParameters:
    def execute(self, algorithm: Algorithm, form: dict[str, str]) -> dict[str, float]:
        return {parameter.name: self._read(parameter, form) for parameter in algorithm.parameters}

    def _read(self, parameter: Parameter, form: dict[str, str]) -> float:
        raw = (form.get(parameter.name) or "").strip()
        if not raw:
            return parameter.default
        if parameter.kind == "choice" and raw != CUSTOM_CHOICE:
            value = self._number(parameter, raw)
            if value not in {choice.value for choice in parameter.choices}:
                raise InvalidRequest(f"opção desconhecida em {parameter.label}: {raw}")
            return value
        if parameter.kind == "choice":
            raw = (form.get(f"{parameter.name}.custom") or "").strip()
        value = self._number(parameter, raw)
        if not parameter.minimum <= value <= parameter.maximum:
            raise InvalidRequest(f"{parameter.label} precisa ficar entre {parameter.minimum:g} e {parameter.maximum:g}")
        return value

    def _number(self, parameter: Parameter, raw: str) -> float:
        try:
            return float(raw.replace(",", "."))
        except ValueError as error:
            raise InvalidRequest(f"{parameter.label} precisa ser um número") from error
