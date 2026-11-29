from app.algorithms.base import Parameter


class DescribeParameter:
    def execute(self, parameter: Parameter, value: float) -> str:
        label = next((choice.label for choice in parameter.choices if choice.value == value), None)
        return label or f"{value:g}{parameter.unit}"
